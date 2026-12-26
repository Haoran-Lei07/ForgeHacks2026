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
    excerpt: Annotated[str, StringConstraints(strip_whitespace=False, min_length=1)]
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
    model_config = ConfigDict(json_schema_extra={
        "if": {"properties": {"status": {"const": "verified"}}},
        "then": {"properties": {"claims": {"minItems": 1}}},
    })
    revision: int = Field(ge=1, strict=True)
    status: Literal["verified", "unclear", "rejected"]
    severity: Literal["unknown", "low", "medium", "high", "critical"]
    confidence: Literal["limited", "moderate", "high"]
    claims: list[Claim] = Field(max_length=12)
    actions: list[Line] = Field(max_length=10)
    notification_title: str = Field(min_length=1, max_length=140)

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


class PublishedSource(Evidence):
    source: Literal["demo_fixture", "hibp", "vendor"]


class SourceV2(PublishedSource):
    original_length: int = Field(ge=1, strict=True)
    origin_id: str = Field(min_length=1, max_length=180)


class JobV2(Job):
    schema_version: Literal["2.0"]
    evidence: list[SourceV2] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def consistent(self):
        ids = [e.id for e in self.evidence]
        if len(set(ids)) != len(ids) or ids != self.match.evidence_ids:
            raise ValueError("inconsistent_sources")
        if any(not e.excerpt or len(e.excerpt) != min(1500, e.original_length) for e in self.evidence):
            raise ValueError("invalid_length")
        return self


class Citation(Strict):
    offset_unit: Literal["unicode_code_point"]
    claim_index: int = Field(ge=0, le=11, strict=True)
    field: str = Field(pattern=r"^[a-z0-9_]{1,80}$")
    verdict: Literal["exposed"]
    source_id: UUID
    passage: int = Field(ge=1, strict=True)
    start: int = Field(ge=0, strict=True)
    end: int = Field(ge=1, strict=True)
    form: str = Field(pattern=r"^[a-z0-9_]{1,64}$")


class StepPlan(Strict):
    id: str = Field(pattern=r"^[a-z0-9_]{1,80}$")
    priority: Line
    title: Line
    reason: Line
    steps: list[Line] = Field(min_length=1, max_length=12)
    done_when: Line
    remaining_risk: Line


ReviewCode = Literal[
    "scope_excluded", "source_limit", "possible_truncation", "coverage",
    "ambiguous_repeat", "assessment_review", "individual_impact_unknown",
    "field_review", "catalog_review", "citation_review", "context_review",
    "wire_review", "guidance_review", "conflicting_sources", "unverified_origin",
]


class ReportV2(Report):
    schema_version: Literal["2.0"]
    status: Literal["verified", "partial", "unclear", "rejected"]
    review_reason: ReviewCode | None
    citations: list[Citation] = Field(max_length=48)
    plan: list[StepPlan] = Field(max_length=10)
    scope_notes: list[Line] = Field(max_length=6)

    @model_validator(mode="after")
    def consistent(self):
        if self.status == "partial" and (
            not self.claims or not self.plan or not self.scope_notes or self.confidence != "limited"
            or self.notification_title != "Partially verified service notice"
        ):
            raise ValueError("invalid_partial")
        if self.status not in ("verified", "partial"):
            if (not self.review_reason or self.claims or self.actions or self.citations
                    or self.plan or self.scope_notes or self.severity != "unknown"
                    or self.confidence != "limited"):
                raise ValueError("invalid_hold")
            return self
        if self.review_reason or self.severity == "unknown" or len(self.actions) != len(self.plan):
            raise ValueError("invalid_projection")
        if len({item.id for item in self.plan}) != len(self.plan):
            raise ValueError("duplicate_action")
        for line in [*self.scope_notes, *(text for p in self.plan for text in
                     (p.priority, p.title, p.reason, *p.steps, p.done_when, p.remaining_risk))]:
            if re.search(r"https?://|www\.|[<>]|your.{0,35}(breached|exposed|leaked|compromised|stolen)|"
                         r"you (have been|were|are) (affected|hacked|breached)", line, re.I):
                raise ValueError("unsafe_plan")
        if {c.claim_index for c in self.citations} != set(range(len(self.claims))):
            raise ValueError("missing_citations")
        for i, claim in enumerate(self.claims):
            if {c.source_id for c in self.citations if c.claim_index == i} != set(claim.evidence_ids):
                raise ValueError("citation_mismatch")
        return self


def parse_job(data):
    return (JobV2 if data.get("schema_version") == "2.0" else Job).model_validate(data)


def parse_report(data):
    return (ReportV2 if data.get("schema_version") == "2.0" else Report).model_validate(data)


class CheckReceipt(Strict):
    check_id: UUID
    watch_count: int


class Minimum(Strict):
    minimum: Literal["off", "medium", "high", "critical"]


class Preferences(Minimum):
    available: bool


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
    review_reason: ReviewCode | None = None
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


class AdvisoryFeed(Strict):
    source: str
    state: str
    success_at: datetime | None
    title: str | None
    url: HttpUrl | None


class Monitoring(Strict):
    advisories: list[AdvisoryFeed] = Field(default_factory=list)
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
    report: ReportV2 | Report
    sources: list[PublishedSource]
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
