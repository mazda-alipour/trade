"""Environment-driven settings for the private TradeForce deployment."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_bool(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("TRADEFORCE_DATA_DIR", "data")))
    api_token: str = field(default_factory=lambda: os.getenv("TRADEFORCE_API_TOKEN", ""))
    extraction_api_url: str = field(default_factory=lambda: os.getenv("EXTRACTION_API_URL", ""))
    extraction_api_key: str = field(default_factory=lambda: os.getenv("EXTRACTION_API_KEY", ""))
    extraction_api_platforms: tuple[str, ...] = ("telegram", "x", "youtube", "instagram", "news")
    crawler_api_url: str = field(default_factory=lambda: os.getenv("CRAWLER_API_URL", ""))
    crawler_api_key: str = field(default_factory=lambda: os.getenv("CRAWLER_API_KEY", ""))
    crawler_simulate: bool = field(default_factory=lambda: _env_bool("CRAWLER_SIMULATE", "1"))
    crawler_sync_minutes: int = field(default_factory=lambda: int(os.getenv("CRAWLER_SYNC_MINUTES", "5")))
    crawler_batch_size: int = field(default_factory=lambda: int(os.getenv("CRAWLER_BATCH_SIZE", "500")))
    analysis_in_api: bool = field(default_factory=lambda: _env_bool("TRADEFORCE_ANALYSIS_IN_API", "1"))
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
