"""Environment-driven settings for the private TradeForce deployment."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("TRADEFORCE_DATA_DIR", "data")))
    api_token: str = field(default_factory=lambda: os.getenv("TRADEFORCE_API_TOKEN", ""))
    extraction_api_url: str = field(default_factory=lambda: os.getenv("EXTRACTION_API_URL", ""))
    extraction_api_key: str = field(default_factory=lambda: os.getenv("EXTRACTION_API_KEY", ""))
    extraction_api_platforms: tuple[str, ...] = ("telegram", "x", "youtube", "instagram", "news")
    max_monthly_loss_pct: float = field(
        default_factory=lambda: float(os.getenv("RISK_MAX_MONTHLY_LOSS_PCT", "5"))
    )
    risk_allocated_capital: float = field(
        default_factory=lambda: float(os.getenv("RISK_ALLOCATED_CAPITAL", "10000"))
    )
    llm_provider: str = field(default_factory=lambda: os.getenv("LLM_PROVIDER", "manual"))
    llm_base_url: str = field(default_factory=lambda: os.getenv("LLM_BASE_URL", ""))
    llm_api_key: str = field(default_factory=lambda: os.getenv("LLM_API_KEY", ""))

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    return Settings()
