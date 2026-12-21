"""Critic / Devil's Advocate: challenges views before a signal card ships."""

from __future__ import annotations

from dataclasses import dataclass

from app.agents.specialists import AgentView


@dataclass
class CriticVerdict:
    approved: bool
    objections: list[str]
    confidence_adjustment: float


class Critic:
    version = "1.0"

    def review(self, views: list[AgentView], min_evidence: int = 1) -> CriticVerdict:
        objections: list[str] = []
        adjustment = 0.0
        for view in views:
            if view.action != "hold" and len(view.evidence) < min_evidence:
                objections.append(f"{view.agent} lacks evidence")
                adjustment -= 0.1
            if view.confidence > 0.8:
                objections.append(f"{view.agent} overconfident ({view.confidence:.2f})")
                adjustment -= 0.1
            if "n/a" in view.invalidation:
                objections.append(f"{view.agent} has no invalidation")
                adjustment -= 0.05
        if views and any(v.action == "buy" for v in views) and any(v.action == "sell" for v in views):
            objections.append("agents disagree on direction")
            adjustment -= 0.15
        approved = not any("lacks evidence" in o or "no invalidation" in o for o in objections)
        return CriticVerdict(approved=approved, objections=objections, confidence_adjustment=round(adjustment, 3))
