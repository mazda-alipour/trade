"""Deterministic orchestrator: specialists -> critic -> signal card."""

from __future__ import annotations

import hashlib
from typing import Sequence

from app.agents.critic import Critic
from app.agents.specialists import AgentView, SentimentAgent, TechnicalAgent
from app.analytics.regime import classify_regimes
from app.data.schemas import Candle, Evidence, SignalCard


class Orchestrator:
    def __init__(self) -> None:
        self.technical = TechnicalAgent()
        self.sentiment = SentimentAgent()
        self.critic = Critic()

    def run(
        self,
        asset: str,
        market: str,
        timeframe: str,
        candles: Sequence[Candle],
        texts: Sequence[str] | None = None,
    ) -> SignalCard:
        views: list[AgentView] = [self.technical.analyze(candles)]
        if texts:
            views.append(self.sentiment.analyze(texts))
        verdict = self.critic.review(views)
        technical_view = views[0]
        action = technical_view.action if verdict.approved else "hold"
        confidence = max(0.0, min(1.0, technical_view.confidence + verdict.confidence_adjustment))
        if action == "hold" and technical_view.action != "hold":
            confidence = min(confidence, 0.35)
        regime = classify_regimes(candles)[-1] if candles else "unknown"
        evidence: list[Evidence] = [e for v in views for e in v.evidence]
        if verdict.objections:
            evidence.append(
                Evidence(kind="critic", ref="critic", summary="; ".join(verdict.objections))
            )
        digest = hashlib.sha256(
            f"{asset}:{market}:{timeframe}:{action}:{confidence}:{len(candles)}".encode()
        ).hexdigest()[:12]
        return SignalCard(
            id=f"sig-{digest}",
            asset=asset,
            market=market,
            timeframe=timeframe,
            action=action,
            thesis=technical_view.thesis,
            evidence=evidence,
            confidence=round(confidence, 3),
            invalidation=technical_view.invalidation,
            regime=regime,
            agent_versions={v.agent: v.version for v in views} | {"critic": self.critic.version},
            risk_notes=", ".join(verdict.objections) if verdict.objections else "no objections",
        )
