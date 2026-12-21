"""Resolve claims against market candles and persist outcomes."""

from __future__ import annotations

from datetime import datetime, timezone

from app.data.schemas import Candle, Claim


def resolve_claim(claim: Claim, candles: list[Candle]) -> Claim:
    if claim.status == "resolved":
        return claim
    if not candles:
        return claim
    ordered = sorted(candles, key=lambda c: c.ts)
    horizon = claim.horizon_end
    if horizon is not None:
        eligible = [c for c in ordered if c.ts <= horizon]
        if len(eligible) < 2:
            return claim
        exit_price = eligible[-1].close
        entry_candidates = [c for c in ordered if c.ts >= claim.published_at]
        entry_price = entry_candidates[0].close if entry_candidates else ordered[0].close
    else:
        exit_price = ordered[-1].close
        entry_price = ordered[0].close
    if entry_price <= 0:
        return claim
    change = exit_price / entry_price - 1
    if claim.invalidation is not None:
        hit_invalidation = (
            exit_price <= claim.invalidation if claim.direction == "up" else exit_price >= claim.invalidation
        )
        if hit_invalidation:
            change = -abs(change) if claim.direction == "up" else abs(change)
    if claim.direction == "up":
        outcome = change
    elif claim.direction == "down":
        outcome = -change
    else:
        outcome = -abs(change)
    return claim.model_copy(
        update={
            "status": "resolved",
            "outcome": outcome,
            "resolved_at": datetime.now(timezone.utc),
        }
    )
