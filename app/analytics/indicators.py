"""Pure-Python technical indicators (no heavy dependencies)."""

from __future__ import annotations

import math
import statistics
from typing import Sequence

from app.data.schemas import Candle


def sma(values: Sequence[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("period must be positive")
    out: list[float | None] = [None] * len(values)
    running = 0.0
    for i, value in enumerate(values):
        running += value
        if i >= period:
            running -= values[i - period]
        if i >= period - 1:
            out[i] = running / period
    return out


def ema(values: Sequence[float], period: int) -> list[float | None]:
    if period <= 0:
        raise ValueError("period must be positive")
    out: list[float | None] = [None] * len(values)
    if not values:
        return out
    alpha = 2 / (period + 1)
    current = values[0]
    out[0] = current
    for i in range(1, len(values)):
        current = values[i] * alpha + current * (1 - alpha)
        out[i] = current
    return out


def rsi(closes: Sequence[float], period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    if len(closes) <= period:
        return out
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    out[period] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    for i in range(period + 1, len(closes)):
        avg_gain = (avg_gain * (period - 1) + gains[i - 1]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i - 1]) / period
        out[i] = 100.0 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
    return out


def atr(candles: Sequence[Candle], period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(candles)
    if len(candles) <= period:
        return out
    trs: list[float] = []
    for i in range(1, len(candles)):
        prev_close = candles[i - 1].close
        c = candles[i]
        trs.append(max(c.high - c.low, abs(c.high - prev_close), abs(c.low - prev_close)))
    current = sum(trs[:period]) / period
    out[period] = current
    for i in range(period + 1, len(candles)):
        current = (current * (period - 1) + trs[i - 1]) / period
        out[i] = current
    return out


def returns(values: Sequence[float]) -> list[float]:
    return [values[i] / values[i - 1] - 1 for i in range(1, len(values)) if values[i - 1] != 0]


def rolling_vol(returns_seq: Sequence[float], period: int = 20, annualization: int = 252) -> list[float | None]:
    out: list[float | None] = [None] * len(returns_seq)
    if period < 2:
        raise ValueError("period must be >= 2")
    for i in range(period - 1, len(returns_seq)):
        window = returns_seq[i - period + 1 : i + 1]
        out[i] = statistics.pstdev(window) * math.sqrt(annualization)
    return out


def max_drawdown(equity: Sequence[float]) -> float:
    peak = -float("inf")
    worst = 0.0
    for value in equity:
        peak = max(peak, value)
        if peak > 0:
            worst = min(worst, value / peak - 1)
    return worst
