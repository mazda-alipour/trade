"""Baseline regime detection: trend up/down, range, high volatility."""

from __future__ import annotations

import math
import statistics
from typing import Sequence

from app.data.schemas import Candle


def classify_regimes(candles: Sequence[Candle], window: int = 20) -> list[str]:
    closes = [c.close for c in candles]
    rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes)) if closes[i - 1] > 0]
    labels: list[str] = []
    for i in range(len(closes)):
        if i < window:
            labels.append("unknown")
            continue
        window_rets = [
            closes[j] / closes[j - 1] - 1 for j in range(max(1, i - window + 1), i + 1) if closes[j - 1] > 0
        ]
        vol = statistics.pstdev(window_rets) * math.sqrt(252) if len(window_rets) >= 2 else 0.0
        recent = closes[i - window + 1 : i + 1]
        slope = recent[-1] / recent[0] - 1
        sma = sum(recent) / len(recent)
        base_ret = rets[-min(len(rets), 60) :] if rets else []
        med_vol = (
            statistics.median([abs(x) for x in base_ret]) * math.sqrt(252) if base_ret else 0.0
        )
        if med_vol > 0 and vol > med_vol * 2.0:
            labels.append("high_vol")
        elif slope > 0.03 and closes[i] > sma:
            labels.append("trend_up")
        elif slope < -0.03 and closes[i] < sma:
            labels.append("trend_down")
        else:
            labels.append("range")
    return labels
