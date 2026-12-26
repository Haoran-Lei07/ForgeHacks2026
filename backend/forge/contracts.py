import re
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    model_validator,
)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Batch(Strict):
    domains: list[Annotated[str, Field(max_length=512)]] = Field(
        min_length=1, max_length=100
    )
    origin: Literal["manual", "csv", "discovery"]


class Feedback(Strict):
    status: Literal["resolved", "not_relevant"]


class Incident(Strict):
    id: UUID
    revision: int = Field(ge=1, strict=True)
    kind: Literal["breach"]
    title: str
    occurred_on: date
    published_at: datetime
    data_classes: list[str]


class Service(Strict):
    id: UUID
    name: str
    domain: str


class Match(Strict):
    decision: Literal["confirmed"]
    method: Literal["exact_domain", "verified_alias"]
    reason_code: str
    evidence_ids: list[UUID]


class Evidence(Strict):
    id: UUID
    source: Literal["demo_fixture", "hibp"]
    url: HttpUrl
    excerpt: str
    retrieved_at: datetime


class Envelope(Strict):
    schema_version: Literal["1.0"]
    job_id: UUID
    personal_exposure: Literal["unknown"]


class Job(Envelope):
    incident: Incident
    service: Service
    match: Match
    evidence: list[Evidence] = Field(min_length=1)
    scope: Literal["service_only"]
    demo: bool


Line = Annotated[str, StringConstraints(min_length=1, max_length=500)]


class Claim(Strict):
    text: Line
    evidence_ids: list[UUID] = Field(min_length=1, max_length=10)


class Report(Envelope):
    revision: int = Field(ge=1, strict=True)
    status: Literal["verified", "unclear", "rejected"]
    severity: Literal["unknown", "low", "medium", "high", "critical"]
    confidence: Literal["limited", "moderate", "high"]
    claims: list[Claim] = Field(max_length=12)
    actions: list[Line] = Field(max_length=10)
    notification_title: Line = Field(max_length=140)

    @model_validator(mode="after")
    def safe(self):
        if self.status == "verified" and not self.claims:
            raise ValueError("missing_claim")
        for line in [
            self.notification_title,
            *self.actions,
            *(x.text for x in self.claims),
        ]:
            if re.search(
                r"https?://|www\.|[<>]|\u4f60.{0,20}(\u5df2.{0,6}(\u6cc4\u9732|\u6cc4\u6f0f|\u53d7\u635f|\u88ab\u76d7|\u66b4\u9732|\u5165\u4fb5)|\u906d\u5230\u5165\u4fb5)|your.{0,35}(breached|exposed|leaked|compromised|stolen)|you (have been|were|are) (affected|hacked|breached)",
                line,
                re.IGNORECASE,
            ):
                raise ValueError("unsafe_text")
        return self


Coverage = Literal["mapped", "exact_only"]


class Health(Strict):
    source_health: Literal["ok", "failed", "partial", "stale", "unavailable"]
    last_success_at: datetime | None


class Watch(Strict):
    id: UUID
    domain: str
    coverage: Coverage
    created_at: datetime


class Decision(Strict):
    watch_id: UUID
    title: str
    revision: int
    state: str
    method: str
    reason: str
    quote: str | None
    source: str
    engine: str | None
    error: str | None
    feedback: str | None
    detected: datetime
    matched: datetime
    reviewed: datetime | None
    bulletin_id: str | None
    reviewer: str | None
    queued: datetime | None
    started: datetime | None
    finished: datetime | None
    delivered: datetime | None


class Monitoring(Strict):
    engine: str
    classifier: str
    scheduler: str
    risk: str
    last_beat: datetime | None
    decisions: list[Decision]
    truncated: bool
    pending: int
    held: int
    failed: int


class WatchList(Health):
    monitoring: Monitoring
    items: list[Watch]


class Item(Strict):
    id: UUID
    domain: str
    coverage: Coverage
    result: Literal["added", "existing"]


class Rejection(Strict):
    index: int
    code: Literal["invalid_domain"]


class BatchResult(Strict):
    items: list[Item]
    rejected: list[Rejection]
    check_id: UUID | None
    status: Literal["done", "queued"]


class Check(Health):
    id: UUID
    status: Literal["queued", "running", "done", "failed", "partial"]
    matched_count: int
    pending_reports: int
    held_reports: int
    failed_reports: int


class Alert(Strict):
    engine: str
    id: UUID
    watch_id: UUID
    created_at: datetime
    status: Literal["unread", "resolved", "not_relevant"]
    report: Report
    sources: list[Evidence]
    service: Service
    incident: Incident
    demo: bool


class Inbox(Strict):
    items: list[Alert]
    next_cursor: UUID | None


class FeedbackResult(Feedback):
    id: UUID


class Failure(Strict):
    job_id: UUID
    error_code: Literal[
        "configuration_error",
        "provider_busy",
        "model_error",
        "interrupted",
        "daily_limit",
    ]


class Receipt(Strict):
    job_id: UUID
    accepted: bool
