"""Hard risk limits: 5% monthly loss cap, per-trade sizing, kill-switch. Never LLM-driven."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class RiskState:
    allocated_capital: float
    max_monthly_loss_pct: float = 5.0
    month_realized_pnl: float = 0.0
    kill_switch: bool = False
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def monthly_loss_limit(self) -> float:
        return self.allocated_capital * self.max_monthly_loss_pct / 100

    @property
    def halted(self) -> bool:
        return self.kill_switch or self.month_realized_pnl <= -self.monthly_loss_limit

    def to_dict(self) -> dict:
        return asdict(self) | {
            "monthly_loss_limit": self.monthly_loss_limit,
            "halted": self.halted,
        }


class RiskEngine:
    def __init__(self, state_path: Path | str, state: RiskState | None = None) -> None:
        self.path = Path(state_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.state = state or self._load()

    def _load(self) -> RiskState:
        if self.path.exists():
            return RiskState(**json.loads(self.path.read_text(encoding="utf-8")))
        return RiskState(allocated_capital=10_000.0)

    def _save(self) -> None:
        self.state.updated_at = datetime.now(timezone.utc).isoformat()
        self.path.write_text(json.dumps(asdict(self.state), ensure_ascii=False), encoding="utf-8")

    def update_config(self, allocated_capital: float, max_monthly_loss_pct: float) -> RiskState:
        if allocated_capital <= 0:
            raise ValueError("capital must be positive")
        if not 0 < max_monthly_loss_pct <= 5:
            raise ValueError("monthly loss cap must be in (0, 5]")
        self.state.allocated_capital = allocated_capital
        self.state.max_monthly_loss_pct = max_monthly_loss_pct
        self._save()
        return self.state

    def record_pnl(self, pnl: float) -> RiskState:
        self.state.month_realized_pnl += pnl
        self._save()
        return self.state

    def reset_month(self) -> RiskState:
        self.state.month_realized_pnl = 0.0
        self.state.kill_switch = False
        self._save()
        return self.state

    def trigger_kill_switch(self) -> RiskState:
        self.state.kill_switch = True
        self._save()
        return self.state

    def release_kill_switch(self) -> RiskState:
        self.state.kill_switch = False
        self._save()
        return self.state

    def check_order(self, notional: float, confidence: float = 0.5) -> tuple[bool, str]:
        if self.state.halted:
            return False, "risk halted: kill-switch or monthly loss limit reached"
        if notional <= 0:
            return False, "notional must be positive"
        max_trade = self.state.allocated_capital * 0.1 * max(0.25, min(1.0, confidence))
        if notional > max_trade:
            return False, f"notional {notional:.2f} exceeds per-trade cap {max_trade:.2f}"
        return True, "ok"
