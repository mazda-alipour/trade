"""Hash-chained append-only immutable log."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ImmutableLog:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS log (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    prev_hash TEXT NOT NULL,
                    ts TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    hash TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _last_hash(self) -> str:
        with self._connect() as con:
            row = con.execute("SELECT hash FROM log ORDER BY seq DESC LIMIT 1").fetchone()
        return row[0] if row else "GENESIS"

    def append(self, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        prev_hash = self._last_hash()
        ts = datetime.now(timezone.utc).isoformat()
        body = json.dumps({"prev_hash": prev_hash, "ts": ts, "kind": kind, "payload": payload}, sort_keys=True, default=str)
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        with self._connect() as con:
            cur = con.execute(
                "INSERT INTO log (prev_hash, ts, kind, payload, hash) VALUES (?, ?, ?, ?, ?)",
                (prev_hash, ts, kind, json.dumps(payload, sort_keys=True, default=str), digest),
            )
            seq = cur.lastrowid
        return {"seq": seq, "prev_hash": prev_hash, "ts": ts, "kind": kind, "payload": payload, "hash": digest}

    def entries(self) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute("SELECT seq, prev_hash, ts, kind, payload, hash FROM log ORDER BY seq").fetchall()
        return [
            {"seq": r[0], "prev_hash": r[1], "ts": r[2], "kind": r[3], "payload": json.loads(r[4]), "hash": r[5]}
            for r in rows
        ]

    def verify(self) -> bool:
        prev = "GENESIS"
        for entry in self.entries():
            if entry["prev_hash"] != prev:
                return False
            body = json.dumps(
                {
                    "prev_hash": entry["prev_hash"],
                    "ts": entry["ts"],
                    "kind": entry["kind"],
                    "payload": entry["payload"],
                },
                sort_keys=True,
                default=str,
            )
            if hashlib.sha256(body.encode("utf-8")).hexdigest() != entry["hash"]:
                return False
            prev = entry["hash"]
        return True
