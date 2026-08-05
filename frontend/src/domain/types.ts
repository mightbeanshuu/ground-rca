export type IncidentStatus =
  | "RECEIVED"
  | "SNAPSHOTTING"
  | "INVESTIGATING"
  | "CHALLENGING"
  | "VERIFYING"
  | "COMPLETED"
  | "ABSTAINED"
  | "DEGRADED";

export type VerdictStatus = "SUPPORTED" | "CONTRADICTED" | "INSUFFICIENT";

export interface EvidenceRef {
  source_id: string;
  source_type: "trace" | "metric" | "log" | "runbook" | "change" | "incident";
  service_id: string;
  version: string;
  valid_from: string;
  valid_to: string | null;
  span: string;
  checksum: string;
  lexical_score: number;
  vector_score: number;
  fused_score: number;
}

export interface Hypothesis {
  hypothesis_id: string;
  cause: string;
  affected_service: string;
  confirms_if: string[];
  contradicts_if: string[];
  evidence_refs: string[];
}

export interface ChallengedHypothesis {
  hypothesis: Hypothesis;
  status: VerdictStatus;
  reason: string;
  evidence_refs: string[];
}

export interface ClaimVerdict {
  claim_id: string;
  claim: string;
  status: VerdictStatus;
  evidence_refs: string[];
  verifier_reason: string;
}

export interface IncidentDecision {
  status: "SUPPORTED" | "ABSTAINED" | "DEGRADED" | "HUMAN_REVIEW";
  root_cause: string | null;
  evidence_level: "E0" | "E1" | "E2" | "E3";
  hypotheses: ChallengedHypothesis[];
  claims: ClaimVerdict[];
  evidence: EvidenceRef[];
  quarantined_source_ids: string[];
  next_step: string | null;
  action_risk: "none" | "read_only" | "high_impact";
  audit_trace_id: string;
}

export interface Incident {
  id: string;
  service_id: string;
  incident_at: string;
  alert_fingerprint: string;
  severity: "low" | "medium" | "high" | "critical";
  status: IncidentStatus;
  evidence_snapshot_hash: string | null;
  decision: IncidentDecision | null;
  created_at: string;
  updated_at: string;
}

export interface AuditEvent {
  sequence: number;
  event_type: string;
  payload: Record<string, unknown>;
  previous_hash: string;
  event_hash: string;
  created_at: string;
}

export interface DemoInvestigation {
  deployment_mode: "stateless_public_demo";
  persistence_warning: string;
  incident: Incident;
  audit: {
    incident_id: string;
    chain_valid: boolean;
    events: AuditEvent[];
  };
}

export interface TimedInvestigation {
  payload: DemoInvestigation;
  roundTripMs: number;
  observedAtUtc: string;
}

export type CapabilityStatus =
  | "verified"
  | "measured"
  | "partial"
  | "planned"
  | "not-configured"
  | "not-selected";

export interface Capability {
  name: string;
  status: CapabilityStatus;
  evidence: string;
  group: string;
  tier: "deep" | "working" | "awareness";
  href?: string;
}
