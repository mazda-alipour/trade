"""FastAPI app exposing data, signals, claims, analysts, backtests, risk and journal."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.auth import SECTIONS, AuthError, AuthService
from app.content import ContentError, ContentStore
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

class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(default="manual", pattern="^(manual|file|link)$")
    content: str | None = Field(default=None, max_length=5_000_000)
    rows: list[Any] | None = None
    source_url: str | None = Field(default=None, max_length=500)

class PlanCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    kind: str = Field(default="investment", pattern="^(investment|training|signal|other)$")
    summary: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=8000)
    price: float = Field(default=0, ge=0)
    duration: str = Field(default="", max_length=80)
    contact_url: str = Field(default="", max_length=500)
    published: bool = False

class PlanUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    kind: str | None = Field(default=None, pattern="^(investment|training|signal|other)$")
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=8000)
    price: float | None = Field(default=None, ge=0)
    duration: str | None = Field(default=None, max_length=80)
    contact_url: str | None = Field(default=None, max_length=500)
    published: bool | None = None

class PostCreate(BaseModel):
    kind: str = Field(default="tweet", pattern="^(tweet|blog)$")
    title: str = Field(default="", max_length=180)
    slug: str | None = Field(default=None, max_length=80)
    category: str = Field(default="تحلیل", max_length=60)
    body: str = Field(min_length=1, max_length=20000)
    published: bool = True

class PostUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=180)
    category: str | None = Field(default=None, max_length=60)
    body: str | None = Field(default=None, max_length=20000)
    published: bool | None = None

class SourceCreate(BaseModel):
    provider: str = Field(default="other", pattern="^(telegram|x|instagram|youtube|website|other)$")
    title: str = Field(min_length=1, max_length=120)
    handle: str = Field(default="", max_length=120)
    url: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=500)

class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(consumer|analyst|admin)$")

class PermissionsUpdate(BaseModel):
    sections: list[str]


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
    content = ContentStore(settings.data_dir / "content.sqlite")
    if workers:
        analysis.ensure_worker()
    app = FastAPI(title="TradeForce API", version="0.2.0")
    app.state.crawler = crawler
    app.state.analysis = analysis
    app.state.crawler_store = crawler_store
    app.state.auth = auth_service
    app.state.content = content

    def bearer(authorization: str | None) -> str:
        if not authorization or not authorization.startswith("Bearer "):
            return ""
        return authorization[7:].strip()

    def resolve_user(authorization: str | None) -> tuple[dict[str, Any] | None, bool]:
        token = bearer(authorization)
        if settings.api_token and token == settings.api_token:
            return {
                "id": 0,
                "phone": None,
                "email": None,
                "name": "API Token",
                "avatar": None,
                "provider": "token",
                "role": "admin",
            }, True
        if token:
            user = auth_service.session_user(token)
            if user:
                return user, False
        return None, False

    def auth(authorization: str | None = Header(default=None)) -> None:
        token = bearer(authorization)
        if not settings.api_token:
            return
        if token and token == settings.api_token:
            return
        if token and auth_service.session_user(token):
            return
        raise HTTPException(status_code=401, detail="unauthorized")

    def current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        user, _ = resolve_user(authorization)
        if not user:
            raise HTTPException(status_code=401, detail="unauthorized")
        return user

    def require_section(section: str):
        def dependency(authorization: str | None = Header(default=None)) -> dict[str, Any]:
            user, is_static = resolve_user(authorization)
            if not user:
                raise HTTPException(status_code=401, detail="unauthorized")
            if is_static:
                return user
            if section not in auth_service.effective_sections(user):
                raise HTTPException(status_code=403, detail="دسترسی این بخش برای نقش شما فعال نیست")
            return user

        return dependency

    def require_manager(section: str):
        def dependency(user: dict[str, Any] = Depends(require_section(section))) -> dict[str, Any]:
            if user.get("role") not in ("analyst", "admin"):
                raise HTTPException(status_code=403, detail="این عملیات فقط برای تحلیلگر و ادمین است")
            return user

        return dependency

    def _content_call(fn: Any) -> Any:
        try:
            return fn()
        except ContentError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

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
        user, is_static = resolve_user(authorization)
        data["user"] = user
        data["sections"] = (list(SECTIONS) if is_static else auth_service.effective_sections(user)) if user else []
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

    @app.get("/signals", dependencies=[Depends(require_section("signals"))])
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

    @app.get("/analysts", dependencies=[Depends(require_section("analysts"))])
    def analysts() -> list[dict[str, Any]]:
        return [s.to_dict() for s in score_claims(claims.list_claims())]

    @app.get("/analysts/{analyst_id}/profile", dependencies=[Depends(require_section("analysts"))])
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

    @app.get("/risk/state", dependencies=[Depends(require_section("risk"))])
    def risk_state() -> dict[str, Any]:
        return risk.state.to_dict()

    @app.post("/risk/config", dependencies=[Depends(require_manager("risk"))])
    def risk_config(request: RiskConfigRequest) -> dict[str, Any]:
        state = risk.update_config(request.allocated_capital, request.max_monthly_loss_pct)
        log.append("risk_config_updated", state.to_dict())
        return state.to_dict()

    @app.post("/risk/kill-switch", dependencies=[Depends(require_manager("risk"))])
    def kill_switch() -> dict[str, Any]:
        state = risk.trigger_kill_switch()
        log.append("kill_switch_triggered", {"by": "api"})
        return state.to_dict()

    @app.post("/risk/kill-switch/release", dependencies=[Depends(require_manager("risk"))])
    def release_kill_switch() -> dict[str, Any]:
        state = risk.release_kill_switch()
        log.append("kill_switch_released", {"by": "api"})
        return state.to_dict()

    @app.post("/journal", dependencies=[Depends(require_section("journal"))])
    def add_journal(request: JournalRequest) -> dict[str, Any]:
        entry_id = claims.add_journal(request.body)
        return {"id": entry_id}

    @app.get("/journal", dependencies=[Depends(require_section("journal"))])
    def list_journal() -> list[dict[str, Any]]:
        return claims.list_journal()

    @app.get("/log/verify", dependencies=[Depends(auth)])
    def verify_log() -> dict[str, Any]:
        return {"valid": log.verify(), "entries": len(log.entries())}

    @app.get("/crawler/status", dependencies=[Depends(require_section("crawler"))])
    def crawler_status() -> dict[str, Any]:
        return crawler.status().model_dump(mode="json")

    @app.get("/crawler/health", dependencies=[Depends(require_section("crawler"))])
    def crawler_health() -> dict[str, Any]:
        return {"reachable": crawler.check_health(), "mode": crawler.status().mode}

    @app.get("/crawler/groups", dependencies=[Depends(require_section("crawler"))])
    def crawler_groups() -> list[dict[str, Any]]:
        return [g.model_dump(mode="json") for g in crawler.list_groups()]

    @app.post("/crawler/groups", dependencies=[Depends(require_section("crawler"))])
    def crawler_create_group(request: GroupCreate) -> dict[str, Any]:
        try:
            group = crawler.create_group(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return group.model_dump(mode="json")

    @app.patch("/crawler/groups/{group_id}", dependencies=[Depends(require_section("crawler"))])
    def crawler_update_group(group_id: str, request: GroupUpdate) -> dict[str, Any]:
        try:
            group = crawler.update_group(group_id, request)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="group not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return group.model_dump(mode="json")

    @app.delete("/crawler/groups/{group_id}", dependencies=[Depends(require_section("crawler"))])
    def crawler_delete_group(group_id: str) -> dict[str, Any]:
        deleted, pegs = crawler.delete_group(group_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="group not found")
        return {"deleted": True, "pegs_deleted": pegs}

    @app.get("/crawler/pegs", dependencies=[Depends(require_section("crawler"))])
    def crawler_pegs(group_id: str | None = None) -> list[dict[str, Any]]:
        return [p.model_dump(mode="json") for p in crawler.list_pegs(group_id)]

    @app.post("/crawler/pegs", dependencies=[Depends(require_section("crawler"))])
    def crawler_create_peg(request: PegCreate) -> dict[str, Any]:
        try:
            peg = crawler.create_peg(request)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return peg.model_dump(mode="json")

    @app.patch("/crawler/pegs/{peg_id}", dependencies=[Depends(require_section("crawler"))])
    def crawler_update_peg(peg_id: str, request: PegUpdate) -> dict[str, Any]:
        try:
            peg = crawler.update_peg(peg_id, request)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="peg not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return peg.model_dump(mode="json")

    @app.delete("/crawler/pegs/{peg_id}", dependencies=[Depends(require_section("crawler"))])
    def crawler_delete_peg(peg_id: str) -> dict[str, Any]:
        if not crawler.delete_peg(peg_id):
            raise HTTPException(status_code=404, detail="peg not found")
        return {"deleted": True}

    @app.post("/crawler/pegs/{peg_id}/sync", dependencies=[Depends(require_section("crawler"))])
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

    @app.post("/crawler/sync", dependencies=[Depends(require_section("crawler"))])
    def crawler_sync_all() -> dict[str, Any]:
        return {"results": crawler.sync_all_passive()}

    @app.post("/crawler/deliveries", dependencies=[Depends(require_section("crawler"))])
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

    @app.get("/crawler/records", dependencies=[Depends(require_section("crawler"))])
    def crawler_records(group_id: str | None = None, peg_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        return crawler_store.list_records(group_id=group_id, peg_id=peg_id, limit=min(max(1, limit), 1000))

    @app.post("/crawler/pegs/{peg_id}/stream/start", dependencies=[Depends(require_section("crawler"))])
    def crawler_stream_start(peg_id: str) -> dict[str, Any]:
        try:
            return crawler.start_stream(peg_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="peg not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except CrawlerOfflineError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.post("/crawler/pegs/{peg_id}/stream/stop", dependencies=[Depends(require_section("crawler"))])
    def crawler_stream_stop(peg_id: str) -> dict[str, Any]:
        if not crawler.get_peg(peg_id):
            raise HTTPException(status_code=404, detail="peg not found")
        return crawler.stop_stream(peg_id)

    @app.get("/crawler/pegs/{peg_id}/ticks", dependencies=[Depends(require_section("crawler"))])
    def crawler_ticks(peg_id: str, limit: int = 50) -> list[dict[str, Any]]:
        if not crawler.get_peg(peg_id):
            raise HTTPException(status_code=404, detail="peg not found")
        return crawler.latest_ticks(peg_id, limit)

    def task_visible(user: dict[str, Any], task: Any) -> bool:
        if user.get("role") == "admin":
            return True
        return getattr(task, "owner_id", None) == user.get("id")

    @app.get("/crawler/tasks")
    def crawler_tasks(status: str | None = None, group_id: str | None = None, user: dict[str, Any] = Depends(require_section("analysis"))) -> list[dict[str, Any]]:
        tasks = analysis.list_tasks(status=status, group_id=group_id)
        return [t.model_dump(mode="json") for t in tasks if task_visible(user, t)]

    @app.post("/crawler/tasks")
    def crawler_create_task(request: TaskCreate, user: dict[str, Any] = Depends(require_manager("analysis"))) -> dict[str, Any]:
        payload = request.model_copy(update={"owner_id": user["id"], "dataset_id": request.dataset_id})
        if payload.dataset_id:
            dataset = content.get_dataset(payload.dataset_id)
            if not dataset or (user.get("role") != "admin" and dataset["owner_id"] != user["id"]):
                raise HTTPException(status_code=404, detail="dataset not found")
            if payload.total_items <= 0:
                payload = payload.model_copy(update={"total_items": max(1, int(dataset["rows_count"]))})
        try:
            task = analysis.create_task(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return task.model_dump(mode="json")

    @app.get("/crawler/tasks/{task_id}")
    def crawler_get_task(task_id: str, user: dict[str, Any] = Depends(require_section("analysis"))) -> dict[str, Any]:
        task = analysis.list_tasks()
        match = next((t for t in task if t.id == task_id), None)
        if not match or not task_visible(user, match):
            raise HTTPException(status_code=404, detail="task not found")
        detail = analysis.get_task_detail(task_id)
        if not detail:
            raise HTTPException(status_code=404, detail="task not found")
        return detail

    @app.post("/crawler/tasks/{task_id}/action")
    def crawler_task_action(task_id: str, request: TaskActionRequest, user: dict[str, Any] = Depends(require_manager("analysis"))) -> dict[str, Any]:
        match = next((t for t in analysis.list_tasks() if t.id == task_id), None)
        if not match or not task_visible(user, match):
            raise HTTPException(status_code=404, detail="task not found")
        try:
            task = analysis.act(task_id, request.action)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="task not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return task.model_dump(mode="json")

    @app.delete("/crawler/tasks/{task_id}")
    def crawler_delete_task(task_id: str, user: dict[str, Any] = Depends(require_manager("analysis"))) -> dict[str, Any]:
        match = next((t for t in analysis.list_tasks() if t.id == task_id), None)
        if not match or not task_visible(user, match):
            raise HTTPException(status_code=404, detail="task not found")
        if not analysis.delete_task(task_id):
            raise HTTPException(status_code=404, detail="task not found")
        return {"deleted": True}

    # ---------- analyst workspace: datasets ----------

    @app.get("/analysis/datasets")
    def list_datasets(user: dict[str, Any] = Depends(require_section("analysis"))) -> list[dict[str, Any]]:
        owner = None if user.get("role") == "admin" else user["id"]
        return content.list_datasets(owner_id=owner)

    @app.post("/analysis/datasets")
    def create_dataset(request: DatasetCreate, user: dict[str, Any] = Depends(require_manager("analysis"))) -> dict[str, Any]:
        return _content_call(
            lambda: content.create_dataset(
                user["id"],
                request.name,
                request.kind,
                content=request.content,
                rows=request.rows,
                source_url=request.source_url,
            )
        )

    @app.delete("/analysis/datasets/{dataset_id}")
    def delete_dataset(dataset_id: str, user: dict[str, Any] = Depends(require_manager("analysis"))) -> dict[str, Any]:
        owner = None if user.get("role") == "admin" else user["id"]
        if not content.delete_dataset(dataset_id, owner_id=owner):
            raise HTTPException(status_code=404, detail="dataset not found")
        return {"deleted": True}

    # ---------- plans (for sale) ----------

    @app.get("/plans")
    def list_plans(user: dict[str, Any] = Depends(require_section("plans"))) -> list[dict[str, Any]]:
        if user.get("role") == "admin":
            return content.list_plans()
        return content.list_plans(owner_id=user["id"], include_unpublished=user.get("role") == "analyst")

    @app.post("/plans")
    def create_plan(request: PlanCreate, user: dict[str, Any] = Depends(require_manager("plans"))) -> dict[str, Any]:
        return _content_call(lambda: content.create_plan(user["id"], request.model_dump()))

    @app.patch("/plans/{plan_id}")
    def update_plan(plan_id: str, request: PlanUpdate, user: dict[str, Any] = Depends(require_manager("plans"))) -> dict[str, Any]:
        owner = None if user.get("role") == "admin" else user["id"]
        plan = _content_call(lambda: content.update_plan(plan_id, request.model_dump(exclude_unset=True), owner_id=owner))
        if not plan:
            raise HTTPException(status_code=404, detail="plan not found")
        return plan

    @app.delete("/plans/{plan_id}")
    def delete_plan(plan_id: str, user: dict[str, Any] = Depends(require_manager("plans"))) -> dict[str, Any]:
        owner = None if user.get("role") == "admin" else user["id"]
        if not content.delete_plan(plan_id, owner_id=owner):
            raise HTTPException(status_code=404, detail="plan not found")
        return {"deleted": True}

    # ---------- in-app feed + blog authoring ----------

    @app.get("/content/posts")
    def list_posts(user: dict[str, Any] = Depends(require_section("feed"))) -> list[dict[str, Any]]:
        posts = content.list_posts()
        if user.get("role") != "admin":
            posts = [p for p in posts if p["kind"] == "tweet" or p["owner_id"] == user["id"]]
        owners = {u["id"]: u for u in auth_service.list_users()}
        for post in posts:
            author = owners.get(post["owner_id"])
            post["author_name"] = (author or {}).get("name") or (author or {}).get("email") or "تحلیلگر"
            post["author_role"] = (author or {}).get("role", "analyst")
        return posts

    @app.post("/content/posts")
    def create_post(request: PostCreate, user: dict[str, Any] = Depends(require_manager("feed"))) -> dict[str, Any]:
        return _content_call(lambda: content.create_post(user["id"], request.model_dump()))

    @app.patch("/content/posts/{post_id}")
    def update_post(post_id: str, request: PostUpdate, user: dict[str, Any] = Depends(require_manager("feed"))) -> dict[str, Any]:
        owner = None if user.get("role") == "admin" else user["id"]
        post = _content_call(lambda: content.update_post(post_id, request.model_dump(exclude_unset=True), owner_id=owner))
        if not post:
            raise HTTPException(status_code=404, detail="post not found")
        return post

    @app.delete("/content/posts/{post_id}")
    def delete_post(post_id: str, user: dict[str, Any] = Depends(require_manager("feed"))) -> dict[str, Any]:
        owner = None if user.get("role") == "admin" else user["id"]
        if not content.delete_post(post_id, owner_id=owner):
            raise HTTPException(status_code=404, detail="post not found")
        return {"deleted": True}

    @app.get("/content/blog")
    def public_blog_posts() -> list[dict[str, Any]]:
        return content.list_posts(kind="blog", published_only=True)

    @app.get("/content/blog/{slug}")
    def public_blog_post(slug: str) -> dict[str, Any]:
        post = content.get_post_by_slug(slug)
        if not post or not post["published"]:
            raise HTTPException(status_code=404, detail="post not found")
        return post

    # ---------- analysis sources ----------

    @app.get("/sources")
    def list_sources(user: dict[str, Any] = Depends(require_section("sources"))) -> list[dict[str, Any]]:
        sources = content.list_sources()
        owners = {u["id"]: u for u in auth_service.list_users()}
        for source in sources:
            author = owners.get(source["owner_id"])
            source["author_name"] = (author or {}).get("name") or (author or {}).get("email") or "تحلیلگر"
        return sources

    @app.post("/sources")
    def create_source(request: SourceCreate, user: dict[str, Any] = Depends(require_manager("sources"))) -> dict[str, Any]:
        return _content_call(lambda: content.create_source(user["id"], request.model_dump()))

    @app.delete("/sources/{source_id}")
    def delete_source(source_id: str, user: dict[str, Any] = Depends(require_manager("sources"))) -> dict[str, Any]:
        owner = None if user.get("role") == "admin" else user["id"]
        if not content.delete_source(source_id, owner_id=owner):
            raise HTTPException(status_code=404, detail="source not found")
        return {"deleted": True}

    # ---------- admin: users + access control ----------

    @app.get("/admin/users")
    def admin_users(user: dict[str, Any] = Depends(require_section("admin"))) -> list[dict[str, Any]]:
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="فقط ادمین")
        return auth_service.list_users()

    @app.patch("/admin/users/{user_id}/role")
    def admin_set_role(user_id: int, request: RoleUpdate, user: dict[str, Any] = Depends(require_section("admin"))) -> dict[str, Any]:
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="فقط ادمین")
        try:
            updated = auth_service.set_user_role(user_id, request.role)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        log.append("user_role_updated", {"user_id": user_id, "role": request.role, "by": user.get("id")})
        return updated

    @app.get("/admin/permissions")
    def admin_permissions(user: dict[str, Any] = Depends(require_section("admin"))) -> dict[str, Any]:
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="فقط ادمین")
        return auth_service.permission_matrix()

    @app.put("/admin/permissions/{role}")
    def admin_set_permissions(role: str, request: PermissionsUpdate, user: dict[str, Any] = Depends(require_section("admin"))) -> dict[str, Any]:
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="فقط ادمین")
        try:
            matrix = auth_service.set_role_permissions(role, request.sections)
        except AuthError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
        log.append("role_permissions_updated", {"role": role, "sections": request.sections, "by": user.get("id")})
        return matrix

    @app.on_event("shutdown")
    def shutdown_workers() -> None:
        crawler.stop_all()
        analysis.shutdown()

    return app


app = create_app()
