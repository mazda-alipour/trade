"""SQLite persistence for crawler groups, pegs, records and analysis tasks."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.crawler.schemas import AnalysisTask, DataGroup, DataPeg, TaskEvent, parse_dt


class CrawlerStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("CREATE TABLE IF NOT EXISTS groups (id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT NOT NULL)")
            con.execute("CREATE TABLE IF NOT EXISTS pegs (id TEXT PRIMARY KEY, group_id TEXT NOT NULL, data TEXT NOT NULL, updated_at TEXT NOT NULL)")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id TEXT NOT NULL,
                    peg_id TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    snapshot_hash TEXT NOT NULL DEFAULT '',
                    ingested_at TEXT NOT NULL
                )
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_records_peg ON records (peg_id, id DESC)")
            con.execute("CREATE INDEX IF NOT EXISTS idx_records_group ON records (group_id, id DESC)")
            con.execute("CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT NOT NULL)")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS task_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL,
                    progress REAL NOT NULL DEFAULT 0
                )
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_task_events_task ON task_events (task_id, id DESC)")
            con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=15)

    def get_meta(self, key: str) -> str | None:
        with self._connect() as con:
            row = con.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    def count_groups(self) -> int:
        with self._connect() as con:
            return int(con.execute("SELECT count(*) FROM groups").fetchone()[0])

    def upsert_group(self, group: DataGroup) -> DataGroup:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            con.execute(
                "INSERT INTO groups (id, data, updated_at) VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                (group.id, group.model_dump_json(), now),
            )
        return group

    def get_group(self, group_id: str) -> DataGroup | None:
        with self._connect() as con:
            row = con.execute("SELECT data FROM groups WHERE id = ?", (group_id,)).fetchone()
        return DataGroup.model_validate_json(row[0]) if row else None

    def list_groups(self) -> list[DataGroup]:
        with self._connect() as con:
            rows = con.execute("SELECT data FROM groups ORDER BY id").fetchall()
        return [DataGroup.model_validate_json(r[0]) for r in rows]

    def delete_group(self, group_id: str) -> tuple[bool, int]:
        pegs = self.list_pegs(group_id)
        with self._connect() as con:
            con.execute("DELETE FROM records WHERE group_id = ?", (group_id,))
            con.execute("DELETE FROM pegs WHERE group_id = ?", (group_id,))
            cur = con.execute("DELETE FROM groups WHERE id = ?", (group_id,))
        return cur.rowcount > 0, len(pegs)

    def upsert_peg(self, peg: DataPeg) -> DataPeg:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            con.execute(
                "INSERT INTO pegs (id, group_id, data, updated_at) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET group_id = excluded.group_id, data = excluded.data, updated_at = excluded.updated_at",
                (peg.id, peg.group_id, peg.model_dump_json(), now),
            )
        return peg

    def get_peg(self, peg_id: str) -> DataPeg | None:
        with self._connect() as con:
            row = con.execute("SELECT data FROM pegs WHERE id = ?", (peg_id,)).fetchone()
        return DataPeg.model_validate_json(row[0]) if row else None

    def list_pegs(self, group_id: str | None = None) -> list[DataPeg]:
        query = "SELECT data FROM pegs"
        params: list[Any] = []
        if group_id:
            query += " WHERE group_id = ?"
            params.append(group_id)
        query += " ORDER BY group_id, id"
        with self._connect() as con:
            rows = con.execute(query, params).fetchall()
        return [DataPeg.model_validate_json(r[0]) for r in rows]

    def delete_peg(self, peg_id: str) -> bool:
        with self._connect() as con:
            con.execute("DELETE FROM records WHERE peg_id = ?", (peg_id,))
            cur = con.execute("DELETE FROM pegs WHERE id = ?", (peg_id,))
        return cur.rowcount > 0

    def add_records(
        self,
        group_id: str,
        peg_id: str,
        mode: str,
        records: list[dict[str, Any]],
        snapshot_hash: str = "",
    ) -> int:
        now = datetime.now(timezone.utc).isoformat()
        rows = []
        for record in records:
            ts = parse_dt(record.get("ts") or record.get("published_at") or record.get("timestamp")).isoformat()
            rows.append(
                (
                    group_id,
                    peg_id,
                    mode,
                    ts,
                    json.dumps(record, ensure_ascii=False, sort_keys=True, default=str),
                    snapshot_hash,
                    now,
                )
            )
        if not rows:
            return 0
        with self._connect() as con:
            con.executemany(
                "INSERT INTO records (group_id, peg_id, mode, ts, payload, snapshot_hash, ingested_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
        return len(rows)

    def list_records(
        self,
        group_id: str | None = None,
        peg_id: str | None = None,
        limit: int = 100,
        latest: bool = True,
    ) -> list[dict[str, Any]]:
        query = "SELECT id, group_id, peg_id, mode, ts, payload, snapshot_hash, ingested_at FROM records"
        clauses: list[str] = []
        params: list[Any] = []
        if group_id:
            clauses.append("group_id = ?")
            params.append(group_id)
        if peg_id:
            clauses.append("peg_id = ?")
            params.append(peg_id)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY id DESC LIMIT ?" if latest else " ORDER BY id ASC LIMIT ?"
        params.append(limit)
        with self._connect() as con:
            rows = con.execute(query, params).fetchall()
        return [
            {
                "id": r[0],
                "group_id": r[1],
                "peg_id": r[2],
                "mode": r[3],
                "ts": r[4],
                "payload": json.loads(r[5]),
                "snapshot_hash": r[6],
                "ingested_at": r[7],
            }
            for r in rows
        ]

    def count_records(self, group_id: str | None = None, peg_id: str | None = None) -> int:
        query = "SELECT count(*) FROM records"
        clauses: list[str] = []
        params: list[Any] = []
        if group_id:
            clauses.append("group_id = ?")
            params.append(group_id)
        if peg_id:
            clauses.append("peg_id = ?")
            params.append(peg_id)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        with self._connect() as con:
            return int(con.execute(query, params).fetchone()[0])

    def upsert_task(self, task: AnalysisTask) -> AnalysisTask:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as con:
            con.execute(
                "INSERT INTO tasks (id, data, updated_at) VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                (task.id, task.model_dump_json(), now),
            )
        return task

    def get_task(self, task_id: str) -> AnalysisTask | None:
        with self._connect() as con:
            row = con.execute("SELECT data FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return AnalysisTask.model_validate_json(row[0]) if row else None

    def list_tasks(self, status: str | None = None, group_id: str | None = None) -> list[AnalysisTask]:
        tasks = []
        with self._connect() as con:
            rows = con.execute("SELECT data FROM tasks ORDER BY json_extract(data, '$.priority') DESC, json_extract(data, '$.created_at') DESC").fetchall()
        for row in rows:
            task = AnalysisTask.model_validate_json(row[0])
            if status and task.status != status:
                continue
            if group_id and task.group_id != group_id:
                continue
            tasks.append(task)
        return tasks

    def delete_task(self, task_id: str) -> bool:
        with self._connect() as con:
            con.execute("DELETE FROM task_events WHERE task_id = ?", (task_id,))
            cur = con.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cur.rowcount > 0

    def add_event(self, task_id: str, status: str, message: str, progress: float) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT INTO task_events (task_id, ts, status, message, progress) VALUES (?, ?, ?, ?, ?)",
                (task_id, datetime.now(timezone.utc).isoformat(), status, message, progress),
            )

    def list_events(self, task_id: str, limit: int = 50) -> list[TaskEvent]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT id, task_id, ts, status, message, progress FROM task_events WHERE task_id = ? ORDER BY id DESC LIMIT ?",
                (task_id, limit),
            ).fetchall()
        return [
            TaskEvent(id=r[0], task_id=r[1], ts=r[2], status=r[3], message=r[4], progress=r[5])
            for r in reversed(rows)
        ]

    def stats(self) -> dict[str, int]:
        with self._connect() as con:
            groups = int(con.execute("SELECT count(*) FROM groups").fetchone()[0])
            pegs = int(con.execute("SELECT count(*) FROM pegs").fetchone()[0])
            records = int(con.execute("SELECT count(*) FROM records").fetchone()[0])
            tasks = int(con.execute("SELECT count(*) FROM tasks").fetchone()[0])
            running = int(con.execute("SELECT count(*) FROM tasks WHERE json_extract(data, '$.status') = 'running'").fetchone()[0])
        return {"groups": groups, "pegs": pegs, "records": records, "tasks_total": tasks, "tasks_running": running}
