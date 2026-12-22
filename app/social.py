"""Social channel connections: Telegram bot, X OAuth 2.0 PKCE and token-verified accounts."""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import time
from typing import Any, Callable
from urllib.parse import urlencode

import httpx

TELEGRAM_BASE = "https://api.telegram.org"
X_AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
X_TOKEN_URL = "https://api.x.com/2/oauth2/token"
X_API_BASE = "https://api.x.com/2"
INSTAGRAM_BASE = "https://graph.facebook.com/v19.0"
YOUTUBE_BASE = "https://www.googleapis.com/youtube/v3"
LINKEDIN_BASE = "https://api.linkedin.com/v2"
X_SCOPES = "tweet.read tweet.write users.read offline.access"
TOKEN_PROVIDERS = ("instagram", "youtube", "linkedin", "x")
TELEGRAM_TOKEN_RE = re.compile(r"^\d{4,}:[A-Za-z0-9_-]{10,}$")
MAX_TEXT = {"telegram": 4096, "x": 280}


class SocialError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _clip(text: str, provider: str) -> str:
    limit = MAX_TEXT.get(provider, 4096)
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


class SocialService:
    def __init__(
        self,
        x_client_id: str = "",
        x_client_secret: str = "",
        client_factory: Callable[[], httpx.Client] | None = None,
        telegram_base: str = TELEGRAM_BASE,
        x_authorize_url: str = X_AUTHORIZE_URL,
        x_token_url: str = X_TOKEN_URL,
        x_api_base: str = X_API_BASE,
        instagram_base: str = INSTAGRAM_BASE,
        youtube_base: str = YOUTUBE_BASE,
        linkedin_base: str = LINKEDIN_BASE,
    ) -> None:
        self.x_client_id = (x_client_id or "").strip()
        self.x_client_secret = (x_client_secret or "").strip()
        self.client_factory = client_factory or (lambda: httpx.Client(timeout=20))
        self.telegram_base = telegram_base.rstrip("/")
        self.x_authorize_endpoint = x_authorize_url
        self.x_token_url = x_token_url
        self.x_api_base = x_api_base.rstrip("/")
        self.instagram_base = instagram_base.rstrip("/")
        self.youtube_base = youtube_base.rstrip("/")
        self.linkedin_base = linkedin_base.rstrip("/")

    def configure(self, x_client_id: str, x_client_secret: str) -> None:
        self.x_client_id = (x_client_id or "").strip()
        self.x_client_secret = (x_client_secret or "").strip()

    # ---------- transport ----------

    def _call(self, method: str, url: str, service: str, **kwargs: Any) -> dict[str, Any]:
        try:
            with self.client_factory() as client:
                response = client.request(method, url, headers={"Accept": "application/json", **kwargs.pop("headers", {})}, **kwargs)
        except Exception as exc:
            raise SocialError(502, f"ارتباط با {service} برقرار نشد") from exc
        try:
            data = response.json()
        except ValueError as exc:
            raise SocialError(502, f"پاسخ نامعتبر از {service}") from exc
        if response.status_code >= 400:
            detail = None
            if isinstance(data, dict):
                detail = data.get("description") or data.get("detail") or data.get("message")
                if not detail and isinstance(data.get("errors"), list) and data["errors"]:
                    first = data["errors"][0]
                    detail = first.get("message") if isinstance(first, dict) else str(first)
            raise SocialError(400, f"اعتبارنامه {service} نامعتبر است" + (f": {detail}" if detail else ""))
        if not isinstance(data, dict):
            raise SocialError(502, f"پاسخ نامعتبر از {service}")
        return data

    # ---------- connect: telegram ----------

    def connect_telegram(self, payload: dict[str, Any]) -> dict[str, Any]:
        token = str(payload.get("bot_token") or "").strip()
        chat_id = str(payload.get("chat_id") or "").strip()
        if not TELEGRAM_TOKEN_RE.match(token):
            raise SocialError(422, "توکن ربات تلگرام نامعتبر است (قالب 123456:ABC…)")
        if not chat_id:
            raise SocialError(422, "شناسه کانال یا گروه تلگرام لازم است")
        me = self._call("GET", f"{self.telegram_base}/bot{token}/getMe", "تلگرام")
        if not me.get("ok"):
            raise SocialError(400, "توکن ربات تلگرام پذیرفته نشد")
        chat = self._call("GET", f"{self.telegram_base}/bot{token}/getChat", "تلگرام", params={"chat_id": chat_id})
        if not chat.get("ok"):
            raise SocialError(400, "کانال پیدا نشد یا ربات عضو آن نیست")
        result = chat.get("result") or {}
        username = result.get("username")
        title = result.get("title") or (f"@{username}" if username else chat_id)
        return {
            "credentials": {"bot_token": token, "chat_id": chat_id, "bot_username": (me.get("result") or {}).get("username")},
            "external_id": str(result.get("id") or chat_id),
            "handle": f"@{username}" if username else chat_id,
            "title": str(title)[:120],
        }

    # ---------- connect: token verified accounts ----------

    def connect_token(self, provider: str, token: str) -> dict[str, Any]:
        token = (token or "").strip()
        if not token:
            raise SocialError(422, "access_token لازم است")
        if provider == "instagram":
            data = self._call(
                "GET",
                f"{self.instagram_base}/me",
                "اینستاگرام",
                params={"fields": "id,username,name", "access_token": token},
            )
            username = data.get("username") or ""
            return {
                "credentials": {"access_token": token},
                "external_id": str(data.get("id") or username),
                "handle": f"@{username}" if username else "",
                "title": str(data.get("name") or username or "اینستاگرام")[:120],
            }
        if provider == "youtube":
            data = self._call(
                "GET",
                f"{self.youtube_base}/channels",
                "یوتیوب",
                params={"part": "snippet", "mine": "true"},
                headers={"Authorization": f"Bearer {token}"},
            )
            items = data.get("items") or []
            if not items:
                raise SocialError(400, "کانال یوتیوبی برای این حساب پیدا نشد")
            item = items[0]
            snippet = item.get("snippet") or {}
            custom = snippet.get("customUrl") or ""
            return {
                "credentials": {"access_token": token},
                "external_id": str(item.get("id") or ""),
                "handle": custom if custom.startswith("@") or not custom else f"@{custom}",
                "title": str(snippet.get("title") or "یوتیوب")[:120],
            }
        if provider == "linkedin":
            data = self._call(
                "GET",
                f"{self.linkedin_base}/userinfo",
                "لینکدین",
                headers={"Authorization": f"Bearer {token}"},
            )
            username = data.get("preferred_username") or ""
            return {
                "credentials": {"access_token": token},
                "external_id": str(data.get("sub") or username),
                "handle": username,
                "title": str(data.get("name") or username or "لینکدین")[:120],
            }
        if provider == "x":
            data = self._call(
                "GET",
                f"{self.x_api_base}/users/me",
                "ایکس",
                params={"user.fields": "username,name"},
                headers={"Authorization": f"Bearer {token}"},
            )
            user = data.get("data") or {}
            if not user.get("id"):
                raise SocialError(400, "حساب ایکس پیدا نشد")
            return {
                "credentials": {"access_token": token},
                "external_id": str(user["id"]),
                "handle": f"@{user.get('username')}" if user.get("username") else "",
                "title": str(user.get("name") or user.get("username") or "ایکس")[:120],
            }
        raise SocialError(400, "این ارائه‌دهنده از اتصال توکنی پشتیبانی نمی‌کند")

    # ---------- connect: X OAuth 2.0 PKCE ----------

    def x_authorize_url(self, redirect_uri: str, state: str, verifier: str) -> str:
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        params = {
            "response_type": "code",
            "client_id": self.x_client_id,
            "redirect_uri": redirect_uri,
            "scope": X_SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return f"{self.x_authorize_endpoint}?{urlencode(params)}"

    def x_exchange(self, code: str, verifier: str, redirect_uri: str) -> dict[str, Any]:
        if not self.x_client_id:
            raise SocialError(503, "اتصال ایکس تنظیم نشده است")
        body: dict[str, Any] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        auth = None
        if self.x_client_secret:
            auth = (self.x_client_id, self.x_client_secret)
        else:
            body["client_id"] = self.x_client_id
        data = self._call("POST", self.x_token_url, "ایکس", data=body, headers=headers, auth=auth)
        access_token = data.get("access_token")
        if not access_token:
            raise SocialError(400, "دریافت توکن ایکس ناموفق بود")
        credentials = {
            "access_token": access_token,
            "refresh_token": data.get("refresh_token"),
            "expires_at": int(time.time()) + int(data.get("expires_in") or 7200),
        }
        profile = self.connect_token("x", access_token)
        return {
            "credentials": credentials,
            "external_id": profile["external_id"],
            "handle": profile["handle"],
            "title": profile["title"],
        }

    # ---------- publish ----------

    def publish(self, provider: str, credentials: dict[str, Any], text: str) -> dict[str, Any]:
        if provider == "telegram":
            token = credentials.get("bot_token")
            chat_id = credentials.get("chat_id")
            if not token or not chat_id:
                raise SocialError(400, "اتصال تلگرام ناقص است")
            data = self._call(
                "POST",
                f"{self.telegram_base}/bot{token}/sendMessage",
                "تلگرام",
                json={"chat_id": chat_id, "text": _clip(text, "telegram"), "disable_web_page_preview": True},
            )
            if not data.get("ok"):
                raise SocialError(400, "ارسال به تلگرام ناموفق بود")
            message_id = (data.get("result") or {}).get("message_id")
            return {"external_post_id": str(message_id) if message_id is not None else None}
        if provider == "x":
            token = credentials.get("access_token")
            if not token:
                raise SocialError(400, "اتصال ایکس ناقص است")
            data = self._call(
                "POST",
                f"{self.x_api_base}/tweets",
                "ایکس",
                json={"text": _clip(text, "x")},
                headers={"Authorization": f"Bearer {token}"},
            )
            tweet_id = (data.get("data") or {}).get("id")
            return {
                "external_post_id": str(tweet_id) if tweet_id else None,
                "url": f"https://x.com/i/web/status/{tweet_id}" if tweet_id else None,
            }
        raise SocialError(400, "ارسال خودکار فقط برای تلگرام و ایکس پشتیبانی می‌شود")
