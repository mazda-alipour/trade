"""Lightweight scheduled jobs (APScheduler) for refresh, DQ, crawler sync and analysis."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from app.agents.orchestrator import Orchestrator
from app.core.config import Settings, get_settings
from app.core.log import ImmutableLog
from app.crawler.analysis import AnalysisTaskManager
from app.crawler.client import build_crawler_client
from app.crawler.service import CrawlerService
from app.crawler.store import CrawlerStore
from app.data.adapters.crypto import synthetic_candles
from app.data.dq import check_candles
from app.data.store import AnalyticsStore

logger = logging.getLogger("tradeforce.jobs")


def run_agent_cycle(store: AnalyticsStore, log: ImmutableLog) -> list[dict]:
    orchestrator = Orchestrator()
    cards = []
    for asset in store.list_assets():
        series = store.read_candles(asset["symbol"], asset["timeframe"], 200, asset["market"])
        if len(series) < 30:
            continue
        card = orchestrator.run(asset["symbol"], asset["market"], asset["timeframe"], series)
        log.append("signal_card", card.model_dump(mode="json"))
        cards.append(card.model_dump(mode="json"))
    return cards


def run_dq_cycle(store: AnalyticsStore) -> list[dict]:
    reports = []
    for asset in store.list_assets():
        series = store.read_candles(asset["symbol"], asset["timeframe"], 1000, asset["market"])
        reports.append(check_candles(series).model_dump(mode="json"))
    return reports


def run_demo_refresh(store: AnalyticsStore) -> int:
    candles = synthetic_candles("BTCUSDT", limit=260, start_price=42000.0, drift=0.0008, volatility=0.022, seed=7)
    return store.upsert_candles(candles)


def run_crawler_sync(service: CrawlerService) -> list[dict]:
    return service.sync_all_passive()


def run_analysis_tick(manager: AnalysisTaskManager) -> int:
    return manager.tick()


def build_scheduler(settings: Settings | None = None) -> BackgroundScheduler:
    settings = settings or get_settings()
    settings.ensure_dirs()
    store = AnalyticsStore(settings.data_dir)
    log = ImmutableLog(settings.data_dir / "immutable_log.sqlite")
    crawler_store = CrawlerStore(settings.data_dir / "crawler.sqlite")
    crawler = CrawlerService(crawler_store, store, log, build_crawler_client(settings), settings, seed=True)
    analysis = AnalysisTaskManager(crawler_store, log, auto_start=False, seed_demo=True)
    scheduler = BackgroundScheduler(timezone="UTC")

    def crawler_job() -> None:
        try:
            run_crawler_sync(crawler)
        except Exception:  # noqa: BLE001
            logger.exception("crawler sync failed")

    def analysis_job() -> None:
        try:
            run_analysis_tick(analysis)
        except Exception:  # noqa: BLE001
            logger.exception("analysis tick failed")

    def agent_job() -> None:
        try:
            run_agent_cycle(store, log)
        except Exception:  # noqa: BLE001
            logger.exception("agent cycle failed")

    def dq_job() -> None:
        try:
            run_dq_cycle(store)
        except Exception:  # noqa: BLE001
            logger.exception("dq cycle failed")

    scheduler.add_job(agent_job, "cron", hour=6, minute=0, id="agent_cycle", replace_existing=True)
    scheduler.add_job(dq_job, "interval", minutes=15, id="dq_cycle", replace_existing=True)
    scheduler.add_job(
        crawler_job,
        "interval",
        minutes=max(1, settings.crawler_sync_minutes),
        id="crawler_passive_sync",
        replace_existing=True,
    )
    scheduler.add_job(analysis_job, "interval", seconds=1, id="analysis_worker", replace_existing=True)
    scheduler.add_job(
        lambda: log.append("heartbeat", {"ts": datetime.now(timezone.utc).isoformat()}),
        "interval",
        minutes=5,
        id="heartbeat",
        replace_existing=True,
    )
    return scheduler


if __name__ == "__main__":
    import time

    logging.basicConfig(level=logging.INFO)
    scheduler = build_scheduler()
    scheduler.start()
    print("scheduler started:", [job.id for job in scheduler.get_jobs()])
    try:
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
