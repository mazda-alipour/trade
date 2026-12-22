"""Plan checkout with Zarinpal v4 (sandbox when no merchant id is configured)."""

from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

SANDBOX_MERCHANT_ID = "1344b5d4-0048-11e5-9400-005056a2f0d0"
RIAL_PER_TOMAN = 10


class PaymentError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ZarinpalGateway:
    def __init__(
        self,
        merchant_id: str = "",
        sandbox: bool | None = None,
        base_url: str | None = None,
        client_factory: Callable[[], httpx.Client] | None = None,
    ) -> None:
        configured = (merchant_id or "").strip()
        self.sandbox = (not configured) if sandbox is None else sandbox
        self.merchant_id = configured if (configured and not self.sandbox) else (SANDBOX_MERCHANT_ID if self.sandbox else configured)
        if self.sandbox:
            self.base_url = (base_url or "https://sandbox.zarinpal.com").rstrip("/")
        else:
            self.base_url = (base_url or "https://payment.zarinpal.com").rstrip("/")
        self.client_factory = client_factory or (lambda: httpx.Client(timeout=20))

    def configure(self, merchant_id: str, sandbox: bool | None = None) -> None:
        configured = (merchant_id or "").strip()
        self.sandbox = (not configured) if sandbox is None else bool(sandbox)
        self.merchant_id = configured if (configured and not self.sandbox) else (SANDBOX_MERCHANT_ID if self.sandbox else configured)
        self.base_url = "https://sandbox.zarinpal.com" if self.sandbox else "https://payment.zarinpal.com"

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            with self.client_factory() as client:
                response = client.post(
                    f"{self.base_url}{path}",
                    json=body,
                    headers={"Accept": "application/json", "Content-Type": "application/json"},
                )
                data = response.json()
        except Exception as exc:
            raise PaymentError(502, "ارتباط با درگاه پرداخت برقرار نشد") from exc
        if not isinstance(data, dict):
            raise PaymentError(502, "پاسخ نامعتبر از درگاه پرداخت")
        return data

    def request_payment(
        self,
        amount_rial: int,
        callback_url: str,
        description: str,
        mobile: str | None = None,
        email: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "merchant_id": self.merchant_id,
            "amount": amount_rial,
            "callback_url": callback_url,
            "description": description,
        }
        metadata = {key: value for key, value in (("mobile", mobile), ("email", email)) if value}
        if metadata:
            body["metadata"] = metadata
        data = self._post("/pg/v4/payment/request.json", body)
        payload = data.get("data") or {}
        if payload.get("code") != 100 or not payload.get("authority"):
            errors = data.get("errors") or {}
            message = errors.get("message") if isinstance(errors, dict) else str(errors)
            raise PaymentError(502, f"درگاه پرداخت درخواست را نپذیرفت: {message or 'خطای نامشخص'}")
        authority = str(payload["authority"])
        return {
            "authority": authority,
            "payment_url": f"{self.base_url}/pg/StartPay/{authority}",
            "sandbox": self.sandbox,
        }

    def verify_payment(self, amount_rial: int, authority: str) -> dict[str, Any]:
        data = self._post(
            "/pg/v4/payment/verify.json",
            {"merchant_id": self.merchant_id, "amount": amount_rial, "authority": authority},
        )
        payload = data.get("data") or {}
        code = payload.get("code")
        ok = code in (100, 101)
        errors = data.get("errors") or {}
        message = None
        if not ok:
            message = errors.get("message") if isinstance(errors, dict) else str(errors)
        return {
            "ok": ok,
            "code": code,
            "ref_id": str(payload["ref_id"]) if payload.get("ref_id") is not None else None,
            "card_pan": payload.get("card_pan"),
            "message": message,
        }


class PaymentStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    plan_id TEXT NOT NULL,
                    buyer_id INTEGER NOT NULL,
                    amount_toman REAL NOT NULL DEFAULT 0,
                    amount_rial INTEGER NOT NULL DEFAULT 0,
                    authority TEXT UNIQUE,
                    status TEXT NOT NULL DEFAULT 'pending',
                    ref_id TEXT,
                    card_pan TEXT,
                    payment_url TEXT,
                    sandbox INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    paid_at TEXT
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    def _order_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["sandbox"] = bool(data["sandbox"])
        return data

    def create_order(
        self,
        plan_id: str,
        buyer_id: int,
        amount_toman: float,
        status: str = "pending",
        ref_id: str | None = None,
        paid_at: str | None = None,
    ) -> dict[str, Any]:
        order = {
            "id": f"ord-{secrets.token_hex(6)}",
            "plan_id": plan_id,
            "buyer_id": buyer_id,
            "amount_toman": float(amount_toman),
            "amount_rial": int(round(float(amount_toman) * RIAL_PER_TOMAN)),
            "authority": None,
            "status": status,
            "ref_id": ref_id,
            "card_pan": None,
            "payment_url": None,
            "sandbox": 0,
            "error": None,
            "created_at": _now_iso(),
            "paid_at": paid_at,
        }
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO orders (id, plan_id, buyer_id, amount_toman, amount_rial, authority, status, ref_id, card_pan, payment_url, sandbox, error, created_at, paid_at)
                VALUES (:id, :plan_id, :buyer_id, :amount_toman, :amount_rial, :authority, :status, :ref_id, :card_pan, :payment_url, :sandbox, :error, :created_at, :paid_at)
                """,
                order,
            )
        return order

    def attach_payment(self, order_id: str, authority: str, payment_url: str, sandbox: bool) -> dict[str, Any]:
        with self._connect() as con:
            con.execute(
                "UPDATE orders SET authority = ?, payment_url = ?, sandbox = ? WHERE id = ?",
                (authority, payment_url, 1 if sandbox else 0, order_id),
            )
            row = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._order_dict(row)

    def mark_failed(self, order_id: str, error: str, status: str = "failed") -> dict[str, Any] | None:
        with self._connect() as con:
            con.execute("UPDATE orders SET status = ?, error = ? WHERE id = ? AND status != 'paid'", (status, error[:500], order_id))
            row = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._order_dict(row) if row else None

    def mark_paid(self, order_id: str, ref_id: str | None, card_pan: str | None = None) -> dict[str, Any] | None:
        now = _now_iso()
        with self._connect() as con:
            con.execute(
                "UPDATE orders SET status = 'paid', ref_id = COALESCE(?, ref_id), card_pan = COALESCE(?, card_pan), paid_at = ?, error = NULL WHERE id = ?",
                (ref_id, card_pan, now, order_id),
            )
            row = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._order_dict(row) if row else None

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return self._order_dict(row) if row else None

    def get_by_authority(self, authority: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM orders WHERE authority = ?", (authority,)).fetchone()
        return self._order_dict(row) if row else None

    def get_paid_for_plan(self, buyer_id: int, plan_id: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute(
                "SELECT * FROM orders WHERE buyer_id = ? AND plan_id = ? AND status = 'paid' ORDER BY paid_at DESC LIMIT 1",
                (buyer_id, plan_id),
            ).fetchone()
        return self._order_dict(row) if row else None

    def paid_plan_ids(self, buyer_id: int) -> set[str]:
        with self._connect() as con:
            rows = con.execute("SELECT DISTINCT plan_id FROM orders WHERE buyer_id = ? AND status = 'paid'", (buyer_id,)).fetchall()
        return {row["plan_id"] for row in rows}

    def list_orders(self, buyer_id: int | None = None) -> list[dict[str, Any]]:
        with self._connect() as con:
            if buyer_id is None:
                rows = con.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()
            else:
                rows = con.execute("SELECT * FROM orders WHERE buyer_id = ? ORDER BY created_at DESC", (buyer_id,)).fetchall()
        return [self._order_dict(row) for row in rows]
