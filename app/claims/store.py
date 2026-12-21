"""SQLite store for claims, analysts and journals."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.data.schemas import Claim


class ClaimStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS claims (
                    id TEXT PRIMARY KEY,
                    analyst_id TEXT NOT NULL,
                    data TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    body TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def upsert(self, claim: Claim) -> None:
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO claims (id, analyst_id, data, updated_at) VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at
                """,
                (
                    claim.id,
                    claim.analyst_id,
                    claim.model_dump_json(),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def get(self, claim_id: str) -> Claim | None:
        with self._connect() as con:
            row = con.execute("SELECT data FROM claims WHERE id = ?", (claim_id,)).fetchone()
        return Claim.model_validate_json(row[0]) if row else None

    def list_claims(self, analyst_id: str | None = None) -> list[Claim]:
        query = "SELECT data FROM claims"
        params: list[str] = []
        if analyst_id:
            query += " WHERE analyst_id = ?"
            params.append(analyst_id)
        query += " ORDER BY json_extract(data, '$.published_at') DESC"
        with self._connect() as con:
            rows = con.execute(query, params).fetchall()
        return [Claim.model_validate_json(r[0]) for r in rows]

    def add_journal(self, body: str) -> int:
        with self._connect() as con:
            cur = con.execute(
                "INSERT INTO journal (ts, body) VALUES (?, ?)",
                (datetime.now(timezone.utc).isoformat(), body),
            )
            return int(cur.lastrowid)

    def list_journal(self) -> list[dict]:
        with self._connect() as con:
            rows = con.execute("SELECT id, ts, body FROM journal ORDER BY id DESC").fetchall()
        return [{"id": r[0], "ts": r[1], "body": r[2]} for r in rows]
