"""Event-driven long/flat backtester with realistic costs and next-open execution."""

from __future__ import annotations

import math
import statistics
from typing import Callable, Sequence

from app.analytics.indicators import max_drawdown
from app.data.schemas import Candle

SignalFn = Callable[[Sequence[float], int], int]


def sma_cross_signal(fast: int = 10, slow: int = 30) -> SignalFn:
    def signal(closes: Sequence[float], i: int) -> int:
        if i + 1 < slow:
            return 0
        fast_now = sum(closes[i - fast + 1 : i + 1]) / fast
        slow_now = sum(closes[i - slow + 1 : i + 1]) / slow
        return 1 if fast_now > slow_now else 0

    return signal


def momentum_signal(lookback: int = 20) -> SignalFn:
    def signal(closes: Sequence[float], i: int) -> int:
        if i < lookback:
            return 0
        return 1 if closes[i] > closes[i - lookback] else 0

    return signal


def run_backtest(
    candles: Sequence[Candle],
    signal_fn: SignalFn,
    initial_cash: float = 10_000.0,
    fee_bps: float = 10.0,
    slippage_bps: float = 5.0,
    spread_bps: float = 5.0,
    bars_per_year: int = 252,
) -> dict:
    if len(candles) < 2:
        raise ValueError("at least two candles are required")
    cost_rate = (fee_bps + slippage_bps + spread_bps / 2) / 10_000
    cash = initial_cash
    qty = 0.0
    entry_price = 0.0
    entry_cost = 0.0
    trades: list[dict] = []
    equity_curve: list[float] = []
    fees_paid = 0.0
    pending_signal = 0

    for i, candle in enumerate(candles):
        if i > 0 and pending_signal == 1 and qty == 0.0:
            price = candle.open * (1 + cost_rate)
            qty = cash / price
            entry_cost = cash
            entry_price = candle.open
            fees_paid += cash * (cost_rate / (1 + cost_rate))
            cash = 0.0
            trades.append({"ts": candle.ts.isoformat(), "side": "buy", "price": candle.open, "qty": qty})
        elif i > 0 and pending_signal == 0 and qty > 0.0:
            price = candle.open * (1 - cost_rate)
            proceeds = qty * price
            pnl = proceeds - entry_cost
            fees_paid += proceeds * (cost_rate / (1 - cost_rate)) if cost_rate < 1 else 0.0
            trades.append(
                {
                    "ts": candle.ts.isoformat(),
                    "side": "sell",
                    "price": candle.open,
                    "qty": qty,
                    "pnl": pnl,
                    "return": pnl / entry_cost if entry_cost else 0.0,
                }
            )
            cash = proceeds
            qty = 0.0
        equity_curve.append(cash + qty * candle.close)
        closes = [c.close for c in candles[: i + 1]]
        pending_signal = 1 if signal_fn(closes, i) else 0

    if qty > 0.0:
        last = candles[-1]
        price = last.close * (1 - cost_rate)
        proceeds = qty * price
        pnl = proceeds - entry_cost
        trades.append(
            {
                "ts": last.ts.isoformat(),
                "side": "sell",
                "price": last.close,
                "qty": qty,
                "pnl": pnl,
                "return": pnl / entry_cost if entry_cost else 0.0,
            }
        )
        cash = proceeds
        qty = 0.0
        equity_curve[-1] = cash

    total_return = cash / initial_cash - 1
    daily_returns = [
        equity_curve[i] / equity_curve[i - 1] - 1 for i in range(1, len(equity_curve)) if equity_curve[i - 1] > 0
    ]
    sharpe = 0.0
    if len(daily_returns) > 1:
        std = statistics.pstdev(daily_returns)
        if std > 0:
            sharpe = statistics.fmean(daily_returns) / std * math.sqrt(bars_per_year)
    sells = [t for t in trades if t["side"] == "sell"]
    wins = [t for t in sells if t.get("pnl", 0) > 0]
    return {
        "initial_cash": initial_cash,
        "final_equity": cash,
        "total_return": total_return,
        "sharpe": sharpe,
        "max_drawdown": max_drawdown(equity_curve),
        "trades_count": len(sells),
        "win_rate": len(wins) / len(sells) if sells else 0.0,
        "fees_paid": fees_paid,
        "bars": len(candles),
        "equity_curve": equity_curve,
        "trades": trades,
    }
