"""Crawler service clients: HTTP contract implementation and local simulator."""

from __future__ import annotations

import json
import random
import threading
import time
from datetime import datetime, timezone
from typing import Any, Iterator, Protocol

import httpx

from app.core.config import Settings
from app.data.adapters.base import DataSourceError


class CrawlerClient(Protocol):
    mode: str

    def health(self) -> bool: ...

    def pull(self, group_id: str, peg_id: str, cursor: str | None, limit: int) -> dict[str, Any]: ...

    def stream(self, group_id: str, peg_id: str, stop_event: threading.Event | None = None) -> Iterator[dict[str, Any]]: ...


class HttpCrawlerClient:
    """Contract client for the future crawler service.

    Expected endpoints:
      GET {base}/health
      GET {base}/groups/{group_id}/pegs/{peg_id}/deliveries?cursor=&limit=
          -> {"records": [...], "next_cursor": "...", "has_more": false}
      GET {base}/stream?group_id=&peg_id=  (SSE or NDJSON, long-lived)
    """

    mode = "live"

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.client = client

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def health(self) -> bool:
        if not self.base_url:
            return False
        try:
            if self.client is not None:
                response = self.client.get(f"{self.base_url}/health", headers=self._headers(), timeout=3.0)
            else:
                response = httpx.get(f"{self.base_url}/health", headers=self._headers(), timeout=3.0)
            return response.is_success
        except Exception:
            return False

    def pull(self, group_id: str, peg_id: str, cursor: str | None, limit: int) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if cursor:
            params["cursor"] = cursor
        try:
            url = f"{self.base_url}/groups/{group_id}/pegs/{peg_id}/deliveries"
            if self.client is not None:
                response = self.client.get(url, params=params, headers=self._headers(), timeout=self.timeout)
            else:
                response = httpx.get(url, params=params, headers=self._headers(), timeout=self.timeout)
            response.raise_for_status()
            body = response.json()
        except Exception as exc:
            raise DataSourceError(f"crawler pull failed for {group_id}/{peg_id}: {exc}") from exc
        if isinstance(body, list):
            return {"records": body, "next_cursor": None, "has_more": False}
        if not isinstance(body, dict) or not isinstance(body.get("records", []), list):
            raise DataSourceError("crawler delivery response must contain a records list")
        return {
            "records": body.get("records", []),
            "next_cursor": body.get("next_cursor") or body.get("cursor"),
            "has_more": bool(body.get("has_more", False)),
        }

    def stream(self, group_id: str, peg_id: str, stop_event: threading.Event | None = None) -> Iterator[dict[str, Any]]:
        url = f"{self.base_url}/stream"
        headers = {**self._headers(), "Accept": "text/event-stream, application/x-ndjson"}
        try:
            timeout = httpx.Timeout(self.timeout, read=None)
            if self.client is not None:
                stream_context = self.client.stream("GET", url, params={"group_id": group_id, "peg_id": peg_id}, headers=headers, timeout=timeout)
            else:
                stream_context = httpx.stream("GET", url, params={"group_id": group_id, "peg_id": peg_id}, headers=headers, timeout=timeout)
            with stream_context as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if stop_event is not None and stop_event.is_set():
                        break
                    text = line.strip()
                    if not text or text.startswith(":"):
                        continue
                    if text.startswith("data:"):
                        text = text[5:].strip()
                    if not text:
                        continue
                    try:
                        item = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(item, dict):
                        yield item
        except DataSourceError:
            raise
        except Exception as exc:
            raise DataSourceError(f"crawler stream failed for {group_id}/{peg_id}: {exc}") from exc


class SimulatedCrawlerClient:
    """Deterministic local simulator used until the real crawler service is connected."""

    mode = "simulated"

    def __init__(self, stream_interval: float = 0.4) -> None:
        self.stream_interval = stream_interval

    def health(self) -> bool:
        return True

    def _context(self, group_id: str, peg_id: str) -> tuple[str, str]:
        if "social" in group_id or "telegram" in group_id:
            return "social", "telegram"
        if "analyst" in group_id:
            return "analyst", "telegram"
        if "sentiment" in group_id or "comment" in peg_id:
            return "sentiment", "instagram"
        if "price" in group_id or "market" in group_id:
            return "price", "exchange"
        return "other", "web"

    def pull(self, group_id: str, peg_id: str, cursor: str | None, limit: int) -> dict[str, Any]:
        try:
            start = int(cursor or 0)
        except ValueError:
            start = 0
        count = min(max(1, limit), 5)
        rng = random.Random(f"{group_id}:{peg_id}:{start}")
        category, platform = self._context(group_id, peg_id)
        now = datetime.now(timezone.utc)
        records: list[dict[str, Any]] = []
        texts = [
            "خرید و رشد قیمت را انتظار دارم",
            "فروش و ریزش شدید در پیش است",
            "بازار خنثی است و نظری ندارم",
            "صعود قوی با حجم بالا",
            "ریسک نزول و اصلاح قیمت",
        ]
        for offset in range(count):
            ts = now.isoformat()
            if category == "social":
                records.append(
                    {
                        "ts": ts,
                        "platform": platform,
                        "author": f"user_{start + offset}",
                        "text": rng.choice(texts),
                        "likes": rng.randint(0, 500),
                    }
                )
            elif category == "analyst":
                records.append(
                    {
                        "ts": ts,
                        "platform": platform,
                        "analyst": f"analyst_{rng.randint(1, 8)}",
                        "asset": rng.choice(["BTCUSDT", "XAUUSD", "IR_COIN"]),
                        "direction": rng.choice(["up", "down", "flat"]),
                        "text": rng.choice(texts),
                    }
                )
            elif category == "sentiment":
                records.append(
                    {
                        "ts": ts,
                        "platform": platform,
                        "source": f"post_{start + offset}",
                        "text": rng.choice(texts),
                        "language": "fa",
                    }
                )
            elif category == "price":
                records.append(
                    {
                        "ts": ts,
                        "symbol": peg_id,
                        "price": round(1000 + rng.random() * 100, 2),
                        "volume": round(rng.random() * 100, 2),
                    }
                )
            else:
                records.append({"ts": ts, "source": peg_id, "value": rng.random()})
        next_cursor = str(start + count)
        return {"records": records, "next_cursor": next_cursor, "has_more": False}

    def stream(self, group_id: str, peg_id: str, stop_event: threading.Event | None = None) -> Iterator[dict[str, Any]]:
        rng = random.Random(f"stream:{group_id}:{peg_id}")
        defaults = {"BTCUSDT": 61240.0, "XAUUSD": 2482.0, "IR_COIN": 742_000_000.0, "IR_GOLD18": 81_500_000.0}
        price = defaults.get(peg_id, 1000.0)
        volatility = 0.0015 if peg_id not in ("IR_COIN", "IR_GOLD18") else 0.0006
        while stop_event is None or not stop_event.is_set():
            price = max(0.01, price * (1 + rng.gauss(0, volatility)))
            yield {
                "ts": datetime.now(timezone.utc).isoformat(),
                "symbol": peg_id,
                "price": round(price, 6 if price < 10 else 2),
                "volume": round(abs(rng.gauss(10, 4)), 3),
            }
            if stop_event is not None:
                stop_event.wait(self.stream_interval)
            else:
                time.sleep(self.stream_interval)


def build_crawler_client(settings: Settings) -> CrawlerClient | None:
    if settings.crawler_api_url:
        return HttpCrawlerClient(settings.crawler_api_url, settings.crawler_api_key)
    if settings.crawler_simulate:
        return SimulatedCrawlerClient()
    return None
