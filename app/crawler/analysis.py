"""Analysis task manager: task definitions, status machine, progress worker."""

from __future__ import annotations

import math
import threading
from datetime import datetime, timezone
from typing import Any

from app.agents.specialists import SentimentAgent
from app.core.log import ImmutableLog
from app.crawler.schemas import (
    AnalysisTask,
    AnalysisTaskKind,
    AnalysisTaskStatus,
    TaskCreate,
    new_id,
)
from app.crawler.store import CrawlerStore

ACTIVE_STATUSES = {AnalysisTaskStatus.queued.value, AnalysisTaskStatus.running.value, AnalysisTaskStatus.paused.value}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisTaskManager:
    def __init__(
        self,
        store: CrawlerStore,
        log: ImmutableLog,
        auto_start: bool = True,
        seed_demo: bool = True,
        tick_interval: float = 0.3,
    ) -> None:
        self.store = store
        self.log = log
        self.auto_start = auto_start
        self.tick_interval = tick_interval
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        if seed_demo:
            self.seed_example_task()

    def seed_example_task(self) -> None:
        if self.store.list_tasks():
            return
        group_id = "sentiment-comments" if self.store.get_group("sentiment-comments") else None
        task = AnalysisTask(
            id=new_id("task"),
            name="تحلیل احساس بر ۱۰۰ میلیون متن کامنت",
            description="نمونه تسک برای تحلیل احساس داده‌های گروه شبکه‌های اجتماعی",
            kind=AnalysisTaskKind.sentiment,
            group_id=group_id,
            total_items=100_000_000,
            unit="متن کامنت",
            batch_size=1000,
        )
        self.store.upsert_task(task)
        self.store.add_event(task.id, task.status, "تسک نمونه ایجاد شد و در صف است", 0.0)

    def ensure_worker(self) -> None:
        if not self.auto_start:
            return
        with self._lock:
            if self._worker is not None and self._worker.is_alive():
                return
            self._stop_event.clear()
            self._worker = threading.Thread(target=self._worker_loop, name="analysis-worker", daemon=True)
            self._worker.start()

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.tick()
            except Exception:
                pass
            self._stop_event.wait(self.tick_interval)

    def shutdown(self) -> None:
        self._stop_event.set()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=2.0)

    def create_task(self, payload: TaskCreate) -> AnalysisTask:
        with self._lock:
            if payload.group_id and not self.store.get_group(payload.group_id):
                raise ValueError(f"group not found: {payload.group_id}")
            if payload.peg_id:
                peg = self.store.get_peg(payload.peg_id)
                if not peg:
                    raise ValueError(f"peg not found: {payload.peg_id}")
                if payload.group_id and peg.group_id != payload.group_id:
                    raise ValueError("peg does not belong to the selected group")
            total = payload.total_items
            if total <= 0:
                total = self.store.count_records(group_id=payload.group_id, peg_id=payload.peg_id) or 1
            task = AnalysisTask(
                id=new_id("task"),
                name=payload.name,
                description=payload.description,
                kind=payload.kind,
                group_id=payload.group_id,
                peg_id=payload.peg_id,
                dataset_id=payload.dataset_id,
                owner_id=getattr(payload, "owner_id", None),
                status=AnalysisTaskStatus.queued,
                priority=payload.priority,
                total_items=total,
                unit=payload.unit,
                batch_size=payload.batch_size,
                config=payload.config,
            )
            self.store.upsert_task(task)
            self.store.add_event(task.id, task.status, "تسک ایجاد شد و در صف قرار گرفت", 0.0)
            self.log.append("analysis_task_created", {"task_id": task.id, "kind": task.kind, "total_items": task.total_items, "group_id": task.group_id})
            self.ensure_worker()
            return task

    def act(self, task_id: str, action: str) -> AnalysisTask:
        with self._lock:
            task = self.store.get_task(task_id)
            if not task:
                raise KeyError(task_id)
            now = _now()
            status = task.status
            if action == "start":
                if status != AnalysisTaskStatus.queued.value:
                    raise ValueError(f"cannot start task in status {status}")
                updated = task.model_copy(update={"status": AnalysisTaskStatus.running.value, "started_at": now, "updated_at": now})
                message = "تسک شروع شد"
            elif action == "pause":
                if status != AnalysisTaskStatus.running.value:
                    raise ValueError(f"cannot pause task in status {status}")
                updated = task.model_copy(update={"status": AnalysisTaskStatus.paused.value, "updated_at": now})
                message = "تسک موقتاً متوقف شد"
            elif action == "resume":
                if status != AnalysisTaskStatus.paused.value:
                    raise ValueError(f"cannot resume task in status {status}")
                updated = task.model_copy(update={"status": AnalysisTaskStatus.running.value, "updated_at": now})
                message = "تسک از سر گرفته شد"
            elif action == "cancel":
                if status not in ACTIVE_STATUSES:
                    raise ValueError(f"cannot cancel task in status {status}")
                updated = task.model_copy(update={"status": AnalysisTaskStatus.cancelled.value, "finished_at": now, "updated_at": now})
                message = "تسک لغو شد"
            elif action == "retry":
                if status not in {AnalysisTaskStatus.failed.value, AnalysisTaskStatus.cancelled.value}:
                    raise ValueError(f"cannot retry task in status {status}")
                updated = task.model_copy(
                    update={
                        "status": AnalysisTaskStatus.running.value,
                        "processed_items": 0,
                        "progress": 0.0,
                        "error": None,
                        "result": None,
                        "started_at": now,
                        "finished_at": None,
                        "updated_at": now,
                    }
                )
                message = "تسک برای اجرای مجدد آماده شد"
            else:
                raise ValueError(f"unknown action: {action}")
            self.store.upsert_task(updated)
            self.store.add_event(updated.id, updated.status, message, updated.progress)
            self.log.append("analysis_task_action", {"task_id": updated.id, "action": action, "status": updated.status})
            self.ensure_worker()
            return updated

    def tick(self) -> int:
        advanced = 0
        with self._lock:
            for task in self.store.list_tasks(status=AnalysisTaskStatus.running.value):
                try:
                    self._advance(task)
                    advanced += 1
                except Exception as exc:
                    failed = task.model_copy(
                        update={
                            "status": AnalysisTaskStatus.failed.value,
                            "error": str(exc)[:500],
                            "finished_at": _now(),
                            "updated_at": _now(),
                        }
                    )
                    self.store.upsert_task(failed)
                    self.store.add_event(failed.id, failed.status, f"خطای تحلیل: {str(exc)[:200]}", failed.progress)
                    self.log.append("analysis_task_failed", {"task_id": failed.id, "error": str(exc)[:300]})
        return advanced

    def _advance(self, task: AnalysisTask) -> None:
        total = max(1, task.total_items)
        remaining = max(0, total - task.processed_items)
        if remaining == 0:
            finished = task.model_copy(
                update={
                    "status": AnalysisTaskStatus.completed.value,
                    "progress": 100.0,
                    "finished_at": task.finished_at or _now(),
                    "updated_at": _now(),
                }
            )
            self.store.upsert_task(finished)
            return
        step = min(remaining, max(task.batch_size, math.ceil(total / 20)))
        result = task.result
        if result is None:
            result = self._initial_result(task)
        processed = min(total, task.processed_items + step)
        progress = round(processed / total * 100.0, 2)
        now = _now()
        if processed >= total:
            result = {**result, "processed": processed, "total": total, "completed": True}
            updated = task.model_copy(
                update={
                    "processed_items": processed,
                    "progress": 100.0,
                    "status": AnalysisTaskStatus.completed.value,
                    "result": result,
                    "finished_at": now,
                    "updated_at": now,
                }
            )
            message = f"تحلیل کامل شد: {processed} {task.unit}"
            self.store.upsert_task(updated)
            self.store.add_event(updated.id, updated.status, message, 100.0)
            self.log.append("analysis_task_completed", {"task_id": updated.id, "processed_items": processed})
        else:
            result = {**result, "processed": processed, "total": total}
            updated = task.model_copy(
                update={
                    "processed_items": processed,
                    "progress": progress,
                    "result": result,
                    "updated_at": now,
                }
            )
            message = f"پردازش {processed} از {total} {task.unit} ({progress:.1f}٪)"
            self.store.upsert_task(updated)
            self.store.add_event(updated.id, updated.status, message, progress)

    def _initial_result(self, task: AnalysisTask) -> dict[str, Any]:
        if task.kind != AnalysisTaskKind.sentiment.value:
            return {"analyzer": "builtin_placeholder", "simulated": True, "kind": task.kind}
        records = self.store.list_records(group_id=task.group_id, peg_id=task.peg_id, limit=200)
        texts: list[str] = []
        for record in records:
            payload = record.get("payload") or {}
            for key in ("text", "content", "comment", "body", "caption"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    texts.append(value.strip())
                    break
        bullish = SentimentAgent.bullish
        bearish = SentimentAgent.bearish
        positive = negative = neutral = 0
        for text in texts:
            lowered = text.lower()
            pos = sum(lowered.count(word) for word in bullish)
            neg = sum(lowered.count(word) for word in bearish)
            if pos > neg:
                positive += 1
            elif neg > pos:
                negative += 1
            else:
                neutral += 1
        total = len(texts)
        bias = round((positive - negative) / total, 3) if total else 0.0
        return {
            "analyzer": "lexicon_v1",
            "simulated": True,
            "sample_size": total,
            "positive": positive,
            "negative": negative,
            "neutral": neutral,
            "bias": bias,
        }

    def list_tasks(self, status: str | None = None, group_id: str | None = None) -> list[AnalysisTask]:
        return self.store.list_tasks(status=status, group_id=group_id)

    def get_task_detail(self, task_id: str) -> dict[str, Any] | None:
        task = self.store.get_task(task_id)
        if not task:
            return None
        data = task.model_dump(mode="json")
        data["events"] = [event.model_dump(mode="json") for event in self.store.list_events(task_id)]
        return data

    def delete_task(self, task_id: str) -> bool:
        with self._lock:
            task = self.store.get_task(task_id)
            if not task:
                return False
            if task.status == AnalysisTaskStatus.running.value:
                task = task.model_copy(
                    update={"status": AnalysisTaskStatus.cancelled.value, "finished_at": _now(), "updated_at": _now()}
                )
                self.store.upsert_task(task)
            deleted = self.store.delete_task(task_id)
            if deleted:
                self.log.append("analysis_task_deleted", {"task_id": task_id})
            return deleted
