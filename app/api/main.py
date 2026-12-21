"""FastAPI app exposing data, signals, claims, analysts, backtests, risk and journal."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.auth import AuthError, AuthService
from app.core.log import ImmutableLog
from app.crawler.analysis import AnalysisTaskManager
from app.crawler.client import build_crawler_client
from app.crawler.schemas import (
    CrawlerMode,
    DeliveryRequest,
    GroupCreate,
    GroupUpdate,
    PegCreate,
    PegUpdate,
    TaskActionRequest,
    TaskCreate,
)
from app.crawler.service import CrawlerOfflineError, CrawlerService
from app.crawler.store import CrawlerStore
from app.data.adapters.base import DataSourceError

from app.agents.orchestrator import Orchestrator
from app.analytics.backtest import momentum_signal, run_backtest, sma_cross_signal
from app.claims.scoring import score_claims
from app.claims.store import ClaimStore
from app.core.config import Settings, get_settings
from app.data.adapters.crypto import synthetic_candles
from app.data.dq import check_candles
from app.data.schemas import Claim
from app.data.store import AnalyticsStore
from app.execution.paper import PaperBroker
from app.risk.engine import RiskEngine

DEMO_SEED = [
    {"symbol": "BTCUSDT", "market": "crypto", "start_price": 42000.0, "drift": 0.0008, "volatility": 0.022, "seed": 7},
    {"symbol": "IR_COIN", "market": "iran", "start_price": 650_000_000.0, "drift": 0.001, "volatility": 0.012, "seed": 11},
    {"symbol": "IR_GOLD18", "market": "iran", "start_price": 72_000_000.0, "drift": 0.0009, "volatility": 0.010, "seed": 13},
    {"symbol": "USD_IRR", "market": "iran", "start_price": 1_020_000.0, "drift": 0.0006, "volatility": 0.006, "seed": 17},
    {"symbol": "XAUUSD", "market": "forex", "start_price": 2350.0, "drift": 0.0003, "volatility": 0.008, "seed": 19},
]


class BacktestRequest(BaseModel):
    symbol: str
    timeframe: str = "1d"
    strategy: str = "sma_cross"
    fee_bps: float = 10.0
    slippage_bps: float = 5.0
    bars: int = 240


class JournalRequest(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class RiskConfigRequest(BaseModel):
    allocated_capital: float = Field(gt=0)
    max_monthly_loss_pct: float = Field(gt=0, le=5)


class ClaimRequest(BaseModel):
    claim: Claim

class OtpRequest(BaseModel):
    phone: str = Field(min_length=4, max_length=20)

class OtpVerifyRequest(BaseModel):
    phone: str = Field(min_length=4, max_length=20)
    code: str = Field(min_length=4, max_length=8)

class GoogleExchangeRequest(BaseModel):
    code: str = Field(min_length=4, max_length=2048)
    state: str = Field(min_length=4, max_length=512)


def _require_token(settings: Settings, authorization: str | None) -> None:
    if settings.api_token and authorization != f"Bearer {settings.api_token}":
        raise HTTPException(status_code=401, detail="unauthorized")


def create_app(settings: Settings | None = None, start_workers: bool | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.ensure_dirs()
    store = AnalyticsStore(settings.data_dir)
    claims = ClaimStore(settings.data_dir / "claims.sqlite")
    log = ImmutableLog(settings.data_dir / "immutable_log.sqlite")
    risk = RiskEngine(settings.data_dir / "risk_state.json")
    orchestrator = Orchestrator()
    crawler_store = CrawlerStore(settings.data_dir / "crawler.sqlite")
    crawler = CrawlerService(crawler_store, store, log, build_crawler_client(settings), settings, seed=True)
    workers = settings.analysis_in_api if start_workers is None else start_workers
    analysis = AnalysisTaskManager(crawler_store, log, auto_start=workers, seed_demo=True)
    auth_service = AuthService(settings.data_dir / "auth.sqlite", settings)
    if workers:
        analysis.ensure_worker()
    app = FastAPI(title="TradeForce API", version="0.2.0")
    app.state.crawler = crawler
    app.state.analysis = analysis
    app.state.crawler_store = crawler_store
    app.state.auth = auth_service

    def bearer(authorization: str | None) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            return ""
        return authorization[7:].strip()

    def auth(authorization: str | None = Header(default=None)) -> None:
        token = bearer(authorization)
        if not settings.api_token:
            return
        if token and token == settings.api_token:
            return
        if token and auth_service.session_user(token):
            return
        raise HTTPException(status_code=401, detail="unauthorized")

    def _auth_call(fn: Any) -> dict[str, Any]:
        try:
            return fn()
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    def seed_if_empty() -> None:
        if store.list_assets():
            return
        for spec in DEMO_SEED:
            candles = synthetic_candles(
                spec["symbol"],
                market=spec["market"],
                limit=260,
                start_price=spec["start_price"],
                drift=spec["drift"],
                volatility=spec["volatility"],
                seed=spec["seed"],
            )
            store.upsert_candles(candles)

    seed_if_empty()

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "ts": datetime.now(timezone.utc).isoformat()}

    @app.get("/ready")
    def ready() -> dict[str, Any]:
        return {"ready": True, "assets": len(store.list_assets()), "log_valid": log.verify()}

    @app.get("/auth/config")
    def auth_config(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        data = auth_service.public_config()
        data["user"] = auth_service.session_user(bearer(authorization))
        return data

    @app.get("/auth/me")
    def auth_me(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        user = auth_service.session_user(bearer(authorization))
        if not user:
            raise HTTPException(status_code=401, detail="unauthorized")
        return user

    @app.post("/auth/otp/request")
    def auth_otp_request(request: OtpRequest) -> dict[str, Any]:
        return _auth_call(lambda: auth_service.request_otp(request.phone))

    @app.post("/auth/otp/verify")
    def auth_otp_verify(request: OtpVerifyRequest) -> dict[str, Any]:
        return _auth_call(lambda: auth_service.verify_otp(request.phone, request.code))

    @app.get("/auth/google/url")
    def auth_google_url(next: str | None = None) -> dict[str, Any]:
        return _auth_call(lambda: {"url": auth_service.google_start_url(next)})

    @app.post("/auth/google/exchange")
    def auth_google_exchange(request: GoogleExchangeRequest) -> dict[str, Any]:
        def finish() -> dict[str, Any]:
            login_code, _ = auth_service.google_callback(request.code, request.state)
            return auth_service.exchange_login_code(login_code)

        return _auth_call(finish)

    @app.post("/auth/logout")
    def auth_logout(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        token = bearer(authorization)
        if token:
            auth_service.logout(token)
        return {"ok": True}

    @app.get("/assets", dependencies=[Depends(auth)])
    def assets() -> list[dict[str, Any]]:
        return store.list_assets()

    @app.get("/candles", dependencies=[Depends(auth)])
    def candles(symbol: str, timeframe: str = "1d", limit: int = 200) -> list[dict[str, Any]]:
        rows = store.read_candles(symbol, timeframe, min(limit, 1000))
        return [
            {
                "ts": c.ts.isoformat(),
                "open": c.open,
                "high": c.high,
                "low": c.low,
                "close": c.close,
                "volume": c.volume,
            }
            for c in rows
        ]

    @app.get("/signals", dependencies=[Depends(auth)])
    def signals() -> list[dict[str, Any]]:
        cards = []
        for asset in store.list_assets():
            series = store.read_candles(asset["symbol"], asset["timeframe"], 200, asset["market"])
            if len(series) < 30:
                continue
            card = orchestrator.run(asset["symbol"], asset["market"], asset["timeframe"], series)
            cards.append(card.model_dump(mode="json"))
        return cards

    @app.get("/claims", dependencies=[Depends(auth)])
    def list_claims(analyst_id: str | None = None) -> list[dict[str, Any]]:
        return [c.model_dump(mode="json") for c in claims.list_claims(analyst_id)]

    @app.post("/claims", dependencies=[Depends(auth)])
    def add_claim(request: ClaimRequest) -> dict[str, Any]:
        claims.upsert(request.claim)
        log.append("claim_upserted", {"claim_id": request.claim.id})
        return request.claim.model_dump(mode="json")

    @app.get("/analysts", dependencies=[Depends(auth)])
    def analysts() -> list[dict[str, Any]]:
        return [s.to_dict() for s in score_claims(claims.list_claims())]

    @app.get("/analysts/{analyst_id}/profile", dependencies=[Depends(auth)])
    def analyst_profile(analyst_id: str) -> dict[str, Any]:
        scores = [s for s in score_claims(claims.list_claims(analyst_id)) if s.analyst_id == analyst_id]
        if not scores:
            raise HTTPException(status_code=404, detail="analyst not found")
        return scores[0].to_dict()

    @app.post("/backtests", dependencies=[Depends(auth)])
    def backtests(request: BacktestRequest) -> dict[str, Any]:
        series = store.read_candles(request.symbol, request.timeframe, min(request.bars, 1000))
        if len(series) < 35:
            raise HTTPException(status_code=400, detail="not enough candles")
        signal_fn = sma_cross_signal() if request.strategy == "sma_cross" else momentum_signal()
        result = run_backtest(series, signal_fn, fee_bps=request.fee_bps, slippage_bps=request.slippage_bps)
        result.pop("equity_curve", None)
        result["trades"] = result["trades"][-20:]
        result["symbol"] = request.symbol
        result["strategy"] = request.strategy
        log.append("backtest_run", {"symbol": request.symbol, "strategy": request.strategy, "sharpe": result["sharpe"]})
        return result

    @app.get("/dq/{symbol}", dependencies=[Depends(auth)])
    def dq(symbol: str, timeframe: str = "1d") -> dict[str, Any]:
        report = check_candles(store.read_candles(symbol, timeframe, 1000))
        return report.model_dump(mode="json")

    @app.get("/paper/positions", dependencies=[Depends(auth)])
    def paper_positions() -> dict[str, Any]:
        broker = PaperBroker(cash=risk.state.allocated_capital, risk=risk, log=log)
        return {
            "cash": broker.cash,
            "positions": [asdict(p) for p in broker.positions.values()],
            "risk": risk.state.to_dict(),
        }

    @app.get("/risk/state", dependencies=[Depends(auth)])
    def risk_state() -> dict[str, Any]:
        return risk.state.to_dict()

    @app.post("/risk/config", dependencies=[Depends(auth)])
    def risk_config(request: RiskConfigRequest) -> dict[str, Any]:
        state = risk.update_config(request.allocated_capital, request.max_monthly_loss_pct)
        log.append("risk_config_updated", state.to_dict())
        return state.to_dict()

    @app.post("/risk/kill-switch", dependencies=[Depends(auth)])
    def kill_switch() -> dict[str, Any]:
        state = risk.trigger_kill_switch()
        log.append("kill_switch_triggered", {"by": "api"})
        return state.to_dict()

    @app.post("/risk/kill-switch/release", dependencies=[Depends(auth)])
    def release_kill_switch() -> dict[str, Any]:
        state = risk.release_kill_switch()
        log.append("kill_switch_released", {"by": "api"})
        return state.to_dict()

    @app.post("/journal", dependencies=[Depends(auth)])
    def add_journal(request: JournalRequest) -> dict[str, Any]:
        entry_id = claims.add_journal(request.body)
        return {"id": entry_id}

    @app.get("/journal", dependencies=[Depends(auth)])
    def list_journal() -> list[dict[str, Any]]:
        return claims.list_journal()

    @app.get("/log/verify", dependencies=[Depends(auth)])
    def verify_log() -> dict[str, Any]:
        return {"valid": log.verify(), "entries": len(log.entries())}

    @app.get("/crawler/status", dependencies=[Depends(auth)])
    def crawler_status() -> dict[str, Any]:
        return crawler.status().model_dump(mode="json")

    @app.get("/crawler/health", dependencies=[Depends(auth)])
    def crawler_health() -> dict[str, Any]:
        return {"reachable": crawler.check_health(), "mode": crawler.status().mode}

    @app.get("/crawler/groups", dependencies=[Depends(auth)])
    def crawler_groups() -> list[dict[str, Any]]:
        return [g.model_dump(mode="json") for g in crawler.list_groups()]

    @app.post("/crawler/groups", dependencies=[Depends(auth)])
    def crawler_create_group(request: GroupCreate) -> dict[str, Any]:
        try:
            group = crawler.create_group(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return group.model_dump(mode="json")

    @app.patch("/crawler/groups/{group_id}", dependencies=[Depends(auth)])
    def crawler_update_group(group_id: str, request: GroupUpdate) -> dict[str, Any]:
        try:
            group = crawler.update_group(group_id, request)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="group not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return group.model_dump(mode="json")

    @app.delete("/crawler/groups/{group_id}", dependencies=[Depends(auth)])
    def crawler_delete_group(group_id: str) -> dict[str, Any]:
        deleted, pegs = crawler.delete_group(group_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="group not found")
        return {"deleted": True, "pegs_deleted": pegs}

    @app.get("/crawler/pegs", dependencies=[Depends(auth)])
    def crawler_pegs(group_id: str | None = None) -> list[dict[str, Any]]:
        return [p.model_dump(mode="json") for p in crawler.list_pegs(group_id)]

    @app.post("/crawler/pegs", dependencies=[Depends(auth)])
    def crawler_create_peg(request: PegCreate) -> dict[str, Any]:
        try:
            peg = crawler.create_peg(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return peg.model_dump(mode="json")

    @app.patch("/crawler/pegs/{peg_id}", dependencies=[Depends(auth)])
    def crawler_update_peg(peg_id: str, request: PegUpdate) -> dict[str, Any]:
        try:
            peg = crawler.update_peg(peg_id, request)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="peg not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return peg.model_dump(mode="json")

    @app.delete("/crawler/pegs/{peg_id}", dependencies=[Depends(auth)])
    def crawler_delete_peg(peg_id: str) -> dict[str, Any]:
        if not crawler.delete_peg(peg_id):
            raise HTTPException(status_code=404, detail="peg not found")
        return {"deleted": True}

    @app.post("/crawler/pegs/{peg_id}/sync", dependencies=[Depends(auth)])
    def crawler_sync_peg(peg_id: str) -> dict[str, Any]:
        try:
            return crawler.sync_peg(peg_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="peg not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except CrawlerOfflineError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except DataSourceError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.post("/crawler/sync", dependencies=[Depends(auth)])
    def crawler_sync_all() -> dict[str, Any]:
        return {"results": crawler.sync_all_passive()}

    @app.post("/crawler/deliveries", dependencies=[Depends(auth)])
    def crawler_delivery(request: DeliveryRequest) -> dict[str, Any]:
        try:
            result = crawler.ingest(
                request.group_id,
                request.peg_id,
                request.records,
                request.cursor,
                request.mode,
                source="webhook" if request.meta.get("source") != "stream" else "stream",
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return result.model_dump(mode="json")

    @app.get("/crawler/records", dependencies=[Depends(auth)])
    def crawler_records(group_id: str | None = None, peg_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        return crawler_store.list_records(group_id=group_id, peg_id=peg_id, limit=min(max(1, limit), 1000))

    @app.post("/crawler/pegs/{peg_id}/stream/start", dependencies=[Depends(auth)])
    def crawler_stream_start(peg_id: str) -> dict[str, Any]:
        try:
            return crawler.start_stream(peg_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="peg not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except CrawlerOfflineError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/crawler/pegs/{peg_id}/stream/stop", dependencies=[Depends(auth)])
    def crawler_stream_stop(peg_id: str) -> dict[str, Any]:
        if not crawler.get_peg(peg_id):
            raise HTTPException(status_code=404, detail="peg not found")
        return crawler.stop_stream(peg_id)

    @app.get("/crawler/pegs/{peg_id}/ticks", dependencies=[Depends(auth)])
    def crawler_ticks(peg_id: str, limit: int = 50) -> list[dict[str, Any]]:
        if not crawler.get_peg(peg_id):
            raise HTTPException(status_code=404, detail="peg not found")
        return crawler.latest_ticks(peg_id, limit)

    @app.get("/crawler/tasks", dependencies=[Depends(auth)])
    def crawler_tasks(status: str | None = None, group_id: str | None = None) -> list[dict[str, Any]]:
        return [t.model_dump(mode="json") for t in analysis.list_tasks(status=status, group_id=group_id)]

    @app.post("/crawler/tasks", dependencies=[Depends(auth)])
    def crawler_create_task(request: TaskCreate) -> dict[str, Any]:
        try:
            task = analysis.create_task(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return task.model_dump(mode="json")

    @app.get("/crawler/tasks/{task_id}", dependencies=[Depends(auth)])
    def crawler_get_task(task_id: str) -> dict[str, Any]:
        detail = analysis.get_task_detail(task_id)
        if not detail:
            raise HTTPException(status_code=404, detail="task not found")
        return detail

    @app.post("/crawler/tasks/{task_id}/action", dependencies=[Depends(auth)])
    def crawler_task_action(task_id: str, request: TaskActionRequest) -> dict[str, Any]:
        try:
            task = analysis.act(task_id, request.action)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="task not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return task.model_dump(mode="json")

    @app.delete("/crawler/tasks/{task_id}", dependencies=[Depends(auth)])
    def crawler_delete_task(task_id: str) -> dict[str, Any]:
        if not analysis.delete_task(task_id):
            raise HTTPException(status_code=404, detail="task not found")
        return {"deleted": True}

    @app.on_event("shutdown")
    def shutdown_workers() -> None:
        crawler.stop_all()
        analysis.shutdown()

    return app


app = create_app()
