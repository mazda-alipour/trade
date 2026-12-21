"""Pydantic contracts for crawler data groups, pegs, deliveries and analysis tasks."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.data.schemas import utcnow


class CrawlerMode(str, Enum):
    passive = "passive"
    active = "active"


class GroupCategory(str, Enum):
    social = "social"
    analyst = "analyst"
    sentiment = "sentiment"
    price = "price"
    macro = "macro"
    other = "other"


class AnalysisTaskKind(str, Enum):
    sentiment = "sentiment"
    claim_extraction = "claim_extraction"
    entity_extraction = "entity_extraction"
    aggregation = "aggregation"
    custom = "custom"


class AnalysisTaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    paused = "paused"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class DataGroup(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    name: str
    description: str = ""
    platform: str = ""
    category: GroupCategory = GroupCategory.other
    mode: CrawlerMode = CrawlerMode.passive
    enabled: bool = True
    target: str = ""
    config: dict[str, Any] = Field(default_factory=dict)
    record_count: int = 0
    last_delivery_at: datetime | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class DataPeg(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str
    group_id: str
    name: str
    kind: str = "stream"
    mode: CrawlerMode | None = None
    effective_mode: CrawlerMode | None = None
    enabled: bool = True
    target: str = ""
    cursor: str | None = None
    status: str = "idle"
    record_count: int = 0
    last_delivery_at: datetime | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    @model_validator(mode="after")
    def default_effective_mode(self) -> "DataPeg":
        if self.effective_mode is None and self.mode is not None:
            self.effective_mode = self.mode
        return self


class GroupCreate(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    platform: str = ""
    category: GroupCategory = GroupCategory.other
    mode: CrawlerMode = CrawlerMode.passive
    enabled: bool = True
    target: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = None
    platform: str | None = None
    category: GroupCategory | None = None
    mode: CrawlerMode | None = None
    enabled: bool | None = None
    target: str | None = None
    config: dict[str, Any] | None = None


class PegCreate(BaseModel):
    id: str | None = None
    group_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=120)
    kind: str = "stream"
    mode: CrawlerMode | None = None
    enabled: bool = True
    target: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class PegUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    kind: str | None = None
    mode: CrawlerMode | None = None
    enabled: bool | None = None
    target: str | None = None
    cursor: str | None = None
    config: dict[str, Any] | None = None


class DeliveryRequest(BaseModel):
    group_id: str = Field(min_length=1)
    peg_id: str = Field(min_length=1)
    mode: CrawlerMode | None = None
    cursor: str | None = None
    records: list[dict[str, Any]] = Field(default_factory=list, max_length=10_000)
    meta: dict[str, Any] = Field(default_factory=dict)


class DeliveryResult(BaseModel):
    group_id: str
    peg_id: str
    mode: str
    received: int
    stored: int
    cursor: str | None = None
    snapshot_hash: str


class CrawlerRecord(BaseModel):
    id: int
    group_id: str
    peg_id: str
    mode: str
    ts: str
    payload: dict[str, Any]
    snapshot_hash: str = ""
    ingested_at: str


class AnalysisTask(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    id: str = Field(default_factory=lambda: f"task-{uuid4().hex[:10]}")
    name: str = Field(min_length=1, max_length=160)
    description: str = ""
    kind: AnalysisTaskKind = AnalysisTaskKind.sentiment
    group_id: str | None = None
    peg_id: str | None = None
    dataset_id: str | None = None
    owner_id: int | None = None
    status: AnalysisTaskStatus = AnalysisTaskStatus.queued
    priority: int = Field(default=5, ge=1, le=10)
    total_items: int = Field(default=0, ge=0)
    processed_items: int = Field(default=0, ge=0)
    progress: float = Field(default=0.0, ge=0.0, le=100.0)
    unit: str = "item"
    batch_size: int = Field(default=1000, ge=1, le=5_000_000)
    config: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    updated_at: datetime = Field(default_factory=utcnow)


class TaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = ""
    kind: AnalysisTaskKind = AnalysisTaskKind.sentiment
    group_id: str | None = None
    peg_id: str | None = None
    dataset_id: str | None = None
    owner_id: int | None = None
    priority: int = Field(default=5, ge=1, le=10)
    total_items: int = Field(default=0, ge=0)
    unit: str = "item"
    batch_size: int = Field(default=1000, ge=1, le=5_000_000)
    config: dict[str, Any] = Field(default_factory=dict)


class TaskActionRequest(BaseModel):
    action: str = Field(pattern="^(start|pause|resume|cancel|retry)$")


class TaskEvent(BaseModel):
    id: int
    task_id: str
    ts: str
    status: str
    message: str
    progress: float


class CrawlerStatus(BaseModel):
    configured: bool
    mode: str
    reachable: bool | None = None
    base_url_configured: bool
    groups: int
    pegs: int
    records: int
    active_streams: list[str]
    tasks_total: int
    tasks_running: int
    last_sync_at: str | None = None


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}"


def parse_dt(value: Any, fallback: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return fallback or utcnow()
