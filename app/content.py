"""Analyst workspace content: datasets, plans, feed/blog posts and analysis sources."""

from __future__ import annotations

import csv
import io
import json
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,79}$")
PLAN_KINDS = ("investment", "training", "signal", "other")
POST_KINDS = ("tweet", "blog")
SOURCE_PROVIDERS = ("telegram", "x", "instagram", "youtube", "linkedin", "website", "other")
DATASET_KINDS = ("manual", "file", "link")
MAX_ROWS = 5000


class ContentError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_cover(value: Any) -> str:
    url = str(value or "").strip()
    if not url:
        return ""
    if len(url) > 500:
        raise ContentError(422, "آدرس تصویر کاور حداکثر ۵۰۰ کاراکتر است")
    if url.startswith("/") and not url.startswith("//"):
        return url
    if url.startswith("https://") or url.startswith("http://"):
        return url
    raise ContentError(422, "آدرس تصویر کاور باید با https:// یا / شروع شود")

def _parse_rows(kind: str, content: str | None, rows: list[Any] | None) -> list[Any]:
    if rows is not None:
        if not isinstance(rows, list):
            raise ContentError(422, "rows باید آرایه باشد")
        return rows[:MAX_ROWS]
    text = (content or "").strip()
    if not text:
        return []
    if kind == "link":
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed[:MAX_ROWS]
    except json.JSONDecodeError:
        pass
    sample = text[:2000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    if not reader.fieldnames:
        raise ContentError(422, "محتوای فایل قابل خواندن نیست (CSV یا JSON آرایه‌ای بفرستید)")
    out = []
    for index, row in enumerate(reader):
        if index >= MAX_ROWS:
            break
        out.append(dict(row))
    return out


class ContentStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS datasets (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    format TEXT NOT NULL DEFAULT 'json',
                    source_url TEXT,
                    rows_count INTEGER NOT NULL DEFAULT 0,
                    preview_json TEXT NOT NULL DEFAULT '[]',
                    rows_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS plans (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'investment',
                    summary TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    price REAL NOT NULL DEFAULT 0,
                    duration TEXT NOT NULL DEFAULT '',
                    contact_url TEXT NOT NULL DEFAULT '',
                    published INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS feed_posts (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL,
                    kind TEXT NOT NULL DEFAULT 'tweet',
                    title TEXT NOT NULL DEFAULT '',
                    slug TEXT UNIQUE,
                    category TEXT NOT NULL DEFAULT 'تحلیل',
                    body TEXT NOT NULL DEFAULT '',
                    published INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS sources (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL,
                    provider TEXT NOT NULL DEFAULT 'other',
                    title TEXT NOT NULL,
                    handle TEXT NOT NULL DEFAULT '',
                    url TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            post_columns = {row["name"] for row in con.execute("PRAGMA table_info(feed_posts)").fetchall()}
            if "cover_url" not in post_columns:
                con.execute("ALTER TABLE feed_posts ADD COLUMN cover_url TEXT NOT NULL DEFAULT ''")
            source_columns = {row["name"] for row in con.execute("PRAGMA table_info(sources)").fetchall()}
            for name, ddl in (
                ("status", "TEXT NOT NULL DEFAULT 'linked'"),
                ("external_id", "TEXT"),
                ("connected_at", "TEXT"),
                ("credentials_json", "TEXT NOT NULL DEFAULT '{}'"),
                ("auto_publish", "INTEGER NOT NULL DEFAULT 0"),
            ):
                if name not in source_columns:
                    con.execute(f"ALTER TABLE sources ADD COLUMN {name} {ddl}")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS source_oauth_states (
                    state TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    owner_id INTEGER NOT NULL,
                    verifier TEXT NOT NULL,
                    redirect_uri TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS blog_comments (
                    id TEXT PRIMARY KEY,
                    slug TEXT NOT NULL,
                    user_id INTEGER NOT NULL,
                    author_name TEXT NOT NULL DEFAULT '',
                    author_avatar TEXT,
                    author_role TEXT NOT NULL DEFAULT 'consumer',
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS post_deliveries (
                    id TEXT PRIMARY KEY,
                    post_id TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        return con

    # ---------- datasets ----------

    def create_dataset(
        self,
        owner_id: int,
        name: str,
        kind: str,
        content: str | None = None,
        rows: list[Any] | None = None,
        source_url: str | None = None,
    ) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ContentError(422, "نام مجموعه داده لازم است")
        if kind not in DATASET_KINDS:
            raise ContentError(422, "نوع مجموعه داده نامعتبر است")
        parsed = _parse_rows(kind, content, rows)
        fmt = "json"
        text = (content or "").strip()
        if kind == "link":
            fmt = "link"
        elif rows is None and text and not text.startswith("["):
            fmt = "csv"
        dataset = {
            "id": f"ds-{secrets.token_hex(5)}",
            "owner_id": owner_id,
            "name": name[:120],
            "kind": kind,
            "format": fmt,
            "source_url": (source_url or "").strip() or None,
            "rows_count": len(parsed),
            "preview": parsed[:5],
            "rows": parsed,
            "created_at": _now_iso(),
        }
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO datasets (id, owner_id, name, kind, format, source_url, rows_count, preview_json, rows_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset["id"],
                    owner_id,
                    dataset["name"],
                    kind,
                    fmt,
                    dataset["source_url"],
                    dataset["rows_count"],
                    json.dumps(dataset["preview"], ensure_ascii=False),
                    json.dumps(parsed, ensure_ascii=False),
                    dataset["created_at"],
                ),
            )
        return {key: value for key, value in dataset.items() if key != "rows"}

    def _dataset_dict(self, row: Any, include_rows: bool = False) -> dict[str, Any]:
        data = {
            "id": row["id"],
            "owner_id": row["owner_id"],
            "name": row["name"],
            "kind": row["kind"],
            "format": row["format"],
            "source_url": row["source_url"],
            "rows_count": row["rows_count"],
            "preview": json.loads(row["preview_json"] or "[]"),
            "created_at": row["created_at"],
        }
        if include_rows:
            data["rows"] = json.loads(row["rows_json"] or "[]")
        return data

    def list_datasets(self, owner_id: int | None = None) -> list[dict[str, Any]]:
        with self._connect() as con:
            if owner_id is None:
                rows = con.execute("SELECT * FROM datasets ORDER BY created_at DESC").fetchall()
            else:
                rows = con.execute("SELECT * FROM datasets WHERE owner_id = ? ORDER BY created_at DESC", (owner_id,)).fetchall()
        return [self._dataset_dict(row) for row in rows]

    def get_dataset(self, dataset_id: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        return self._dataset_dict(row, include_rows=True) if row else None

    def delete_dataset(self, dataset_id: str, owner_id: int | None = None) -> bool:
        with self._connect() as con:
            if owner_id is None:
                cur = con.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
            else:
                cur = con.execute("DELETE FROM datasets WHERE id = ? AND owner_id = ?", (dataset_id, owner_id))
        return cur.rowcount > 0

    # ---------- plans ----------

    def _plan_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["published"] = bool(data["published"])
        return data

    def get_plan(self, plan_id: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        return self._plan_dict(row) if row else None

    def create_plan(self, owner_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        title = (payload.get("title") or "").strip()
        if not title:
            raise ContentError(422, "عنوان پلن لازم است")
        kind = payload.get("kind") or "investment"
        if kind not in PLAN_KINDS:
            raise ContentError(422, "نوع پلن نامعتبر است")
        price = float(payload.get("price") or 0)
        if price < 0:
            raise ContentError(422, "قیمت نمی‌تواند منفی باشد")
        now = _now_iso()
        plan = {
            "id": f"plan-{secrets.token_hex(5)}",
            "owner_id": owner_id,
            "title": title[:160],
            "kind": kind,
            "summary": (payload.get("summary") or "").strip()[:500],
            "description": (payload.get("description") or "").strip()[:8000],
            "price": price,
            "duration": (payload.get("duration") or "").strip()[:80],
            "contact_url": (payload.get("contact_url") or "").strip()[:500],
            "published": 1 if payload.get("published") else 0,
            "created_at": now,
            "updated_at": now,
        }
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO plans (id, owner_id, title, kind, summary, description, price, duration, contact_url, published, created_at, updated_at)
                VALUES (:id, :owner_id, :title, :kind, :summary, :description, :price, :duration, :contact_url, :published, :created_at, :updated_at)
                """,
                plan,
            )
        return plan

    def list_plans(self, owner_id: int | None = None, include_unpublished: bool = False) -> list[dict[str, Any]]:
        with self._connect() as con:
            if owner_id is None:
                rows = con.execute("SELECT * FROM plans ORDER BY created_at DESC").fetchall()
            elif include_unpublished:
                rows = con.execute(
                    "SELECT * FROM plans WHERE published = 1 OR owner_id = ? ORDER BY created_at DESC",
                    (owner_id,),
                ).fetchall()
            else:
                rows = con.execute("SELECT * FROM plans WHERE published = 1 ORDER BY created_at DESC").fetchall()
        return [self._plan_dict(row) for row in rows]

    def update_plan(self, plan_id: str, payload: dict[str, Any], owner_id: int | None = None) -> dict[str, Any] | None:
        fields: dict[str, Any] = {}
        for key in ("title", "summary", "description", "duration", "contact_url", "kind"):
            if key in payload and payload[key] is not None:
                fields[key] = str(payload[key]).strip()
        if "kind" in fields and fields["kind"] not in PLAN_KINDS:
            raise ContentError(422, "نوع پلن نامعتبر است")
        if "price" in payload and payload["price"] is not None:
            price = float(payload["price"])
            if price < 0:
                raise ContentError(422, "قیمت نمی‌تواند منفی باشد")
            fields["price"] = price
        if "published" in payload and payload["published"] is not None:
            fields["published"] = 1 if payload["published"] else 0
        fields["updated_at"] = _now_iso()
        assignments = ", ".join(f"{key} = :{key}" for key in fields)
        params = dict(fields)
        params["id"] = plan_id
        with self._connect() as con:
            row = con.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
            if not row or (owner_id is not None and row["owner_id"] != owner_id):
                return None
            con.execute(f"UPDATE plans SET {assignments} WHERE id = :id", params)
            row = con.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        return self._plan_dict(row)

    def delete_plan(self, plan_id: str, owner_id: int | None = None) -> bool:
        with self._connect() as con:
            if owner_id is None:
                cur = con.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
            else:
                cur = con.execute("DELETE FROM plans WHERE id = ? AND owner_id = ?", (plan_id, owner_id))
        return cur.rowcount > 0

    # ---------- feed & blog posts ----------

    def _post_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["published"] = bool(data["published"])
        return data

    def create_post(self, owner_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        kind = payload.get("kind") or "tweet"
        if kind not in POST_KINDS:
            raise ContentError(422, "نوع پست نامعتبر است")
        body = (payload.get("body") or "").strip()
        if not body:
            raise ContentError(422, "متن پست لازم است")
        if kind == "tweet" and len(body) > 1200:
            raise ContentError(422, "متن توییت حداکثر ۱۲۰۰ کاراکتر است")
        title = (payload.get("title") or "").strip()[:180]
        slug = (payload.get("slug") or "").strip().lower() or None
        if kind == "blog":
            if not title:
                raise ContentError(422, "عنوان مقاله لازم است")
            if slug is None:
                slug = f"post-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3)}"
            if not SLUG_RE.match(slug):
                raise ContentError(422, "اسلاگ فقط حروف کوچک انگلیسی، عدد و خط تیره (۳ تا ۸۰ کاراکتر)")
        else:
            slug = None
        cover_url = _clean_cover(payload.get("cover_url")) if kind == "blog" else ""
        now = _now_iso()
        post = {
            "id": f"post-{secrets.token_hex(5)}",
            "owner_id": owner_id,
            "kind": kind,
            "title": title,
            "slug": slug,
            "category": (payload.get("category") or "تحلیل").strip()[:60] or "تحلیل",
            "body": body[:20000],
            "cover_url": cover_url,
            "published": 1 if payload.get("published", True) else 0,
            "created_at": now,
            "updated_at": now,
        }
        try:
            with self._connect() as con:
                con.execute(
                    """
                    INSERT INTO feed_posts (id, owner_id, kind, title, slug, category, body, cover_url, published, created_at, updated_at)
                    VALUES (:id, :owner_id, :kind, :title, :slug, :category, :body, :cover_url, :published, :created_at, :updated_at)
                    """,
                    post,
                )
        except sqlite3.IntegrityError as exc:
            raise ContentError(409, "این اسلاگ قبلاً استفاده شده است") from exc
        return post

    def list_posts(
        self,
        kind: str | None = None,
        owner_id: int | None = None,
        published_only: bool = False,
    ) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        if owner_id is not None:
            clauses.append("owner_id = ?")
            params.append(owner_id)
        if published_only:
            clauses.append("published = 1")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as con:
            rows = con.execute(f"SELECT * FROM feed_posts {where} ORDER BY created_at DESC", params).fetchall()
        return [self._post_dict(row) for row in rows]

    def get_post_by_slug(self, slug: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM feed_posts WHERE slug = ? AND kind = 'blog'", (slug,)).fetchone()
        return self._post_dict(row) if row else None

    def update_post(self, post_id: str, payload: dict[str, Any], owner_id: int | None = None) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM feed_posts WHERE id = ?", (post_id,)).fetchone()
            if not row or (owner_id is not None and row["owner_id"] != owner_id):
                return None
            updates: dict[str, Any] = {"updated_at": _now_iso()}
            for key in ("title", "category", "body"):
                if key in payload and payload[key] is not None:
                    updates[key] = str(payload[key]).strip()
            if "cover_url" in payload and payload["cover_url"] is not None:
                updates["cover_url"] = _clean_cover(payload["cover_url"])
            if "published" in payload and payload["published"] is not None:
                updates["published"] = 1 if payload["published"] else 0
            assignments = ", ".join(f"{key} = :{key}" for key in updates)
            updates["id"] = post_id
            con.execute(f"UPDATE feed_posts SET {assignments} WHERE id = :id", updates)
            row = con.execute("SELECT * FROM feed_posts WHERE id = ?", (post_id,)).fetchone()
        return self._post_dict(row)

    def delete_post(self, post_id: str, owner_id: int | None = None) -> bool:
        with self._connect() as con:
            if owner_id is None:
                cur = con.execute("DELETE FROM feed_posts WHERE id = ?", (post_id,))
            else:
                cur = con.execute("DELETE FROM feed_posts WHERE id = ? AND owner_id = ?", (post_id, owner_id))
        return cur.rowcount > 0

    # ---------- blog comments ----------

    def list_comments(self, slug: str) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute("SELECT * FROM blog_comments WHERE slug = ? ORDER BY created_at ASC", (slug,)).fetchall()
        return [dict(row) for row in rows]

    def comment_counts(self) -> dict[str, int]:
        with self._connect() as con:
            rows = con.execute("SELECT slug, COUNT(*) AS total FROM blog_comments GROUP BY slug").fetchall()
        return {row["slug"]: int(row["total"]) for row in rows}

    def create_comment(self, slug: str, user: dict[str, Any], body: str) -> dict[str, Any]:
        slug = (slug or "").strip().lower()
        if not SLUG_RE.match(slug):
            raise ContentError(404, "مقاله یافت نشد")
        text = (body or "").strip()
        if len(text) < 2:
            raise ContentError(422, "متن نظر خیلی کوتاه است")
        if len(text) > 2000:
            raise ContentError(422, "متن نظر حداکثر ۲۰۰۰ کاراکتر است")
        name = (user.get("name") or user.get("email") or user.get("phone") or "کاربر").strip()[:80]
        comment = {
            "id": f"cmt-{secrets.token_hex(5)}",
            "slug": slug,
            "user_id": user["id"],
            "author_name": name,
            "author_avatar": user.get("avatar"),
            "author_role": user.get("role", "consumer"),
            "body": text,
            "created_at": _now_iso(),
        }
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO blog_comments (id, slug, user_id, author_name, author_avatar, author_role, body, created_at)
                VALUES (:id, :slug, :user_id, :author_name, :author_avatar, :author_role, :body, :created_at)
                """,
                comment,
            )
        return comment

    def delete_comment(self, comment_id: str, user: dict[str, Any]) -> bool:
        with self._connect() as con:
            row = con.execute("SELECT user_id FROM blog_comments WHERE id = ?", (comment_id,)).fetchone()
            if not row:
                return False
            if user.get("role") != "admin" and row["user_id"] != user["id"]:
                raise ContentError(403, "فقط نویسنده نظر یا ادمین می‌تواند آن را حذف کند")
            con.execute("DELETE FROM blog_comments WHERE id = ?", (comment_id,))
        return True

    # ---------- sources ----------

    def _source_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        credentials = json.loads(data.pop("credentials_json", "{}") or "{}")
        connected = data.get("status") == "connected" and bool(credentials)
        data["connected"] = connected
        data["status"] = "connected" if connected else "linked"
        data["auto_publish"] = bool(data.get("auto_publish"))
        return data

    def create_source(self, owner_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        title = (payload.get("title") or "").strip()
        if not title:
            raise ContentError(422, "عنوان منبع لازم است")
        provider = payload.get("provider") or "other"
        if provider not in SOURCE_PROVIDERS:
            raise ContentError(422, "ارائه‌دهنده منبع نامعتبر است")
        source = {
            "id": f"src-{secrets.token_hex(5)}",
            "owner_id": owner_id,
            "provider": provider,
            "title": title[:120],
            "handle": (payload.get("handle") or "").strip()[:120],
            "url": (payload.get("url") or "").strip()[:500],
            "description": (payload.get("description") or "").strip()[:500],
            "auto_publish": 1 if payload.get("auto_publish") else 0,
            "created_at": _now_iso(),
        }
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO sources (id, owner_id, provider, title, handle, url, description, auto_publish, created_at)
                VALUES (:id, :owner_id, :provider, :title, :handle, :url, :description, :auto_publish, :created_at)
                """,
                source,
            )
            row = con.execute("SELECT * FROM sources WHERE id = ?", (source["id"],)).fetchone()
        return self._source_dict(row)

    def list_sources(self) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute("SELECT * FROM sources ORDER BY created_at DESC").fetchall()
        return [self._source_dict(row) for row in rows]

    def get_source(self, source_id: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        return self._source_dict(row) if row else None

    def get_source_credentials(self, source_id: str) -> dict[str, Any]:
        with self._connect() as con:
            row = con.execute("SELECT credentials_json FROM sources WHERE id = ?", (source_id,)).fetchone()
        return json.loads(row["credentials_json"] or "{}") if row else {}

    def set_source_connection(
        self,
        source_id: str,
        credentials: dict[str, Any],
        external_id: str | None,
        handle: str | None = None,
        title: str | None = None,
        auto_publish: bool | None = None,
    ) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
            if not row:
                return None
            con.execute(
                """
                UPDATE sources
                SET status = 'connected', credentials_json = ?, external_id = ?, connected_at = ?,
                    handle = COALESCE(?, handle), title = COALESCE(?, title),
                    auto_publish = COALESCE(?, auto_publish)
                WHERE id = ?
                """,
                (
                    json.dumps(credentials, ensure_ascii=False),
                    external_id,
                    _now_iso(),
                    handle,
                    title,
                    1 if auto_publish else 0 if auto_publish is not None else None,
                    source_id,
                ),
            )
            row = con.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        return self._source_dict(row)

    def disconnect_source(self, source_id: str) -> dict[str, Any] | None:
        with self._connect() as con:
            con.execute(
                "UPDATE sources SET status = 'linked', credentials_json = '{}', external_id = NULL, connected_at = NULL WHERE id = ?",
                (source_id,),
            )
            row = con.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        return self._source_dict(row) if row else None

    def set_source_auto_publish(self, source_id: str, auto_publish: bool) -> dict[str, Any] | None:
        with self._connect() as con:
            con.execute("UPDATE sources SET auto_publish = ? WHERE id = ?", (1 if auto_publish else 0, source_id))
            row = con.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
        return self._source_dict(row) if row else None

    def list_publish_targets(self, owner_id: int) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT * FROM sources WHERE owner_id = ? AND status = 'connected' AND auto_publish = 1",
                (owner_id,),
            ).fetchall()
        return [self._source_dict(row) for row in rows]

    def delete_source(self, source_id: str, owner_id: int | None = None) -> bool:
        with self._connect() as con:
            if owner_id is None:
                cur = con.execute("DELETE FROM sources WHERE id = ?", (source_id,))
            else:
                cur = con.execute("DELETE FROM sources WHERE id = ? AND owner_id = ?", (source_id, owner_id))
            con.execute("DELETE FROM source_oauth_states WHERE source_id = ?", (source_id,))
        return cur.rowcount > 0

    # ---------- OAuth states for social connections ----------

    def create_oauth_state(self, source_id: str, owner_id: int, verifier: str, redirect_uri: str) -> str:
        state = secrets.token_urlsafe(24)
        with self._connect() as con:
            con.execute(
                "INSERT INTO source_oauth_states (state, source_id, owner_id, verifier, redirect_uri, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (state, source_id, owner_id, verifier, redirect_uri, _now_iso()),
            )
        return state

    def consume_oauth_state(self, state: str) -> dict[str, Any] | None:
        with self._connect() as con:
            row = con.execute("SELECT * FROM source_oauth_states WHERE state = ?", (state,)).fetchone()
            if not row:
                return None
            con.execute("DELETE FROM source_oauth_states WHERE state = ?", (state,))
        return dict(row)

    # ---------- post deliveries ----------

    def add_delivery(self, post_id: str, source_id: str, provider: str, status: str, error: str | None = None) -> dict[str, Any]:
        delivery = {
            "id": f"dlv-{secrets.token_hex(5)}",
            "post_id": post_id,
            "source_id": source_id,
            "provider": provider,
            "status": status,
            "error": error,
            "created_at": _now_iso(),
        }
        with self._connect() as con:
            con.execute(
                """
                INSERT INTO post_deliveries (id, post_id, source_id, provider, status, error, created_at)
                VALUES (:id, :post_id, :source_id, :provider, :status, :error, :created_at)
                """,
                delivery,
            )
        return delivery

    def list_deliveries(self, post_id: str) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute("SELECT * FROM post_deliveries WHERE post_id = ? ORDER BY created_at", (post_id,)).fetchall()
        return [dict(row) for row in rows]
