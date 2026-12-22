"""Admin-editable runtime settings stored in SQLite and overlaid on environment settings."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import Settings

SECRET_PLACEHOLDER = "••••••••"

FIELD_DEFS: tuple[dict[str, Any], ...] = (
    {"key": "public_app_url", "group": "general", "group_label": "عمومی", "label": "آدرس عمومی برنامه", "type": "url", "hint": "برای لینک‌های بازگشت ورود، پرداخت و OAuth استفاده می‌شود."},
    {"key": "zarinpal_merchant_id", "group": "payment", "group_label": "پرداخت زرین‌پال", "label": "شناسه پذیرنده (Merchant ID)", "type": "secret", "hint": "خالی بگذارید تا درگاه در حالت سندباکس بماند."},
    {"key": "zarinpal_sandbox", "group": "payment", "group_label": "پرداخت زرین‌پال", "label": "حالت آزمایشی (سندباکس)", "type": "bool", "hint": "برای دریافت واقعی خاموش کنید."},
    {"key": "farazsms_api_key", "group": "sms", "group_label": "پیامک ورود (فراز اس‌ام‌اس)", "label": "کلید API", "type": "secret", "hint": "از پنل فراز اس‌ام‌اس."},
    {"key": "farazsms_pattern_code", "group": "sms", "group_label": "پیامک ورود (فراز اس‌ام‌اس)", "label": "کد الگوی پیامک", "type": "text", "hint": "کد پترن تأییدشده در پنل."},
    {"key": "farazsms_pattern_variable", "group": "sms", "group_label": "پیامک ورود (فراز اس‌ام‌اس)", "label": "نام متغیر کد در الگو", "type": "text", "hint": "مثلاً code یا cod."},
    {"key": "farazsms_line_number", "group": "sms", "group_label": "پیامک ورود (فراز اس‌ام‌اس)", "label": "شماره خط", "type": "text", "hint": "شماره خط ارسال پیامک."},
    {"key": "google_client_id", "group": "google", "group_label": "ورود با گوگل", "label": "Client ID", "type": "text", "hint": "از Google Cloud Console."},
    {"key": "google_client_secret", "group": "google", "group_label": "ورود با گوگل", "label": "Client Secret", "type": "secret", "hint": ""},
    {"key": "google_redirect_uri", "group": "google", "group_label": "ورود با گوگل", "label": "Redirect URI", "type": "url", "hint": "مثلاً https://tradeforce.ir/auth/google/callback"},
    {"key": "x_client_id", "group": "x", "group_label": "اتصال ایکس (X)", "label": "Client ID", "type": "text", "hint": "برای OAuth 2.0 PKCE."},
    {"key": "x_client_secret", "group": "x", "group_label": "اتصال ایکس (X)", "label": "Client Secret", "type": "secret", "hint": ""},
    {"key": "llm_provider", "group": "llm", "group_label": "مدل زبانی (LLM)", "label": "ارائه‌دهنده", "type": "text", "hint": "مثلاً manual یا نام ارائه‌دهنده."},
    {"key": "llm_base_url", "group": "llm", "group_label": "مدل زبانی (LLM)", "label": "Base URL", "type": "url", "hint": ""},
    {"key": "llm_api_key", "group": "llm", "group_label": "مدل زبانی (LLM)", "label": "API Key", "type": "secret", "hint": ""},
)

FIELD_MAP = {field["key"]: field for field in FIELD_DEFS}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SettingsError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _coerce(field: dict[str, Any], raw: Any) -> Any:
    kind = field["type"]
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        text = str(raw).strip().lower()
        if text in ("1", "true", "yes", "on"):
            return True
        if text in ("0", "false", "no", "off", ""):
            return False
        raise SettingsError(422, f"مقدار «{field['label']}» باید بله/خیر باشد")
    text = str(raw if raw is not None else "").strip()
    if len(text) > 500:
        raise SettingsError(422, f"مقدار «{field['label']}» حداکثر ۵۰۰ کاراکتر است")
    if kind == "url" and text and not (text.startswith("https://") or text.startswith("http://")):
        raise SettingsError(422, f"آدرس «{field['label']}» باید با http:// یا https:// شروع شود")
    if field["key"] == "public_app_url":
        text = text.rstrip("/")
    return text


class SettingsStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    def overrides(self) -> dict[str, str]:
        with self._connect() as con:
            rows = con.execute("SELECT key, value FROM app_settings").fetchall()
        return {row["key"]: row["value"] for row in rows if row["key"] in FIELD_MAP}

    def _apply_to(self, settings: Settings, key: str, value: str) -> None:
        field = FIELD_MAP[key]
        if field["type"] == "bool":
            setattr(settings, key, value == "1")
        else:
            setattr(settings, key, value)

    def apply(self, settings: Settings) -> None:
        for key, value in self.overrides().items():
            self._apply_to(settings, key, value)

    def describe(self, settings: Settings) -> dict[str, Any]:
        overrides = self.overrides()
        fields: list[dict[str, Any]] = []
        for field in FIELD_DEFS:
            key = field["key"]
            current = getattr(settings, key)
            secret = field["type"] == "secret"
            configured = bool(str(current).strip())
            if secret:
                value: Any = ""
            elif field["type"] == "bool":
                value = bool(current)
            else:
                value = str(current or "")
            fields.append(
                {
                    "key": key,
                    "group": field["group"],
                    "group_label": field["group_label"],
                    "label": field["label"],
                    "type": field["type"],
                    "hint": field["hint"],
                    "value": value,
                    "configured": configured,
                    "masked": SECRET_PLACEHOLDER if secret and configured else "",
                    "source": "override" if key in overrides else "env",
                }
            )
        return {"fields": fields, "updated_at": self.last_updated()}

    def last_updated(self) -> str | None:
        with self._connect() as con:
            row = con.execute("SELECT MAX(updated_at) AS ts FROM app_settings").fetchone()
        return row["ts"] if row else None

    def update(self, settings: Settings, values: dict[str, Any], clear: list[str] | None = None) -> list[str]:
        unknown = [key for key in values if key not in FIELD_MAP]
        if unknown:
            raise SettingsError(422, f"تنظیم ناشناخته: {', '.join(unknown)}")
        to_clear = [key for key in (clear or []) if key in FIELD_MAP]
        prepared: dict[str, str] = {}
        for key, raw in values.items():
            field = FIELD_MAP[key]
            if field["type"] == "secret" and (raw is None or str(raw).strip() == ""):
                continue
            coerced = _coerce(field, raw)
            prepared[key] = ("1" if coerced else "0") if field["type"] == "bool" else str(coerced)
        now = _now_iso()
        with self._connect() as con:
            for key, value in prepared.items():
                con.execute(
                    """
                    INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, value, now),
                )
            for key in to_clear:
                con.execute("DELETE FROM app_settings WHERE key = ?", (key,))
        for key, value in prepared.items():
            self._apply_to(settings, key, value)
        for key in to_clear:
            env_value = getattr(Settings(), key)
            setattr(settings, key, env_value)
        return sorted(set(prepared) | set(to_clear))
