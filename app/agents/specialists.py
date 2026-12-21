"""Specialist agents producing evidence-backed views from candles only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.analytics.indicators import atr, ema, rsi, sma
from app.analytics.regime import classify_regimes
from app.data.schemas import Candle, Evidence


@dataclass
class AgentView:
    agent: str
    version: str
    action: str
    confidence: float
    thesis: str
    evidence: list[Evidence]
    invalidation: str


class TechnicalAgent:
    name = "technical"
    version = "1.0"

    def analyze(self, candles: Sequence[Candle]) -> AgentView:
        closes = [c.close for c in candles]
        if len(closes) < 30:
            return AgentView(self.name, self.version, "hold", 0.2, "insufficient history", [], "n/a")
        fast = sma(closes, 10)[-1] or closes[-1]
        slow = sma(closes, 30)[-1] or closes[-1]
        rsi_val = [v for v in rsi(closes, 14) if v is not None][-1]
        atr_val = [v for v in atr(candles, 14) if v is not None][-1]
        regime = classify_regimes(candles)[-1]
        if fast > slow and rsi_val < 70:
            action, confidence = "buy", min(0.85, 0.5 + (fast / slow - 1) * 8)
            thesis = f"SMA10 above SMA30, RSI {rsi_val:.1f}, regime {regime}"
            invalidation = f"close below {slow:.2f} or ATR expansion above {atr_val * 2:.2f}"
        elif fast < slow and rsi_val > 30:
            action, confidence = "sell", min(0.85, 0.5 + (1 - fast / slow) * 8)
            thesis = f"SMA10 below SMA30, RSI {rsi_val:.1f}, regime {regime}"
            invalidation = f"close above {slow:.2f}"
        else:
            action, confidence = "hold", 0.4
            thesis = f"mixed signals, RSI {rsi_val:.1f}, regime {regime}"
            invalidation = f"break outside SMA30 {slow:.2f}"
        evidence = [
            Evidence(kind="indicator", ref="sma10/sma30", summary=f"SMA10={fast:.2f} SMA30={slow:.2f}"),
            Evidence(kind="indicator", ref="rsi14", summary=f"RSI={rsi_val:.2f}"),
            Evidence(kind="regime", ref="regime", summary=f"regime={regime}"),
        ]
        return AgentView(self.name, self.version, action, round(confidence, 3), thesis, evidence, invalidation)


class SentimentAgent:
    """Lexicon-based Persian/English sentiment over supplied texts."""

    name = "sentiment"
    version = "1.0"
    bullish = ("خرید", "صعود", "رشد", "buy", "bull", "long", "rally")
    bearish = ("فروش", "نزول", "ریزش", "sell", "bear", "short", "crash")

    def analyze(self, texts: Sequence[str]) -> AgentView:
        if not texts:
            return AgentView(self.name, self.version, "hold", 0.2, "no texts", [], "n/a")
        joined = " ".join(texts).lower()
        pos = sum(joined.count(w) for w in self.bullish)
        neg = sum(joined.count(w) for w in self.bearish)
        total = pos + neg
        if total == 0:
            return AgentView(self.name, self.version, "hold", 0.3, "neutral chatter", [], "n/a")
        bias = (pos - neg) / total
        action = "buy" if bias > 0.2 else "sell" if bias < -0.2 else "hold"
        confidence = round(min(0.75, 0.35 + abs(bias) * 0.4), 3)
        invalidation = "sentiment flips sign over next 24h sample"
        return AgentView(
            self.name,
            self.version,
            action,
            confidence,
            f"lexicon bias {bias:+.2f} over {len(texts)} texts",
            [Evidence(kind="text", ref=f"n={len(texts)}", summary=f"pos={pos} neg={neg}")],
            invalidation,
        )
