"""Phone OTP and Google OAuth login for TradeForce (SQLite-backed sessions)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from app.core.config import Settings

IRAN_MOBILE_RE = re.compile(r"^09\d{9}$")
GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"
FARAZSMS_PATTERN_ENDPOINT = "https://api.iranpayamak.com/ws/v1/sms/pattern"

ROLES = ("consumer", "analyst", "admin")
SECTIONS = ("overview", "signals", "analysts", "risk", "journal", "analysis", "plans", "feed", "sources", "crawler", "admin", "settings")
DEFAULT_ROLE_SECTIONS: dict[str, tuple[str, ...]] = {
    "consumer": ("overview", "signals", "analysts", "risk", "journal", "plans", "feed", "sources"),
    "analyst": ("overview", "signals", "analysts", "risk", "journal", "analysis", "plans", "feed", "sources"),
    "admin": SECTIONS,
}


class AuthError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def normalize_phone(raw: str | None) -> str:
    digits = "".join(ch for ch in str(raw or "") if ch.isdigit())
    if digits.startswith("0098"):
        digits = digits[4:]
    elif digits.startswith("098"):
        digits = digits[3:]
    elif digits.startswith("98") and len(digits) >= 12:
        digits = digits[2:]
    if not digits.startswith("0"):
        digits = "0" + digits
    return digits


def is_iran_mobile(phone: str) -> bool:
    return bool(IRAN_MOBILE_RE.match(phone))


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _safe_next(path: str | None) -> str:
    value = (path or "/overview").strip()
    if not value.startswith("/") or value.startswith("//"):
        return "/overview"
    return value


class AuthService:
    def __init__(self, path: Path | str, settings: Settings, sms_sender: Callable[[str, str], None] | None = None) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.settings = settings
        self.secret = settings.auth_secret or "tradeforce-dev-auth-secret-change-me"
        self.sms_sender = sms_sender or self._send_otp_sms
        self._init_db()

    # ---------- storage ----------

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self) -> None:
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    phone TEXT UNIQUE,
                    email TEXT UNIQUE,
                    name TEXT,
                    avatar TEXT,
                    provider TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS otp_codes (
                    phone TEXT PRIMARY KEY,
                    code_hash TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_sent_at REAL NOT NULL,
                    consumed_at REAL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS login_codes (
                    code_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    next_path TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS oauth_states (
                    state_hash TEXT PRIMARY KEY,
                    next_path TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            columns = {row["name"] for row in con.execute("PRAGMA table_info(users)").fetchall()}
            if "role" not in columns:
                con.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'consumer'")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS role_permissions (
                    role TEXT NOT NULL,
                    section TEXT NOT NULL,
                    allowed INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (role, section)
                )
                """
            )
            existing = con.execute("SELECT COUNT(*) AS n FROM role_permissions").fetchone()["n"]
            if not existing:
                for role, sections in DEFAULT_ROLE_SECTIONS.items():
                    for section in SECTIONS:
                        con.execute(
                            "INSERT INTO role_permissions (role, section, allowed) VALUES (?, ?, ?)",
                            (role, section, 1 if section in sections else 0),
                        )
            admin_phones = [normalize_phone(p) for p in self.settings.admin_phones.split(",") if p.strip()]
            admin_emails = [e.strip().lower() for e in self.settings.admin_emails.split(",") if e.strip()]
            if admin_phones:
                con.executemany("UPDATE users SET role = 'admin' WHERE phone = ?", [(p,) for p in admin_phones])
            if admin_emails:
                con.executemany("UPDATE users SET role = 'admin' WHERE lower(email) = ?", [(e,) for e in admin_emails])

    # ---------- config ----------

    @property
    def phone_enabled(self) -> bool:
        s = self.settings
        return bool(s.farazsms_api_key and s.farazsms_pattern_code)

    @property
    def google_enabled(self) -> bool:
        s = self.settings
        return bool(s.google_client_id and s.google_client_secret and s.google_redirect_uri)

    def public_config(self) -> dict[str, Any]:
        return {
            "phone_enabled": self.phone_enabled,
            "google_enabled": self.google_enabled,
            "public_app_url": self.settings.public_app_url,
            "roles": list(ROLES),
            "all_sections": list(SECTIONS),
        }

    def _is_admin_identity(self, *, phone: str | None = None, email: str | None = None) -> bool:
        phones = {normalize_phone(p) for p in self.settings.admin_phones.split(",") if p.strip()}
        emails = {e.strip().lower() for e in self.settings.admin_emails.split(",") if e.strip()}
        if phone and normalize_phone(phone) in phones:
            return True
        if email and email.strip().lower() in emails:
            return True
        return False

    def effective_sections(self, user: dict[str, Any]) -> list[str]:
        if user.get("role") == "admin":
            return list(SECTIONS)
        with self._connect() as con:
            rows = con.execute(
                "SELECT section FROM role_permissions WHERE role = ? AND allowed = 1",
                (user.get("role") or "consumer",),
            ).fetchall()
        allowed = {row["section"] for row in rows}
        return [section for section in SECTIONS if section in allowed]

    def list_users(self) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
        return [self._user_dict(row) for row in rows]

    def set_user_role(self, user_id: int, role: str) -> dict[str, Any]:
        if role not in ROLES:
            raise AuthError(422, "نقش نامعتبر است")
        with self._connect() as con:
            row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise AuthError(404, "کاربر یافت نشد")
            if row["role"] == "admin" and role != "admin":
                admins = con.execute("SELECT COUNT(*) AS n FROM users WHERE role = 'admin'").fetchone()["n"]
                if admins <= 1:
                    raise AuthError(409, "حداقل یک ادمین باید باقی بماند")
            con.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
            row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._user_dict(row)

    def permission_matrix(self) -> dict[str, Any]:
        with self._connect() as con:
            rows = con.execute("SELECT role, section, allowed FROM role_permissions").fetchall()
        matrix: dict[str, dict[str, bool]] = {role: {s: role == "admin" for s in SECTIONS} for role in ROLES}
        for row in rows:
            if row["role"] in matrix and row["section"] in SECTIONS and row["role"] != "admin":
                matrix[row["role"]][row["section"]] = bool(row["allowed"])
        return {"roles": list(ROLES), "sections": list(SECTIONS), "matrix": matrix}

    def set_role_permissions(self, role: str, sections: list[str]) -> dict[str, Any]:
        if role not in ROLES:
            raise AuthError(422, "نقش نامعتبر است")
        if role == "admin":
            raise AuthError(400, "دسترسی ادمین همیشه کامل است")
        wanted = {section for section in sections if section in SECTIONS}
        with self._connect() as con:
            for section in SECTIONS:
                con.execute(
                    """
                    INSERT INTO role_permissions (role, section, allowed) VALUES (?, ?, ?)
                    ON CONFLICT(role, section) DO UPDATE SET allowed = excluded.allowed
                    """,
                    (role, section, 1 if section in wanted else 0),
                )
        return self.permission_matrix()

    # ---------- helpers ----------

    def _code_hash(self, phone: str, code: str) -> str:
        return hmac.new(self.secret.encode("utf-8"), f"{phone}:{code}".encode("utf-8"), hashlib.sha256).hexdigest()

    def _check_allowlist(self, *, phone: str = "", email: str = "") -> None:
        phones = [normalize_phone(p) for p in self.settings.allowed_phones.split(",") if p.strip()]
        if phones and phone not in phones:
            raise AuthError(403, "این شماره اجازه دسترسی ندارد")
        emails = [e.strip().lower() for e in self.settings.allowed_emails.split(",") if e.strip()]
        if emails and email.lower() not in emails:
            raise AuthError(403, "این حساب گوگل اجازه دسترسی ندارد")

    def _user_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        keys = row.keys()
        return {
            "id": row["id"],
            "phone": row["phone"],
            "email": row["email"],
            "name": row["name"],
            "avatar": row["avatar"],
            "provider": row["provider"],
            "role": row["role"] if "role" in keys and row["role"] else "consumer",
        }

    def _get_or_create_user(self, *, phone: str | None = None, email: str | None = None, name: str | None = None, avatar: str | None = None, provider: str) -> dict[str, Any]:
        now = time.time()
        with self._connect() as con:
            row = None
            if phone:
                row = con.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
            if row is None and email:
                row = con.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()
            if row is None:
                role = "admin" if self._is_admin_identity(phone=phone, email=email) else "consumer"
                cur = con.execute(
                    "INSERT INTO users (phone, email, name, avatar, provider, created_at, role) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (phone, email.lower() if email else None, name, avatar, provider, now, role),
                )
                row = con.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
            else:
                updates: list[str] = []
                if avatar and not row["avatar"]:
                    updates.append("avatar")
                if self._is_admin_identity(phone=phone or row["phone"], email=email or row["email"]) and row["role"] != "admin":
                    updates.append("role")
                if "avatar" in updates:
                    con.execute("UPDATE users SET avatar = ? WHERE id = ?", (avatar, row["id"]))
                if "role" in updates:
                    con.execute("UPDATE users SET role = 'admin' WHERE id = ?", (row["id"],))
                if updates:
                    row = con.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        return self._user_dict(row)

    def _create_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        now = time.time()
        ttl = max(1, self.settings.auth_session_days) * 86400
        with self._connect() as con:
            con.execute(
                "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (_hash(token), user_id, now, now + ttl),
            )
        return token

    def session_user(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        now = time.time()
        with self._connect() as con:
            row = con.execute(
                """
                SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at > ?
                """,
                (_hash(token), now),
            ).fetchone()
        return self._user_dict(row) if row else None

    def logout(self, token: str) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(token),))

    # ---------- phone OTP ----------

    def _send_otp_sms(self, phone: str, code: str) -> None:
        s = self.settings
        if not s.farazsms_api_key or not s.farazsms_pattern_code:
            raise AuthError(503, "سرویس پیامک پیکربندی نشده است")
        payload = {
            "code": s.farazsms_pattern_code,
            "attributes": {s.farazsms_pattern_variable or "cod": code},
            "recipient": phone,
            "line_number": s.farazsms_line_number,
            "number_format": "english",
        }
        req = urllib.request.Request(
            FARAZSMS_PATTERN_ENDPOINT,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Api-Key": s.farazsms_api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            raise AuthError(502, f"ارسال پیامک ناموفق بود (HTTP {exc.code})") from exc
        except urllib.error.URLError as exc:
            raise AuthError(502, "سرویس پیامک در دسترس نیست") from exc
        if str(data.get("status", "")).lower() != "success":
            message = data.get("message")
            if isinstance(message, dict):
                message = json.dumps(message, ensure_ascii=False)[:200]
            raise AuthError(502, f"ارسال پیامک ناموفق بود: {message or 'خطای ناشناخته'}")

    def request_otp(self, raw_phone: str) -> dict[str, Any]:
        phone = normalize_phone(raw_phone)
        if not is_iran_mobile(phone):
            raise AuthError(422, "شماره موبایل ایران معتبر نیست (مثال: 09123456789)")
        if not self.phone_enabled:
            raise AuthError(503, "ورود با پیامک پیکربندی نشده است")
        now = time.time()
        resend = max(30, self.settings.auth_otp_resend_seconds)
        with self._connect() as con:
            row = con.execute("SELECT last_sent_at FROM otp_codes WHERE phone = ?", (phone,)).fetchone()
        if row:
            wait = int(resend - (now - float(row["last_sent_at"])))
            if wait > 0:
                raise AuthError(429, f"ارسال مجدد تا {wait} ثانیه دیگر امکان‌پذیر است")
        code = f"{secrets.randbelow(10 ** 6):06d}"
        self.sms_sender(phone, code)
        expires = now + max(60, self.settings.auth_otp_ttl_seconds)
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO otp_codes (phone, code_hash, expires_at, attempts, last_sent_at, consumed_at)
                VALUES (?, ?, ?, 0, ?, NULL)
                ON CONFLICT(phone) DO UPDATE SET
                    code_hash = excluded.code_hash,
                    expires_at = excluded.expires_at,
                    attempts = 0,
                    last_sent_at = excluded.last_sent_at,
                    consumed_at = NULL
                """,
                (phone, self._code_hash(phone, code), expires, now),
            )
        return {"ok": True, "expires_in": int(expires - now), "resend_in": resend}

    def verify_otp(self, raw_phone: str, code: str) -> dict[str, Any]:
        phone = normalize_phone(raw_phone)
        if not is_iran_mobile(phone):
            raise AuthError(422, "شماره موبایل ایران معتبر نیست")
        cleaned = "".join(ch for ch in str(code or "") if ch.isdigit())
        if len(cleaned) != 6:
            raise AuthError(422, "کد تایید باید ۶ رقم باشد")
        now = time.time()
        max_attempts = max(1, self.settings.auth_otp_max_attempts)
        with self._connect() as con:
            row = con.execute("SELECT * FROM otp_codes WHERE phone = ?", (phone,)).fetchone()
        if not row or row["consumed_at"] is not None:
            raise AuthError(400, "کد تایید یافت نشد؛ دوباره درخواست دهید")
        if now > float(row["expires_at"]):
            raise AuthError(400, "کد تایید منقضی شده است؛ دوباره درخواست دهید")
        if int(row["attempts"]) >= max_attempts:
            raise AuthError(429, "تعداد تلاش‌های ناموفق زیاد است؛ کد جدید درخواست دهید")
        if not hmac.compare_digest(str(row["code_hash"]), self._code_hash(phone, cleaned)):
            with self._connect() as con:
                con.execute("UPDATE otp_codes SET attempts = attempts + 1 WHERE phone = ?", (phone,))
            raise AuthError(400, "کد تایید نادرست است")
        self._check_allowlist(phone=phone)
        user = self._get_or_create_user(phone=phone, provider="phone")
        with self._connect() as con:
            con.execute("UPDATE otp_codes SET consumed_at = ? WHERE phone = ?", (now, phone))
        return {"access_token": self._create_session(int(user["id"])), "user": user}

    # ---------- Google OAuth ----------

    def google_start_url(self, next_path: str | None = None) -> str:
        if not self.google_enabled:
            raise AuthError(503, "ورود با گوگل پیکربندی نشده است")
        state = f"tf.{secrets.token_urlsafe(24)}"
        now = time.time()
        with self._connect() as con:
            con.execute(
                "INSERT INTO oauth_states (state_hash, next_path, expires_at) VALUES (?, ?, ?)",
                (_hash(state), _safe_next(next_path), now + 600),
            )
        params = urllib.parse.urlencode(
            {
                "client_id": self.settings.google_client_id,
                "redirect_uri": self.settings.google_redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "access_type": "online",
                "include_granted_scopes": "true",
                "prompt": "select_account",
            }
        )
        return f"{GOOGLE_AUTH_ENDPOINT}?{params}"

    def _exchange_google_code(self, code: str) -> str:
        s = self.settings
        form = urllib.parse.urlencode(
            {
                "code": code,
                "client_id": s.google_client_id,
                "client_secret": s.google_client_secret,
                "redirect_uri": s.google_redirect_uri,
                "grant_type": "authorization_code",
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            GOOGLE_TOKEN_ENDPOINT,
            data=form,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise AuthError(401, "تبدیل کد گوگل ناموفق بود") from exc
        access_token = data.get("access_token")
        if not access_token:
            raise AuthError(401, "گوگل توکن دسترسی برنگرداند")
        return str(access_token)

    def _fetch_google_userinfo(self, access_token: str) -> dict[str, Any]:
        req = urllib.request.Request(
            GOOGLE_USERINFO_ENDPOINT,
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            raise AuthError(401, "دریافت اطلاعات حساب گوگل ناموفق بود") from exc

    def _create_login_code(self, user_id: int, next_path: str) -> str:
        code = secrets.token_urlsafe(24)
        with self._connect() as con:
            con.execute(
                "INSERT INTO login_codes (code_hash, user_id, next_path, expires_at) VALUES (?, ?, ?, ?)",
                (_hash(code), user_id, _safe_next(next_path), time.time() + 120),
            )
        return code

    def google_callback(self, code: str | None, state: str | None) -> tuple[str, str]:
        if not state:
            raise AuthError(400, "state گوگل یافت نشد")
        state_hash = _hash(state)
        now = time.time()
        with self._connect() as con:
            row = con.execute("SELECT * FROM oauth_states WHERE state_hash = ?", (state_hash,)).fetchone()
            if not row:
                raise AuthError(400, "state گوگل معتبر نیست یا قبلاً استفاده شده است")
            con.execute("DELETE FROM oauth_states WHERE state_hash = ?", (state_hash,))
        if now > float(row["expires_at"]):
            raise AuthError(400, "state گوگل منقضی شده است")
        if not code:
            raise AuthError(400, "کد گوگل یافت نشد")
        access_token = self._exchange_google_code(code)
        info = self._fetch_google_userinfo(access_token)
        email = (info.get("email") or "").strip().lower()
        if not email or "@" not in email:
            raise AuthError(401, "حساب گوگل ایمیل معتبر ندارد")
        if info.get("email_verified") is False:
            raise AuthError(401, "ایمیل حساب گوگل تایید نشده است")
        self._check_allowlist(email=email)
        name = (info.get("name") or "").strip() or email.split("@", 1)[0]
        user = self._get_or_create_user(email=email, name=name, avatar=(info.get("picture") or "").strip() or None, provider="google")
        login_code = self._create_login_code(int(user["id"]), row["next_path"])
        return login_code, row["next_path"]

    def exchange_login_code(self, code: str) -> dict[str, Any]:
        code_hash = _hash((code or "").strip())
        now = time.time()
        with self._connect() as con:
            row = con.execute("SELECT * FROM login_codes WHERE code_hash = ?", (code_hash,)).fetchone()
            if not row:
                raise AuthError(400, "کد ورود معتبر نیست")
            con.execute("DELETE FROM login_codes WHERE code_hash = ?", (code_hash,))
        if now > float(row["expires_at"]):
            raise AuthError(400, "کد ورود منقضی شده است")
        with self._connect() as con:
            user_row = con.execute("SELECT * FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        if not user_row:
            raise AuthError(400, "کاربر یافت نشد")
        user = self._user_dict(user_row)
        return {"access_token": self._create_session(int(user["id"])), "user": user, "next": row["next_path"]}
