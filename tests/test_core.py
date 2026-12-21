from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.claims.anti_gaming import (
    aggregate_flags,
    detect_copycats,
    detect_deleted_or_edited,
    detect_pump_pattern,
    detect_vagueness,
)
from app.claims.resolver import resolve_claim
from app.claims.scoring import (
    brier_score,
    calibration_buckets,
    elo_update,
    score_claims,
    wilson_lower_bound,
)
from app.claims.store import ClaimStore
from app.core.config import Settings
from app.core.log import ImmutableLog
from app.data.adapters.crypto import synthetic_candles
from app.data.schemas import Claim
from app.data.store import AnalyticsStore
from app.execution.paper import PaperBroker
from app.llm.gateway import ManualProvider, build_provider
from app.risk.engine import RiskEngine, RiskState


def make_claim(cid: str, analyst: str = "a1", direction: str = "up", status: str = "resolved", outcome: float | None = 0.05, conf: float | None = 0.7) -> Claim:
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return Claim(
        id=cid,
        analyst_id=analyst,
        source_platform="telegram",
        published_at=now,
        asset="BTCUSDT",
        direction=direction,
        horizon_end=now + timedelta(days=7),
        invalidation=40000.0,
        stated_confidence=conf,
        status=status,
        outcome=outcome,
    )


def test_immutable_log_hash_chain_and_tamper(tmp_path):
    log = ImmutableLog(tmp_path / "log.sqlite")
    log.append("a", {"x": 1})
    log.append("b", {"y": 2})
    assert len(log.entries()) == 2
    assert log.verify()
    entries = log.entries()
    assert entries[1]["prev_hash"] == entries[0]["hash"]
    import sqlite3

    with sqlite3.connect(tmp_path / "log.sqlite") as con:
        con.execute("UPDATE log SET payload = '{\"x\": 999}' WHERE seq = 1")
    assert not log.verify()


def test_claim_scoring_brier_calibration_elo():
    assert brier_score([1.0, 0.0], [1, 0]) == 0.0
    buckets = calibration_buckets([0.1, 0.9, 0.85], [0, 1, 1], bins=5)
    assert any(b["count"] == 2 for b in buckets)
    assert elo_update(1500, 1500, 1) > 1500
    assert elo_update(1500, 1500, 0) < 1500
    claims = [make_claim("c1"), make_claim("c2", outcome=-0.02), make_claim("c3", direction="down", outcome=-0.03)]
    scores = score_claims(claims)
    assert len(scores) == 1
    s = scores[0]
    assert s.resolved == 3
    assert s.hit_rate == pytest.approx(2 / 3)
    assert s.brier is not None and 0 <= s.brier <= 1
    assert 0 < wilson_lower_bound(8, 10) < 0.8
    assert wilson_lower_bound(0, 0) == 0.0
    assert score_claims([make_claim("p1", status="pending", outcome=None)])[0].resolved == 0


def test_anti_gaming_detectors():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    c1 = make_claim("c1").model_copy(update={"ambiguity_score": 0.8, "horizon_end": None, "invalidation": None})
    flags = detect_vagueness(c1)
    assert {f.code for f in flags} == {"vagueness", "no_horizon", "no_invalidation"}
    a = make_claim("a").model_copy(update={"analyst_id": "a1", "published_at": now})
    b = make_claim("b").model_copy(update={"analyst_id": "a2", "published_at": now + timedelta(minutes=20)})
    assert detect_copycats([a, b])[0].code == "possible_copy"
    edited = a.model_copy(update={"raw_text": "changed"})
    assert detect_deleted_or_edited(a, edited)[0].severity == "error"
    pump = detect_pump_pattern(a, recent_price_change_pct=35)
    assert pump[0].code == "pump_timing"
    assert aggregate_flags(flags)["count"] == 3


def test_resolver_marks_direction():
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    claim = make_claim("r1", status="pending", outcome=None).model_copy(
        update={"published_at": now, "horizon_end": now + timedelta(days=2), "invalidation": None}
    )
    candles = synthetic_candles("BTCUSDT", limit=5, start_price=100, drift=0.05, volatility=0.0, seed=1, end=now + timedelta(days=5))
    resolved = resolve_claim(claim, candles)
    assert resolved.status == "resolved"
    assert resolved.outcome is not None
    assert resolve_claim(resolved, candles) == resolved
    assert resolve_claim(claim, []) == claim


def test_claim_store_and_journal(tmp_path):
    store = ClaimStore(tmp_path / "claims.sqlite")
    claim = make_claim("x1")
    store.upsert(claim)
    assert store.get("x1").id == "x1"
    assert store.get("missing") is None
    claim2 = claim.model_copy(update={"status": "resolved", "outcome": 0.1})
    store.upsert(claim2)
    assert len(store.list_claims("a1")) == 1
    assert store.list_claims("other") == []
    assert store.add_journal("note") == 1
    assert store.list_journal()[0]["body"] == "note"


