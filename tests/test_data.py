from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.data.adapters.crypto import CryptoAdapter, parse_binance_klines, synthetic_candles
from app.data.adapters.extraction import ExtractionApiAdapter
from app.data.adapters.iran import (
    coin_bubble_pct,
    coin_intrinsic,
    gold_gram_18k_intrinsic,
    tether_premium_pct,
)
from app.data.adapters.macro import parse_cot_csv, parse_edgar_companyfacts, parse_fred_observations
from app.data.dq import check_candles
from app.data.schemas import Candle
from app.data.store import AnalyticsStore


def test_candle_rejects_non_positive_price():
    with pytest.raises(ValueError):
        Candle(symbol="BTCUSDT", ts=datetime.now(timezone.utc), open=0, high=1, low=1, close=1)


def test_synthetic_candles_deterministic_and_valid():
    a = synthetic_candles("BTCUSDT", limit=30, seed=7)
    b = synthetic_candles("BTCUSDT", limit=30, seed=7)
    assert len(a) == 30
    assert [c.close for c in a] == [c.close for c in b]
    report = check_candles(a)
    assert report.total == 30
    assert report.error_count == 0


def test_parse_binance_klines():
    rows = [[1700000000000, "100", "110", "90", "105", "12.5"]]
    candles = parse_binance_klines("BTCUSDT", "1h", rows)
    assert candles[0].symbol == "BTCUSDT"
    assert candles[0].close == 105.0
    assert candles[0].source == "binance"


def test_crypto_adapter_uses_client():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["symbol"] == "BTCUSDT"
        return httpx.Response(200, json=[[1700000000000, "1", "2", "0.5", "1.5", "10"]])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = CryptoAdapter(client=client)
    candles = adapter.fetch_candles("btcusdt", "1h", limit=1)
    assert candles[0].symbol == "BTCUSDT"
    assert candles[0].high == 2.0


def test_dq_detects_gap_outlier_and_bad_ohlc():
    t0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
    candles = [
        Candle(symbol="X", ts=t0, open=100, high=105, low=95, close=100, timeframe="1d"),
        Candle(
            symbol="X",
            ts=t0 + timedelta(days=5),
            open=100,
            high=90,
            low=95,
            close=300,
            timeframe="1d",
        ),
    ]
    report = check_candles(candles)
    codes = {i.code for i in report.issues}
    assert "gap" in codes
    assert "high_lt_low" in codes
    assert "outlier_return" in codes
    assert report.error_count >= 1


def test_store_roundtrip_and_raw_snapshot(tmp_path):
    store = AnalyticsStore(tmp_path)
    candles = synthetic_candles("BTCUSDT", limit=5, seed=1)
    assert store.upsert_candles(candles) == 5
    loaded = store.read_candles("BTCUSDT", "1d", limit=10)
    assert len(loaded) == 5
    assert loaded[0].ts == candles[0].ts
    assert loaded[-1].close == candles[-1].close
    assert store.list_assets()[0]["symbol"] == "BTCUSDT"
    path, digest = store.write_raw_snapshot("binance", "BTCUSDT_1d", {"ok": True})
    assert path.exists() and len(digest) == 64
    assert "ok" in path.read_text(encoding="utf-8")


def test_iran_formulas():
    ounce, usd = 2000.0, 100000.0
    gram = gold_gram_18k_intrinsic(ounce, usd)
    assert gram == pytest.approx((2000 / 31.1035) * 100000 * 0.75, rel=1e-6)
    intrinsic = coin_intrinsic(ounce, usd)
    assert intrinsic > 0
    assert coin_bubble_pct(intrinsic * 1.1, ounce, usd) == pytest.approx(10.0, abs=1e-6)
    assert tether_premium_pct(102000, 100000) == pytest.approx(2.0)


def test_macro_parsers():
    fred = parse_fred_observations(
        {"observations": [{"date": "2026-01-01", "value": "1.5"}, {"date": "2026-02-01", "value": "."}]}
    )
    assert fred == [{"date": "2026-01-01", "value": 1.5}]
    cot = parse_cot_csv("Market_and_Exchange_Names,Open_Interest\nGOLD,123\n")
    assert cot[0]["Open_Interest"] == "123"
    facts = parse_edgar_companyfacts(
        {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [{"end": "2025-12-31", "val": 10, "form": "10-K", "filed": "2026-02-01"}]}}}}}
    )
    assert facts[0]["val"] == 10


def test_extraction_adapter_retries_and_snapshots():
    calls = {"n": 0}
    snapshots: list[tuple] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(500, json={"error": "boom"})
        assert request.headers["Authorization"] == "Bearer secret"
        return httpx.Response(200, json={"items": [{"text": "BTC buy"}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = ExtractionApiAdapter(
        "https://extract.local",
        api_key="secret",
        client=client,
        on_snapshot=lambda platform, target, body: snapshots.append((platform, target, body)),
    )
    items = adapter.extract("telegram", "@channel")
    assert items[0]["text"] == "BTC buy"
    assert "snapshot_hash" in items[0]
    assert calls["n"] == 2
    assert snapshots[0][0] == "telegram"
