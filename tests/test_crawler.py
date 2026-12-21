from __future__ import annotations

import threading
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.main import create_app
from app.core.config import Settings
from app.core.log import ImmutableLog
from app.crawler.analysis import AnalysisTaskManager
from app.crawler.client import HttpCrawlerClient, SimulatedCrawlerClient
from app.crawler.schemas import (
    CrawlerMode,
    GroupCategory,
    GroupCreate,
    GroupUpdate,
    PegCreate,
    PegUpdate,
    TaskCreate,
)
from app.crawler.service import CrawlerOfflineError, CrawlerService
from app.crawler.store import CrawlerStore
from app.data.store import AnalyticsStore


def make_service(tmp_path: Path, client=None) -> CrawlerService:
    settings = Settings(data_dir=tmp_path / "data", crawler_simulate=True)
    settings.ensure_dirs()
    store = AnalyticsStore(settings.data_dir)
    log = ImmutableLog(settings.data_dir / "immutable_log.sqlite")
    crawler_store = CrawlerStore(settings.data_dir / "crawler.sqlite")
    return CrawlerService(crawler_store, store, log, client or SimulatedCrawlerClient(stream_interval=0.01), settings, seed=True)


def test_group_and_peg_models_and_crud(tmp_path):
    service = make_service(tmp_path)
    groups = service.list_groups()
    assert len(groups) == 5
    assert any(g.mode == "active" and g.category == "price" for g in groups)
    pegs = service.list_pegs("market-prices")
    assert {p.id for p in pegs} == {"BTCUSDT", "XAUUSD", "IR_COIN"}
    assert all(p.effective_mode == "active" for p in pegs)

    created = service.create_group(GroupCreate(id="custom-feed", name="Custom Feed", category=GroupCategory.other, mode=CrawlerMode.passive))
    assert created.id == "custom-feed" and created.mode == "passive"
    with pytest.raises(ValueError):
        service.create_group(GroupCreate(id="custom-feed", name="Duplicate"))
    peg = service.create_peg(PegCreate(group_id="custom-feed", name="Main Feed", kind="page", target="https://example.test"))
    assert peg.id == "custom-feed-main-feed" and peg.effective_mode == "passive"
    updated = service.update_peg(peg.id, PegUpdate(mode=CrawlerMode.active))
    assert updated.effective_mode == "active"
    group = service.update_group("custom-feed", GroupUpdate(enabled=False))
    assert group.enabled is False
    assert service.delete_peg(peg.id) is True
    deleted, count = service.delete_group("custom-feed")
    assert deleted is True and count == 0


def test_passive_sync_and_webhook_delivery(tmp_path):
    service = make_service(tmp_path)
    result = service.sync_peg("telegram-channels")
    assert result["received"] > 0 and result["stored"] == result["received"]
    before = service.get_peg("telegram-channels").record_count
    delivery = service.ingest(
        "social-x",
        "x-posts",
        [{"ts": "2026-12-21T00:00:00Z", "text": "رشد بازار", "author": "u1"}],
        cursor="c-1",
    )
    assert delivery.stored == 1 and delivery.mode == "passive"
    assert delivery.snapshot_hash
    records = service.store.list_records(peg_id="x-posts", limit=10)
    assert records[0]["payload"]["text"] == "رشد بازار"
    assert service.get_peg("telegram-channels").record_count == before
    with pytest.raises(ValueError):
        service.sync_peg("BTCUSDT")
    with pytest.raises(ValueError):
        service.ingest("social-x", "BTCUSDT", [{"x": 1}])
    raw_dir = tmp_path / "data" / "raw" / "crawler"
    assert raw_dir.exists() and any(raw_dir.iterdir())
    assert service.log.verify()


def test_active_stream_ingests_ticks_and_stops(tmp_path):
    service = make_service(tmp_path)
    started = service.start_stream("BTCUSDT")
    assert started["streaming"] is True
    with pytest.raises(ValueError):
        service.start_stream("telegram-channels")
    deadline = 2.0
    ticks = []
    for _ in range(100):
        ticks = service.latest_ticks("BTCUSDT", limit=5)
        if len(ticks) >= 2:
            break
        import time

        time.sleep(0.03)
    assert len(ticks) >= 2
    assert "price" in ticks[0]["payload"] and "ts" in ticks[0]["payload"]
    stopped = service.stop_stream("BTCUSDT")
    assert stopped["streaming"] is False
    assert "BTCUSDT" not in service.status().active_streams