def test_risk_engine_limits_kill_switch(tmp_path):
    engine = RiskEngine(tmp_path / "risk.json")
    assert engine.state.max_monthly_loss_pct == 5.0
    assert engine.state.monthly_loss_limit == pytest.approx(500.0)
    ok, _ = engine.check_order(500, confidence=1.0)
    assert ok
    bad, reason = engine.check_order(5000, confidence=1.0)
    assert not bad and "cap" in reason
    engine.record_pnl(-500.0)
    assert engine.state.halted
    blocked, reason = engine.check_order(100, confidence=1.0)
    assert not blocked and "halted" in reason
    engine.reset_month()
    assert not engine.state.halted
    engine.trigger_kill_switch()
    assert engine.state.kill_switch and engine.state.halted
    engine.release_kill_switch()
    assert not engine.state.halted
    with pytest.raises(ValueError):
        engine.update_config(10000, 6)
    assert RiskEngine(tmp_path / "risk.json").state.allocated_capital == 10_000.0


def test_paper_broker_costs_risk_and_log(tmp_path):
    log = ImmutableLog(tmp_path / "log.sqlite")
    risk = RiskEngine(tmp_path / "risk.json", RiskState(allocated_capital=10_000.0))
    broker = PaperBroker(cash=10_000.0, risk=risk, log=log)
    rejected = broker.buy("BTCUSDT", 5000, 100, confidence=1.0)
    assert rejected["status"] == "rejected"
    fill = broker.buy("BTCUSDT", 500, 100, confidence=1.0)
    assert fill["status"] == "filled"
    assert broker.positions["BTCUSDT"].qty > 0
    sell = broker.sell("BTCUSDT", 110)
    assert sell["status"] == "filled" and sell["pnl"] > 0
    assert broker.positions == {}
    assert broker.equity({}) == broker.cash
    assert broker.sell("BTCUSDT", 110)["status"] == "rejected"
    risk.trigger_kill_switch()
    assert broker.buy("BTCUSDT", 100, 100)["status"] == "rejected"
    assert log.verify()


def test_llm_gateway_defaults_manual():
    provider = build_provider("manual")
    assert isinstance(provider, ManualProvider)
    with pytest.raises(RuntimeError):
        provider.complete("hi")
    api = build_provider("local", "http://localhost:8001/v1", "", "qwen")
    assert api.name == "local"


def test_api_end_to_end(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", api_token="secret-token")
    app = create_app(settings)
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["assets"] == 5
    assert client.get("/assets").status_code == 401
    headers = {"Authorization": "Bearer secret-token"}
    assets = client.get("/assets", headers=headers).json()
    assert any(a["symbol"] == "BTCUSDT" for a in assets)
    candles = client.get("/candles", params={"symbol": "BTCUSDT", "limit": 50}, headers=headers).json()
    assert len(candles) == 50
    signals = client.get("/signals", headers=headers).json()
    assert len(signals) >= 3
    assert all(s["invalidation"] and s["evidence"] for s in signals)
    bt = client.post("/backtests", json={"symbol": "BTCUSDT", "strategy": "sma_cross"}, headers=headers).json()
    assert bt["bars"] == 240 and "sharpe" in bt
    assert client.get("/dq/BTCUSDT", headers=headers).json()["error_count"] == 0
    claim = make_claim("api-c1")
    assert client.post("/claims", json={"claim": claim.model_dump(mode="json")}, headers=headers).status_code == 200
    assert len(client.get("/claims", headers=headers).json()) == 1
    analysts = client.get("/analysts", headers=headers).json()
    assert analysts[0]["analyst_id"] == "a1"
    assert client.get("/analysts/a1/profile", headers=headers).status_code == 200
    assert client.get("/analysts/none/profile", headers=headers).status_code == 404
    risk = client.post("/risk/config", json={"allocated_capital": 20000, "max_monthly_loss_pct": 5}, headers=headers).json()
    assert risk["monthly_loss_limit"] == 1000.0
    assert client.post("/risk/config", json={"allocated_capital": 20000, "max_monthly_loss_pct": 7}, headers=headers).status_code == 422
    assert client.post("/risk/kill-switch", headers=headers).json()["kill_switch"] is True
    state = client.get("/risk/state", headers=headers).json()
    assert state["halted"] if "halted" in state else state["kill_switch"]
    assert client.post("/risk/kill-switch/release", headers=headers).json()["kill_switch"] is False
    assert client.post("/journal", json={"body": "first note"}, headers=headers).json()["id"] == 1
    assert client.get("/journal", headers=headers).json()[0]["body"] == "first note"
    assert client.get("/log/verify", headers=headers).json()["valid"] is True
    assert client.get("/paper/positions", headers=headers).status_code == 200
