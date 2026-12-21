"""Paper broker: simulated fills with costs, risk gate and immutable log."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.log import ImmutableLog
from app.risk.engine import RiskEngine


@dataclass
class Position:
    symbol: str
    qty: float
    avg_price: float


@dataclass
class PaperBroker:
    cash: float
    risk: RiskEngine
    log: ImmutableLog
    fee_bps: float = 10.0
    slippage_bps: float = 5.0
    positions: dict[str, Position] = field(default_factory=dict)

    def _cost(self) -> float:
        return (self.fee_bps + self.slippage_bps) / 10_000

    def buy(self, symbol: str, notional: float, price: float, confidence: float = 0.5) -> dict:
        ok, reason = self.risk.check_order(notional, confidence)
        if not ok:
            self.log.append("paper_order_rejected", {"symbol": symbol, "reason": reason})
            return {"status": "rejected", "reason": reason}
        if notional > self.cash:
            self.log.append("paper_order_rejected", {"symbol": symbol, "reason": "insufficient cash"})
            return {"status": "rejected", "reason": "insufficient cash"}
        fill_price = price * (1 + self._cost())
        qty = notional / fill_price
        self.cash -= notional
        pos = self.positions.get(symbol)
        if pos:
            total_qty = pos.qty + qty
            pos.avg_price = (pos.avg_price * pos.qty + fill_price * qty) / total_qty
            pos.qty = total_qty
        else:
            self.positions[symbol] = Position(symbol, qty, fill_price)
        trade = {"status": "filled", "side": "buy", "symbol": symbol, "qty": qty, "price": fill_price}
        self.log.append("paper_fill", trade)
        return trade

    def sell(self, symbol: str, price: float, qty: float | None = None) -> dict:
        pos = self.positions.get(symbol)
        if not pos:
            return {"status": "rejected", "reason": "no position"}
        sell_qty = pos.qty if qty is None else min(qty, pos.qty)
        fill_price = price * (1 - self._cost())
        proceeds = sell_qty * fill_price
        pnl = (fill_price - pos.avg_price) * sell_qty
        pos.qty -= sell_qty
        if pos.qty <= 1e-12:
            del self.positions[symbol]
        self.cash += proceeds
        self.risk.record_pnl(pnl)
        trade = {"status": "filled", "side": "sell", "symbol": symbol, "qty": sell_qty, "price": fill_price, "pnl": pnl}
        self.log.append("paper_fill", trade)
        return trade

    def equity(self, prices: dict[str, float]) -> float:
        return self.cash + sum(p.qty * prices.get(s, p.avg_price) for s, p in self.positions.items())
