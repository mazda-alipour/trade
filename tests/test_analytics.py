from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.agents.critic import Critic
from app.agents.orchestrator import Orchestrator
from app.agents.specialists import SentimentAgent, TechnicalAgent
from app.analytics.backtest import momentum_signal, run_backtest, sma_cross_signal
from app.analytics.indicators import atr, ema, max_drawdown, rsi, sma
from app.analytics.regime import classify_regimes
from app.analytics.validation import (
    TrialRegistry,
    combinatorial_purged_splits,
    deflated_sharpe_ratio,
    pbo_cscv,
    purged_kfold_splits,
    walk_forward_splits,
)
from app.data.adapters.crypto import synthetic_candles


def test_sma_rsi_atr_and_drawdown():
    values = [float(i) for i in range(1, 21)]
    assert sma(values, 5)[-1] == pytest.approx(18.0)
    assert ema(values, 5)[-1] is not None
    candles = synthetic_candles("BTCUSDT", limit=60, seed=3)
    r = rsi([c.close for c in candles], 14)
    assert r[-1] is not None and 0 <= r[-1] <= 100
    a = atr(candles, 14)
    assert a[-1] is not None and a[-1] > 0
    assert max_drawdown([100, 120, 90, 130]) == pytest.approx(-0.25)


def test_backtest_realistic_costs_and_signal():
    candles = synthetic_candles("BTCUSDT", limit=120, seed=5)
    result = run_backtest(candles, sma_cross_signal(5, 20), fee_bps=10, slippage_bps=5)
    assert result["trades_count"] >= 1
    assert result["fees_paid"] > 0
    assert result["final_equity"] > 0
    assert len(result["equity_curve"]) == len(candles)
    assert -1 < result["max_drawdown"] <= 0
    mom = run_backtest(candles, momentum_signal(10))
    assert mom["bars"] == 120
    with pytest.raises(ValueError):
        run_backtest(candles[:1], sma_cross_signal())


def test_walk_forward_purged_and_cpcv_splits():
    wf = walk_forward_splits(100, 40, 10)
    assert wf and len(wf[0][0]) == 40 and len(wf[0][1]) == 10
    assert wf[0][1][0] == 40
    folds = purged_kfold_splits(50, 5, purge=2)
    assert len(folds) == 5
    for train, test in folds:
        assert not set(train) & set(test)
        assert all(abs(i - test[0]) > 2 and abs(i - test[-1]) > 2 for i in train)
    cpcv = combinatorial_purged_splits(60, 6, 2, purge=1)
    assert len(cpcv) == 15
    with pytest.raises(ValueError):
        purged_kfold_splits(3, 5)


def test_dsr_pbo_and_trial_registry(tmp_path):
    good = [0.01, 0.012, -0.004, 0.009, 0.011, -0.002, 0.008, 0.01] * 10
    dsr = deflated_sharpe_ratio(good, trials=1)
    assert 0.5 < dsr <= 1.0
    noisy = deflated_sharpe_ratio(good, trials=500, trial_sr_std=0.05)
    assert noisy < dsr
    assert deflated_sharpe_ratio([0.0, 0.0, 0.0]) == 0.0
    matrix = []
    for i in range(64):
        row = [0.01 if j == (i % 3) else -0.001 for j in range(6)]
        matrix.append(row)
    pbo = pbo_cscv(matrix, n_splits=8)
    assert 0.0 <= pbo <= 1.0
    for i in range(10):
        matrix[i] = [0.02 if j == 0 else -0.01 for j in range(6)]
    pbo2 = pbo_cscv(matrix, n_splits=8)
    assert 0.0 <= pbo2 <= 1.0
    registry = TrialRegistry(tmp_path / "trials.jsonl")
    registry.record("t1", 0.5, {"fast": 10})
    registry.record("t2", -0.1)
    assert registry.count() == 2
    assert registry.entries()[0]["trial_id"] == "t1"


def test_regime_labels():
    candles = synthetic_candles("BTCUSDT", limit=120, seed=9)
    labels = classify_regimes(candles, window=20)
    assert len(labels) == 120
    assert labels[0] == "unknown"
    assert set(labels[20:]) <= {"trend_up", "trend_down", "range", "high_vol"}


def test_agents_critic_and_orchestrator():
    candles = synthetic_candles("BTCUSDT", limit=120, seed=5)
    view = TechnicalAgent().analyze(candles)
    assert view.action in {"buy", "sell", "hold"}
    assert view.evidence and view.invalidation != "n/a"
    short = TechnicalAgent().analyze(candles[:10])
    assert short.action == "hold"
    sentiment = SentimentAgent().analyze(["خرید BTC صعود قوی", "buy buy rally"])
    assert sentiment.action == "buy"
    assert SentimentAgent().analyze([]).confidence <= 0.2
    verdict = Critic().review([view])
    assert verdict.approved
    card = Orchestrator().run("BTCUSDT", "crypto", "1d", candles)
    assert card.invalidation
    assert card.confidence > 0
    assert card.agent_versions["technical"] == "1.0"
    assert any(e.kind == "indicator" for e in card.evidence)
    assert card.id.startswith("sig-")
