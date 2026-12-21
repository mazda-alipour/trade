"""Transparent claim scoring: Brier, calibration buckets, hit rate and Elo."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Sequence

from app.data.schemas import Claim


def brier_score(probabilities: Sequence[float], outcomes: Sequence[int]) -> float:
    if len(probabilities) != len(outcomes) or not probabilities:
        raise ValueError("equal-length non-empty sequences required")
    return sum((p - y) ** 2 for p, y in zip(probabilities, outcomes)) / len(probabilities)


def calibration_buckets(
    probabilities: Sequence[float], outcomes: Sequence[int], bins: int = 5
) -> list[dict]:
    if len(probabilities) != len(outcomes):
        raise ValueError("length mismatch")
    buckets: list[dict] = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        idx = [
            i
            for i, p in enumerate(probabilities)
            if (lo <= p < hi) or (b == bins - 1 and p == 1.0)
        ]
        if not idx:
            continue
        mean_p = sum(probabilities[i] for i in idx) / len(idx)
        observed = sum(outcomes[i] for i in idx) / len(idx)
        buckets.append(
            {
                "bucket": f"{lo:.1f}-{hi:.1f}",
                "count": len(idx),
                "mean_predicted": mean_p,
                "observed_rate": observed,
                "gap": observed - mean_p,
            }
        )
    return buckets


def claim_outcome(claim: Claim, market_price: float) -> int | None:
    """Resolve binary direction claim against market price. None if still open."""
    if claim.status != "resolved" or claim.outcome is None:
        return None
    return 1 if claim.outcome > 0 else 0


def elo_update(
    rating: float,
    opponent_rating: float,
    score: float,
    k: float = 24.0,
    expected: float | None = None,
) -> float:
    if expected is None:
        expected = 1 / (1 + 10 ** ((opponent_rating - rating) / 400))
    return rating + k * (score - expected)


@dataclass
class AnalystScore:
    analyst_id: str
    resolved: int = 0
    hits: int = 0
    brier: float | None = None
    calibration: list[dict] = field(default_factory=list)
    elo: float = 1500.0

    @property
    def hit_rate(self) -> float:
        return self.hits / self.resolved if self.resolved else 0.0

    def to_dict(self) -> dict:
        return {
            "analyst_id": self.analyst_id,
            "resolved": self.resolved,
            "hits": self.hits,
            "hit_rate": self.hit_rate,
            "brier": self.brier,
            "calibration": self.calibration,
            "elo": self.elo,
        }


def score_claims(claims: Iterable[Claim]) -> list[AnalystScore]:
    by_analyst: dict[str, list[Claim]] = {}
    for claim in claims:
        by_analyst.setdefault(claim.analyst_id, []).append(claim)
    results: list[AnalystScore] = []
    for analyst_id, items in sorted(by_analyst.items()):
        resolved = [c for c in items if c.status == "resolved" and c.outcome is not None]
        if not resolved:
            results.append(AnalystScore(analyst_id=analyst_id))
            continue
        probs: list[float] = []
        outs: list[int] = []
        rating = 1500.0
        for c in resolved:
            direction_ok = (c.outcome or 0) > 0 if c.direction == "up" else (c.outcome or 0) < 0
            y = 1 if direction_ok else 0
            p = c.stated_confidence if c.stated_confidence is not None else 0.5
            probs.append(p)
            outs.append(y)
            rating = elo_update(rating, 1500.0, float(y))
        results.append(
            AnalystScore(
                analyst_id=analyst_id,
                resolved=len(resolved),
                hits=sum(outs),
                brier=brier_score(probs, outs),
                calibration=calibration_buckets(probs, outs),
                elo=rating,
            )
        )
    return results


def reliability_adjusted_score(score: AnalystScore, ambiguity_penalty: float = 0.0) -> float:
    """Ranking score: Elo blended with hit rate, penalizing ambiguity."""
    base = score.elo + (score.hit_rate - 0.5) * 200
    return base - ambiguity_penalty * 50


def wilson_lower_bound(hits: int, n: int, z: float = 1.96) -> float:
    if n == 0:
        return 0.0
    p = hits / n
    denom = 1 + z * z / n
    center = p + z * z / (2 * n)
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return max(0.0, (center - margin) / denom)
