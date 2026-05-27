from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal["SEV1", "SEV2", "SEV3", "SEV4"]


class Incident(BaseModel):
    incident_id: str
    source_system: str
    service: str
    region: str
    metric_name: str
    metric_value: float
    threshold: float
    duration_min: int
    payment_volume_per_min: int
    estimated_failed_payments: int
    error_rate_pct: float
    chargeback_spike_pct: float = 0.0
    ticket_context: str = ""
    tags: list[str] = Field(default_factory=list)


class DeterministicDecision(BaseModel):
    severity: Severity
    confidence: float
    route_team: str
    escalation_team: str
    sla_minutes: int
    require_human_approval: bool
    reasons: list[str]
    dedupe_key: str


class AIEnrichment(BaseModel):
    summary: str
    probable_root_causes: list[str]
    escalation_recommendation: str
    operator_message: str
    confidence: float


class AuditRecord(BaseModel):
    incident_id: str
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    deterministic_decision: DeterministicDecision
    ai_enrichment: AIEnrichment
    approved: bool = False
    approved_by: str = "pending"
    notes: str = ""
