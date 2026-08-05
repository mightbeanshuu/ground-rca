from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentStatus(StrEnum):
    RECEIVED = "RECEIVED"
    SNAPSHOTTING = "SNAPSHOTTING"
    INVESTIGATING = "INVESTIGATING"
    CHALLENGING = "CHALLENGING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    ABSTAINED = "ABSTAINED"
    DEGRADED = "DEGRADED"


class VerdictStatus(StrEnum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    INSUFFICIENT = "INSUFFICIENT"


class TenantContext(BaseModel):
    tenant_id: str = Field(min_length=2, max_length=64)
    role: str = Field(min_length=2, max_length=64)


class IncidentCreate(BaseModel):
    service_id: str = Field(min_length=2, max_length=64)
    incident_at: datetime
    alert_fingerprint: str = Field(min_length=8, max_length=500)
    severity: Severity


class EvidenceRef(BaseModel):
    source_id: str
    source_type: Literal["trace", "metric", "log", "runbook", "change", "incident"]
    service_id: str
    version: str
    valid_from: datetime
    valid_to: datetime | None
    span: str
    checksum: str
    lexical_score: float
    vector_score: float
    fused_score: float


class Hypothesis(BaseModel):
    hypothesis_id: str
    cause: str
    affected_service: str
    confirms_if: list[str]
    contradicts_if: list[str]
    evidence_refs: list[str]


class ChallengedHypothesis(BaseModel):
    hypothesis: Hypothesis
    status: VerdictStatus
    reason: str
    evidence_refs: list[str]


class ClaimVerdict(BaseModel):
    claim_id: str
    claim: str
    status: VerdictStatus
    evidence_refs: list[str]
    verifier_reason: str


class IncidentDecision(BaseModel):
    status: Literal["SUPPORTED", "ABSTAINED", "DEGRADED", "HUMAN_REVIEW"]
    root_cause: str | None
    evidence_level: Literal["E0", "E1", "E2", "E3"]
    hypotheses: list[ChallengedHypothesis]
    claims: list[ClaimVerdict]
    evidence: list[EvidenceRef]
    quarantined_source_ids: list[str]
    next_step: str | None
    action_risk: Literal["none", "read_only", "high_impact"]
    audit_trace_id: str


class IncidentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    service_id: str
    incident_at: datetime
    alert_fingerprint: str
    severity: Severity
    status: IncidentStatus
    evidence_snapshot_hash: str | None
    decision: IncidentDecision | None
    created_at: datetime
    updated_at: datetime


class AuditEventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sequence: int
    event_type: str
    payload: dict
    previous_hash: str
    event_hash: str
    created_at: datetime


class AuditTrailView(BaseModel):
    incident_id: str
    chain_valid: bool
    events: list[AuditEventView]


class DemoInvestigationView(BaseModel):
    deployment_mode: Literal["stateless_public_demo"]
    persistence_warning: str
    incident: IncidentView
    audit: AuditTrailView
