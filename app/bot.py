"""Minimal Telegram bot for private status alerts and kill-switch control."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

from app.risk.engine import RiskEngine

TELEGRAM_API = "https://api.telegram.org"


def handle_command(text: str, risk: RiskEngine) -> str:
    command = text.strip().split()[0] if text.strip() else ""
    state = risk.state
    if command == "/status":
        return (
            f"TradeForce: {'HALTED' if state.halted else 'ACTIVE'} | "
            f"PnL {state.month_realized_pnl:.0f} / limit {state.monthly_loss_limit:.0f} | "
            f"kill_switch={state.kill_switch}"
        )
    if command == "/kill":
        risk.trigger_kill_switch()
        return "kill-switch activated: all orders halted"
    if command == "/release":
        risk.release_kill_switch()
        return "kill-switch released"
    return "commands: /status /kill /release"


def poll_once(token: str, risk: RiskEngine, offset: int | None = None, timeout: float = 10.0) -> tuple[list[dict[str, Any]], int | None]:
    params: dict[str, Any] = {"timeout": 0}
    if offset is not None:
        params["offset"] = offset
    response = httpx.get(f"{TELEGRAM_API}/bot{token}/getUpdates", params=params, timeout=timeout)
    response.raise_for_status()
    updates = response.json().get("result", [])
    next_offset = offset
    for update in updates:
        next_offset = update["update_id"] + 1
        message = update.get("message") or {}
        chat_id = message.get("chat", {}).get("id")
        text = message.get("text", "")
        if chat_id is None:
            continue
        reply = handle_command(text, risk)
        httpx.post(
            f"{TELEGRAM_API}/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": reply},
            timeout=timeout,
        )
    return updates, next_offset


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")
    data_dir = Path(os.getenv("TRADEFORCE_DATA_DIR", "data"))
    risk = RiskEngine(data_dir / "risk_state.json")
    offset: int | None = None
    while True:
        try:
            _, offset = poll_once(token, risk, offset)
        except Exception as exc:  # noqa: BLE001
            print(json.dumps({"error": str(exc)}))
        time.sleep(2)


if __name__ == "__main__":
    main()