def test_offline_client_errors(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", crawler_simulate=False)
    settings.ensure_dirs()
    store = AnalyticsStore(settings.data_dir)
    log = ImmutableLog(settings.data_dir / "immutable_log.sqlite")
    crawler_store = CrawlerStore(settings.data_dir / "crawler.sqlite")
    service = CrawlerService(crawler_store, store, log, None, settings, seed=True)
    assert service.status().mode == "offline"
    with pytest.raises(CrawlerOfflineError):
        service.sync_peg("telegram-channels")
    with pytest.raises(CrawlerOfflineError):
        service.start_stream("BTCUSDT")


def test_http_crawler_client_contract():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/groups/g1/pegs/p1/deliveries":
            assert request.url.params["limit"] == "50"
            return httpx.Response(200, json={"records": [{"ts": "2026-01-01T00:00:00Z", "price": 10}], "next_cursor": "n1", "has_more": False})
        if request.url.path == "/stream":
            return httpx.Response(200, content='data: {"price": 1}\n\ndata: {"price": 2}\n', headers={"content-type": "text/event-stream"})
        return httpx.Response(404)

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = HttpCrawlerClient("https://crawler.test", "key", client=http_client)
    assert client.health() is True
    pulled = client.pull("g1", "p1", None, 50)
    assert pulled["records"][0]["price"] == 10 and pulled["next_cursor"] == "n1"
    stop = threading.Event()
    items = []
    for item in client.stream("g1", "p1", stop):
        items.append(item)
    assert [i["price"] for i in items] == [1, 2]


def test_analysis_task_lifecycle_and_progress(tmp_path):
    settings = Settings(data_dir=tmp_path / "data")
    settings.ensure_dirs()
    store = CrawlerStore(tmp_path / "data" / "crawler.sqlite")
    log = ImmutableLog(tmp_path / "data" / "log.sqlite")
    manager = AnalysisTaskManager(store, log, auto_start=False, seed_demo=True)
    example = manager.list_tasks()[0]
    assert example.status == "queued" and example.total_items == 100_000_000

    task = manager.create_task(
        TaskCreate(name="تحلیل احساس", kind="sentiment", group_id=None, total_items=100_000_000, unit="متن")
    )
    assert task.status == "queued" and task.id.startswith("task-")
    with pytest.raises(ValueError):
        manager.act(task.id, "pause")
    running = manager.act(task.id, "start")
    assert running.status == "running" and running.started_at is not None
    assert manager.tick() >= 1
    progress = manager.get_task_detail(task.id)
    assert progress["processed_items"] > 0 and progress["events"]
    paused = manager.act(task.id, "pause")
    assert paused.status == "paused"
    assert manager.tick() == 0
    manager.act(task.id, "resume")
    for _ in range(30):
        manager.tick()
        detail = manager.get_task_detail(task.id)
        if detail["status"] == "completed":
            break
    assert detail["status"] == "completed" and detail["progress"] == 100.0
    assert detail["result"]["completed"] is True
    with pytest.raises(ValueError):
        manager.act(task.id, "cancel")

    other = manager.create_task(TaskCreate(name="other", kind="aggregation", total_items=10))
    manager.act(other.id, "start")
    cancelled = manager.act(other.id, "cancel")
    assert cancelled.status == "cancelled"
    retried = manager.act(other.id, "retry")
    assert retried.status == "running" and retried.processed_items == 0
    assert manager.delete_task(other.id) is True
    with pytest.raises(ValueError):
        manager.create_task(TaskCreate(name="bad", group_id="missing", total_items=1))


def test_crawler_api_end_to_end(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", api_token="secret-token", crawler_simulate=True, analysis_in_api=False)
    app = create_app(settings, start_workers=False)
    app.state.crawler.client = SimulatedCrawlerClient(stream_interval=0.01)
    client = TestClient(app)
    assert client.get("/crawler/status").status_code == 401
    headers = {"Authorization": "Bearer secret-token"}

    status = client.get("/crawler/status", headers=headers).json()
    assert status["mode"] == "simulated" and status["groups"] == 5
    assert client.get("/crawler/groups", headers=headers).json()[0]["id"]
    pegs = client.get("/crawler/pegs", headers=headers).json()
    assert any(p["effective_mode"] == "active" for p in pegs)

    synced = client.post("/crawler/pegs/telegram-channels/sync", headers=headers)
    assert synced.status_code == 200 and synced.json()["stored"] > 0
    assert client.post("/crawler/pegs/BTCUSDT/sync", headers=headers).status_code == 400
    delivery = client.post(
        "/crawler/deliveries",
        json={"group_id": "sentiment-comments", "peg_id": "instagram-comments", "records": [{"ts": "2026-12-21T00:00:00Z", "text": "صعود"}]},
        headers=headers,
    )
    assert delivery.status_code == 200 and delivery.json()["stored"] == 1
    assert client.post("/crawler/deliveries", json={"group_id": "missing", "peg_id": "x", "records": []}, headers=headers).status_code == 400

    started = client.post("/crawler/pegs/BTCUSDT/stream/start", headers=headers)
    assert started.status_code == 200
    ticks = client.get("/crawler/pegs/BTCUSDT/ticks", headers=headers).json()
    assert isinstance(ticks, list)
    assert client.post("/crawler/pegs/BTCUSDT/stream/stop", headers=headers).status_code == 200
    assert client.post("/crawler/pegs/missing/stream/stop", headers=headers).status_code == 404

    tasks = client.get("/crawler/tasks", headers=headers).json()
    assert len(tasks) == 1 and tasks[0]["status"] == "queued"
    created = client.post(
        "/crawler/tasks",
        json={"name": "تحلیل احساس روی ۱۰۰ میلیون کامنت", "kind": "sentiment", "group_id": "sentiment-comments", "total_items": 100_000_000, "unit": "متن کامنت"},
        headers=headers,
    )
    assert created.status_code == 200
    task_id = created.json()["id"]
    assert client.post(f"/crawler/tasks/{task_id}/action", json={"action": "start"}, headers=headers).json()["status"] == "running"
    app.state.analysis.tick()
    detail = client.get(f"/crawler/tasks/{task_id}", headers=headers).json()
    assert detail["progress"] > 0 and detail["events"]
    assert client.post(f"/crawler/tasks/{task_id}/action", json={"action": "pause"}, headers=headers).json()["status"] == "paused"
    assert client.post(f"/crawler/tasks/{task_id}/action", json={"action": "resume"}, headers=headers).json()["status"] == "running"
    assert client.post(f"/crawler/tasks/{task_id}/action", json={"action": "cancel"}, headers=headers).json()["status"] == "cancelled"
    assert client.post(f"/crawler/tasks/{task_id}/action", json={"action": "retry"}, headers=headers).json()["status"] == "running"
    assert client.delete(f"/crawler/tasks/{task_id}", headers=headers).json()["deleted"] is True
    assert client.get("/log/verify", headers=headers).json()["valid"] is True
    app.state.crawler.stop_all()
