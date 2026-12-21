"""FastAPI app exposing data, signals, claims, analysts, backtests, risk and journal."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.agents.orchestrator import Orchestrator
from app.analytics.backtest import momentum_signal, run_backtest, sma_cross_signal
from app.claims.scoring import score_claims
from app.claims.store import ClaimStore
from app.core.config import Settings, get_settings
from app.core.log import ImmutableLog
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


def _require_token(settings: Settings, authorization: str | None) -> None:
    if settings.api_token and authorization != f"Bearer {settings.api_token}":
        raise HTTPException(status_code=401, detail="unauthorized")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.ensure_dirs()
    store = AnalyticsStore(settings.data_dir)
    claims = ClaimStore(settings.data_dir / "claims.sqlite")
    log = ImmutableLog(settings.data_dir / "immutable_log.sqlite")
    risk = RiskEngine(settings.data_dir / "risk_state.json")
    orchestrator = Orchestrator()
    app = FastAPI(title="TradeForce API", version="0.1.0")

    def auth(authorization: str | None = Header(default=None)) -> None:
        _require_token(settings, authorization)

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

    return app


app = create_app()
