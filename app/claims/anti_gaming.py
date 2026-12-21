"""Anti-gaming detectors: copy, delay, deletion, vagueness and pump patterns."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.data.schemas import Claim


@dataclass
class GamingFlag:
    code: str
    severity: str
    detail: str


def detect_vagueness(claim: Claim, max_ambiguity: float = 0.6) -> list[GamingFlag]:
    flags: list[GamingFlag] = []
    if claim.ambiguity_score > max_ambiguity:
        flags.append(GamingFlag("vagueness", "warning", f"ambiguity {claim.ambiguity_score:.2f}"))
    if claim.horizon_end is None:
        flags.append(GamingFlag("no_horizon", "warning", "claim has no invalidation horizon"))
    if claim.invalidation is None:
        flags.append(GamingFlag("no_invalidation", "warning", "claim has no invalidation level"))
    return flags


def detect_copycats(
    claims: Sequence[Claim], window_seconds: float = 3600.0
) -> list[GamingFlag]:
    flags: list[GamingFlag] = []
    ordered = sorted(claims, key=lambda c: c.published_at)
    for i, current in enumerate(ordered):
        for previous in ordered[:i]:
            if previous.analyst_id == current.analyst_id:
                continue
            delta = (current.published_at - previous.published_at).total_seconds()
            if 0 <= delta <= window_seconds and previous.asset == current.asset:
                if previous.direction == current.direction and (
                    previous.target_price is None
                    or current.target_price is None
                    or abs(previous.target_price - current.target_price) <= 0.01 * previous.target_price
                ):
                    flags.append(
                        GamingFlag(
                            "possible_copy",
                            "warning",
                            f"{current.analyst_id} mirrors {previous.analyst_id} on {current.asset}",
                        )
                    )
    return flags


def detect_deleted_or_edited(original: Claim, current: Claim) -> list[GamingFlag]:
    flags: list[GamingFlag] = []
    if original.snapshot_hash and current.snapshot_hash and original.snapshot_hash != current.snapshot_hash:
        flags.append(GamingFlag("edited_after_publish", "error", "snapshot hash changed"))
    if original.raw_text != current.raw_text:
        flags.append(GamingFlag("edited_after_publish", "error", "text changed"))
    return flags


def detect_pump_pattern(claim: Claim, recent_price_change_pct: float, threshold_pct: float = 20.0) -> list[GamingFlag]:
    flags: list[GamingFlag] = []
    if claim.direction == "up" and recent_price_change_pct >= threshold_pct:
        flags.append(
            GamingFlag(
                "pump_timing",
                "warning",
                f"bullish claim after {recent_price_change_pct:.1f}% run-up",
            )
        )
    return flags


def aggregate_flags(flags: Sequence[GamingFlag]) -> dict:
    return {
        "count": len(flags),
        "errors": sum(1 for f in flags if f.severity == "error"),
        "warnings": sum(1 for f in flags if f.severity == "warning"),
        "codes": sorted({f.code for f in flags}),
    }
