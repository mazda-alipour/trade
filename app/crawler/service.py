"""Crawler gateway service: catalog, passive ingestion, active streams and status."""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.core.config import Settings
from app.core.log import ImmutableLog
from app.crawler.client import CrawlerClient
from app.crawler.schemas import (
    CrawlerMode,
    CrawlerStatus,
    DataGroup,
    DataPeg,
    DeliveryResult,
    GroupCategory,
    GroupCreate,
    GroupUpdate,
    PegCreate,
    PegUpdate,
    new_id,
)
from app.crawler.store import CrawlerStore
from app.data.adapters.base import DataSourceError
from app.data.store import AnalyticsStore


class CrawlerOfflineError(RuntimeError):
    """Raised when no crawler client is configured or reachable."""


def _slug(value: str, fallback_prefix: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or new_id(fallback_prefix)


def _mode_value(value: Any) -> str:
    return value.value if isinstance(value, CrawlerMode) else str(value)


@dataclass
class _ActiveStream:
    peg_id: str
    group_id: str
    thread: threading.Thread
    stop_event: threading.Event


class CrawlerService:
    def __init__(
        self,
        store: CrawlerStore,
        analytics: AnalyticsStore,
        log: ImmutableLog,
        client: CrawlerClient | None,
        settings: Settings,
        seed: bool = True,
    ) -> None:
        self.store = store
        self.analytics = analytics
        self.log = log
        self.client = client
        self.settings = settings
        self._lock = threading.RLock()
        self._active: dict[str, _ActiveStream] = {}
        if seed:
            self.seed_defaults()

    def seed_defaults(self) -> None:
        if self.store.count_groups() > 0:
            return
        catalog: list[tuple[dict[str, Any], list[dict[str, Any]]]] = [
            (
                {
                    "id": "social-telegram",
                    "name": "شبکه اجتماعی تلگرام",
                    "description": "کانال‌ها و گروه‌های عمومی تلگرام",
                    "platform": "telegram",
                    "category": GroupCategory.social,
                    "mode": CrawlerMode.passive,
                    "target": "public_channels",
                },
                [
                    {"id": "telegram-channels", "name": "کانال‌ها", "kind": "channel", "target": "public_channels"},
                    {"id": "telegram-groups", "name": "گروه‌ها", "kind": "community", "target": "public_groups"},
                ],
            ),
            (
                {
                    "id": "social-x",
                    "name": "شبکه اجتماعی X",
                    "description": "پست‌ها و پاسخ‌های کاربران X",
                    "platform": "x",
                    "category": GroupCategory.social,
                    "mode": CrawlerMode.passive,
                    "target": "public_posts",
                },
                [
                    {"id": "x-posts", "name": "پست‌ها", "kind": "posts", "target": "public_posts"},
                    {"id": "x-replies", "name": "پاسخ‌ها", "kind": "replies", "target": "public_replies"},
                ],
            ),
            (
                {
                    "id": "analysts-telegram",
                    "name": "تحلیلگران تلگرام",
                    "description": "کانال‌های تحلیلگران بازار برای استخراج ادعا",
                    "platform": "telegram",
                    "category": GroupCategory.analyst,
                    "mode": CrawlerMode.passive,
                    "target": "analyst_channels",
                },
                [{"id": "telegram-analysts", "name": "تحلیلگران", "kind": "channel", "target": "analyst_channels"}],
            ),
            (
                {
                    "id": "sentiment-comments",
                    "name": "احساسات مردم (کامنت‌ها)",
                    "description": "کامنت‌ها و متن‌های شبکه‌های اجتماعی برای تحلیل احساس",
                    "platform": "multi",
                    "category": GroupCategory.sentiment,
                    "mode": CrawlerMode.passive,
                    "target": "comments",
                },
                [
                    {"id": "instagram-comments", "name": "کامنت‌های اینستاگرام", "kind": "comments", "target": "instagram"},
                    {"id": "x-comments", "name": "کامنت‌های X", "kind": "comments", "target": "x"},
                ],
            ),
            (
                {
                    "id": "market-prices",
                    "name": "قیمت لحظه‌ای بازار",
                    "description": "استریم قیمت لحظه‌ای برای کریپتو، طلا و ارز",
                    "platform": "market",
                    "category": GroupCategory.price,
                    "mode": CrawlerMode.active,
                    "target": "live_prices",
                },
                [
                    {"id": "BTCUSDT", "name": "BTC/USDT", "kind": "stream", "target": "BTCUSDT", "config": {"start_price": 61240.0}},
                    {"id": "XAUUSD", "name": "XAU/USD", "kind": "stream", "target": "XAUUSD", "config": {"start_price": 2482.0}},
                    {"id": "IR_COIN", "name": "سکه ایران", "kind": "stream", "target": "IR_COIN", "config": {"start_price": 742_000_000.0}},
                ],
            ),
        ]
        for group_spec, peg_specs in catalog:
            spec = dict(group_spec)
            group = DataGroup(**spec)
            self.store.upsert_group(group)
            for peg_spec in peg_specs:
                peg = DataPeg(
                    group_id=group.id,
                    name=peg_spec["name"],
                    kind=peg_spec.get("kind", "stream"),
                    mode=None,
                    effective_mode=group.mode,
                    target=peg_spec.get("target", ""),
                    config=peg_spec.get("config", {}),
                    id=peg_spec["id"],
                )
                self.store.upsert_peg(peg)
                if group.mode == CrawlerMode.passive and self.client is not None and getattr(self.client, "mode", "") == "simulated":
                    try:
                        batch = self.client.pull(group.id, peg.id, None, 2)
                        self.ingest(group.id, peg.id, batch.get("records", []), batch.get("next_cursor"), CrawlerMode.passive, source="seed")
                    except Exception:
                        continue
        self.log.append("crawler_catalog_seeded", {"groups": len(catalog)})

    def _decorate_group(self, group: DataGroup) -> DataGroup:
        return group.model_copy(
            update={
                "record_count": self.store.count_records(group_id=group.id),
                "mode": _mode_value(group.mode),
            }
        )

    def _decorate_peg(self, peg: DataPeg, group: DataGroup | None = None) -> DataPeg:
        group = group or self.store.get_group(peg.group_id)
        effective = peg.mode or (group.mode if group else CrawlerMode.passive)
        return peg.model_copy(
            update={
                "effective_mode": _mode_value(effective),
                "mode": _mode_value(peg.mode) if peg.mode is not None else None,
                "record_count": self.store.count_records(peg_id=peg.id),
            }
        )

    def list_groups(self) -> list[DataGroup]:
        return [self._decorate_group(g) for g in self.store.list_groups()]

    def get_group(self, group_id: str) -> DataGroup | None:
        group = self.store.get_group(group_id)
        return self._decorate_group(group) if group else None

    def create_group(self, payload: GroupCreate) -> DataGroup:
        group_id = payload.id or _slug(payload.name, "group")
        if self.store.get_group(group_id):
            raise ValueError(f"group id already exists: {group_id}")
        group = DataGroup(id=group_id, **payload.model_dump(exclude={"id"}, mode="json"))
        self.store.upsert_group(group)
        self.log.append("crawler_group_created", {"group_id": group_id, "mode": group.mode})
        return self._decorate_group(group)

    def update_group(self, group_id: str, payload: GroupUpdate) -> DataGroup:
        group = self.store.get_group(group_id)
        if not group:
            raise KeyError(group_id)
        changes = payload.model_dump(exclude_unset=True, mode="json")
        if "mode" in changes and changes["mode"] is not None:
            changes["mode"] = _mode_value(changes["mode"])
            for peg in self.store.list_pegs(group_id):
                if peg.mode is None and changes["mode"] != CrawlerMode.active.value:
                    self.stop_stream(peg.id)
        group = group.model_copy(update={**changes, "updated_at": datetime.now(timezone.utc)})
        self.store.upsert_group(group)
        self.log.append("crawler_group_updated", {"group_id": group_id, "fields": sorted(changes)})
        return self._decorate_group(group)

    def delete_group(self, group_id: str) -> tuple[bool, int]:
        for peg in self.store.list_pegs(group_id):
            self.stop_stream(peg.id)
        deleted, pegs = self.store.delete_group(group_id)
        if deleted:
            self.log.append("crawler_group_deleted", {"group_id": group_id, "pegs": pegs})
        return deleted, pegs

    def list_pegs(self, group_id: str | None = None) -> list[DataPeg]:
        groups = {g.id: g for g in self.store.list_groups()}
        return [self._decorate_peg(p, groups.get(p.group_id)) for p in self.store.list_pegs(group_id)]

    def get_peg(self, peg_id: str) -> DataPeg | None:
        peg = self.store.get_peg(peg_id)
        return self._decorate_peg(peg) if peg else None

    def create_peg(self, payload: PegCreate) -> DataPeg:
        group = self.store.get_group(payload.group_id)
        if not group:
            raise ValueError(f"group not found: {payload.group_id}")
        peg_id = payload.id or f"{group.id}-{_slug(payload.name, 'peg')}"
        if self.store.get_peg(peg_id):
            raise ValueError(f"peg id already exists: {peg_id}")
        mode = payload.mode
        peg = DataPeg(
            id=peg_id,
            group_id=group.id,
            name=payload.name,
            kind=payload.kind,
            mode=_mode_value(mode) if mode is not None else None,
            effective_mode=_mode_value(mode or group.mode),
            enabled=payload.enabled,
            target=payload.target,
            config=payload.config,
        )
        self.store.upsert_peg(peg)
        self.log.append("crawler_peg_created", {"group_id": group.id, "peg_id": peg_id, "mode": peg.effective_mode})
        return self._decorate_peg(peg, group)

    def update_peg(self, peg_id: str, payload: PegUpdate) -> DataPeg:
        peg = self.store.get_peg(peg_id)
        if not peg:
            raise KeyError(peg_id)
        group = self.store.get_group(peg.group_id)
        changes = payload.model_dump(exclude_unset=True, mode="json")
        if "mode" in payload.model_fields_set:
            changes["mode"] = _mode_value(payload.mode) if payload.mode is not None else None
        was_active = self._effective_mode(peg, group) == CrawlerMode.active.value
        updated = peg.model_copy(update={**changes, "updated_at": datetime.now(timezone.utc)})
        updated = self._decorate_peg(updated, group)
        now_active = self._effective_mode(updated, group) == CrawlerMode.active.value
        if (was_active and not now_active) or updated.enabled is False:
            self.stop_stream(peg_id)
        self.store.upsert_peg(updated)
        self.log.append("crawler_peg_updated", {"group_id": updated.group_id, "peg_id": peg_id, "fields": sorted(changes)})
        return self._decorate_peg(updated, group)

    def delete_peg(self, peg_id: str) -> bool:
        self.stop_stream(peg_id)
        deleted = self.store.delete_peg(peg_id)
        if deleted:
            self.log.append("crawler_peg_deleted", {"peg_id": peg_id})
        return deleted

    def _effective_mode(self, peg: DataPeg, group: DataGroup | None) -> str:
        explicit = peg.mode or (group.mode if group else CrawlerMode.passive)
        return _mode_value(explicit)

    def ingest(
        self,
        group_id: str,
        peg_id: str,
        records: list[dict[str, Any]],
        cursor: str | None = None,
        mode: CrawlerMode | str | None = None,
        source: str = "api",
    ) -> DeliveryResult:
        group = self.store.get_group(group_id)
        peg = self.store.get_peg(peg_id)
        if not group:
            raise ValueError(f"group not found: {group_id}")
        if not peg or peg.group_id != group_id:
            raise ValueError(f"peg not found in group {group_id}: {peg_id}")
        delivery_mode = _mode_value(mode) if mode is not None else self._effective_mode(peg, group)
        snapshot_hash = ""
        if records:
            _, snapshot_hash = self.analytics.write_raw_snapshot(
                "crawler",
                f"{group_id}_{peg_id}",
                {"group_id": group_id, "peg_id": peg_id, "mode": delivery_mode, "cursor": cursor, "records": records, "source": source},
            )
            stored = self.store.add_records(group_id, peg_id, delivery_mode, records, snapshot_hash)
        else:
            stored = 0
        now = datetime.now(timezone.utc)
        status = "streaming" if delivery_mode == CrawlerMode.active and self._is_streaming(peg_id) else "ok"
        updated_peg = peg.model_copy(
            update={
                "cursor": cursor or peg.cursor,
                "record_count": self.store.count_records(peg_id=peg_id),
                "last_delivery_at": now if records else peg.last_delivery_at,
                "status": status if records else peg.status,
                "updated_at": now,
            }
        )
        self.store.upsert_peg(updated_peg)
        updated_group = group.model_copy(update={"record_count": self.store.count_records(group_id=group_id), "last_delivery_at": now if records else group.last_delivery_at, "updated_at": now})
        self.store.upsert_group(updated_group)
        if records:
            self.log.append(
                "crawler_delivery",
                {
                    "group_id": group_id,
                    "peg_id": peg_id,
                    "mode": delivery_mode,
                    "records": stored,
                    "cursor": cursor,
                    "snapshot_hash": snapshot_hash,
                    "source": source,
                },
            )
        return DeliveryResult(
            group_id=group_id,
            peg_id=peg_id,
            mode=delivery_mode,
            received=len(records),
            stored=stored,
            cursor=cursor or peg.cursor,
            snapshot_hash=snapshot_hash,
        )

    def sync_peg(self, peg_id: str, max_pages: int = 3) -> dict[str, Any]:
        peg = self.store.get_peg(peg_id)
        if not peg:
            raise KeyError(peg_id)
        group = self.store.get_group(peg.group_id)
        if not group:
            raise KeyError(peg.group_id)
        if not peg.enabled:
            raise ValueError(f"peg is disabled: {peg_id}")
        mode = self._effective_mode(peg, group)
        if mode != CrawlerMode.passive.value:
            raise ValueError("active pegs receive data through the stream, not passive sync")
        if self.client is None:
            raise CrawlerOfflineError("crawler client is not configured and simulation is disabled")
        updated = peg.model_copy(update={"status": "syncing", "updated_at": datetime.now(timezone.utc)})
        self.store.upsert_peg(updated)
        total_received = 0
        total_stored = 0
        cursor = peg.cursor
        pages = 0
        has_more = False
        try:
            for _ in range(max(1, max_pages)):
                batch = self.client.pull(group.id, peg_id, cursor, self.settings.crawler_batch_size)
                records = batch.get("records") or []
                next_cursor = batch.get("next_cursor")
                if records:
                    result = self.ingest(group.id, peg_id, records, next_cursor, CrawlerMode.passive, source="pull")
                    total_received += result.received
                    total_stored += result.stored
                cursor = next_cursor or cursor
                pages += 1
                has_more = bool(batch.get("has_more", False))
                if not has_more or not records:
                    break
            status = "ok"
            self._set_peg_status(peg_id, status)
            self.store.set_meta("last_sync_at", datetime.now(timezone.utc).isoformat())
            self.log.append("crawler_sync", {"group_id": group.id, "peg_id": peg_id, "pages": pages, "received": total_received, "stored": total_stored, "cursor": cursor})
            return {"peg_id": peg_id, "group_id": group.id, "pages": pages, "received": total_received, "stored": total_stored, "cursor": cursor, "has_more": has_more}
        except Exception as exc:
            self._set_peg_status(peg_id, "error")
            self.log.append("crawler_sync_failed", {"group_id": group.id, "peg_id": peg_id, "error": str(exc)[:300]})
            raise

    def sync_all_passive(self, max_pegs: int = 200) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        groups = {g.id: g for g in self.store.list_groups()}
        for peg in self.store.list_pegs()[:max_pegs]:
            group = groups.get(peg.group_id)
            if not peg.enabled or not group or not group.enabled:
                continue
            if self._effective_mode(peg, group) != CrawlerMode.passive.value:
                continue
            try:
                results.append(self.sync_peg(peg.id))
            except Exception as exc:
                results.append({"peg_id": peg.id, "group_id": peg.group_id, "error": str(exc)[:300]})
        self.store.set_meta("last_sync_at", datetime.now(timezone.utc).isoformat())
        return results

    def _set_peg_status(self, peg_id: str, status: str) -> None:
        peg = self.store.get_peg(peg_id)
        if peg:
            self.store.upsert_peg(peg.model_copy(update={"status": status, "updated_at": datetime.now(timezone.utc)}))

    def _is_streaming(self, peg_id: str) -> bool:
        stream = self._active.get(peg_id)
        return bool(stream and stream.thread.is_alive() and not stream.stop_event.is_set())

    def start_stream(self, peg_id: str) -> dict[str, Any]:
        with self._lock:
            peg = self.store.get_peg(peg_id)
            if not peg:
                raise KeyError(peg_id)
            group = self.store.get_group(peg.group_id)
            if not group:
                raise KeyError(peg.group_id)
            if not peg.enabled:
                raise ValueError(f"peg is disabled: {peg_id}")
            if self._effective_mode(peg, group) != CrawlerMode.active.value:
                raise ValueError("only active pegs can be streamed")
            if self.client is None:
                raise CrawlerOfflineError("crawler client is not configured and simulation is disabled")
            if self._is_streaming(peg_id):
                return {"peg_id": peg_id, "streaming": True, "status": "streaming"}
            stop_event = threading.Event()
            thread = threading.Thread(target=self._stream_loop, args=(group.id, peg_id, stop_event), name=f"crawler-stream-{peg_id}", daemon=True)
            self._active[peg_id] = _ActiveStream(peg_id=peg_id, group_id=group.id, thread=thread, stop_event=stop_event)
            self._set_peg_status(peg_id, "connecting")
            self.log.append("crawler_stream_started", {"group_id": group.id, "peg_id": peg_id, "client": getattr(self.client, "mode", "unknown")})
            thread.start()
            return {"peg_id": peg_id, "streaming": True, "status": "connecting"}

    def stop_stream(self, peg_id: str) -> dict[str, Any]:
        with self._lock:
            stream = self._active.pop(peg_id, None)
        if stream is not None:
            stream.stop_event.set()
            stream.thread.join(timeout=3.0)
            self._set_peg_status(peg_id, "idle")
            self.log.append("crawler_stream_stopped", {"group_id": stream.group_id, "peg_id": peg_id})
        return {"peg_id": peg_id, "streaming": False, "status": "idle"}

    def stop_all(self) -> None:
        for peg_id in list(self._active):
            self.stop_stream(peg_id)

    def _stream_loop(self, group_id: str, peg_id: str, stop_event: threading.Event) -> None:
        client = self.client
        if client is None:
            return
        failures = 0
        try:
            while not stop_event.is_set():
                batch: list[dict[str, Any]] = []
                last_flush = time.monotonic()
                try:
                    self._set_peg_status(peg_id, "streaming")
                    for item in client.stream(group_id, peg_id, stop_event):
                        batch.append(item)
                        now = time.monotonic()
                        if len(batch) >= 10 or now - last_flush >= 0.25:
                            self.ingest(group_id, peg_id, batch, None, CrawlerMode.active, source="stream")
                            batch = []
                            last_flush = now
                        if stop_event.is_set():
                            break
                    failures = 0
                    if batch:
                        self.ingest(group_id, peg_id, batch, None, CrawlerMode.active, source="stream")
                except Exception as exc:
                    if stop_event.is_set():
                        break
                    failures += 1
                    self._set_peg_status(peg_id, "error")
                    self.log.append("crawler_stream_failed", {"group_id": group_id, "peg_id": peg_id, "error": str(exc)[:300], "attempt": failures})
                    if failures >= 3:
                        break
                if stop_event.is_set():
                    break
                stop_event.wait(1.0)
        finally:
            if not stop_event.is_set():
                self._set_peg_status(peg_id, "idle")
            self._active.pop(peg_id, None)

    def latest_ticks(self, peg_id: str, limit: int = 30) -> list[dict[str, Any]]:
        return self.store.list_records(peg_id=peg_id, limit=min(max(1, limit), 500))

    def check_health(self) -> bool | None:
        if self.client is None:
            return None
        try:
            return bool(self.client.health())
        except Exception:
            return False

    def status(self) -> CrawlerStatus:
        stats = self.store.stats()
        mode = getattr(self.client, "mode", "offline") if self.client is not None else "offline"
        return CrawlerStatus(
            configured=bool(self.settings.crawler_api_url),
            mode=mode,
            reachable=None,
            base_url_configured=bool(self.settings.crawler_api_url),
            groups=stats["groups"],
            pegs=stats["pegs"],
            records=stats["records"],
            active_streams=sorted(self._active),
            tasks_total=stats["tasks_total"],
            tasks_running=stats["tasks_running"],
            last_sync_at=self.store.get_meta("last_sync_at"),
        )
