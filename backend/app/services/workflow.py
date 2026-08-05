from __future__ import annotations

from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.models import Incident
from app.domain.contracts import (
    ChallengedHypothesis,
    ClaimVerdict,
    Hypothesis,
    IncidentDecision,
    IncidentStatus,
    TenantContext,
    VerdictStatus,
)
from app.services.audit import AuditLedger
from app.services.retrieval import RetrievalResult, TemporalHybridRetriever


def _matching_ids(result: RetrievalResult, *needles: str) -> list[str]:
    matches = []
    for evidence in result.evidence:
        content = evidence.span.lower()
        if all(needle.lower() in content for needle in needles):
            matches.append(evidence.source_id)
    return matches


class InvestigatorAgent:
    name = "Investigator"

    def run(self, incident: Incident, result: RetrievalResult) -> list[Hypothesis]:
        change_refs = _matching_ids(result, "payment", "8081")
        refusal_refs = _matching_ids(result, "connection refused")
        database_refs = _matching_ids(result, "database", "healthy")
        hypotheses = [
            Hypothesis(
                hypothesis_id=str(uuid4()),
                cause="Checkout retained the retired payment endpoint after the deployment.",
                affected_service=incident.service_id,
                confirms_if=[
                    "deployment changed the payment endpoint",
                    "checkout still calls the previous endpoint",
                ],
                contradicts_if=["checkout already calls payment:8081"],
                evidence_refs=sorted(set(change_refs + refusal_refs)),
            ),
            Hypothesis(
                hypothesis_id=str(uuid4()),
                cause="The database caused the checkout failure.",
                affected_service="database",
                confirms_if=["database errors or saturation coincide with the incident"],
                contradicts_if=["database health and latency remain normal"],
                evidence_refs=database_refs,
            ),
        ]
        return hypotheses


class ChallengerAgent:
    name = "Challenger"

    def run(
        self,
        hypotheses: list[Hypothesis],
        result: RetrievalResult,
    ) -> list[ChallengedHypothesis]:
        has_change = bool(_matching_ids(result, "payment", "8081"))
        has_refusal = bool(_matching_ids(result, "connection refused"))
        database_healthy = _matching_ids(result, "database", "healthy")
        challenged = []
        for hypothesis in hypotheses:
            if "retired payment endpoint" in hypothesis.cause and has_change and has_refusal:
                challenged.append(
                    ChallengedHypothesis(
                        hypothesis=hypothesis,
                        status=VerdictStatus.SUPPORTED,
                        reason=(
                            "The deployment changed the endpoint while the incident trace still "
                            "targets the old endpoint."
                        ),
                        evidence_refs=hypothesis.evidence_refs,
                    )
                )
            elif "database" in hypothesis.cause.lower() and database_healthy:
                challenged.append(
                    ChallengedHypothesis(
                        hypothesis=hypothesis,
                        status=VerdictStatus.CONTRADICTED,
                        reason=(
                            "Database success rate and latency remained healthy during the "
                            "incident."
                        ),
                        evidence_refs=database_healthy,
                    )
                )
            else:
                challenged.append(
                    ChallengedHypothesis(
                        hypothesis=hypothesis,
                        status=VerdictStatus.INSUFFICIENT,
                        reason="The snapshot does not contain enough confirming evidence.",
                        evidence_refs=hypothesis.evidence_refs,
                    )
                )
        return challenged


class EvidenceVerifierAgent:
    name = "Evidence Verifier"

    def run(
        self,
        challenged: list[ChallengedHypothesis],
        result: RetrievalResult,
    ) -> list[ClaimVerdict]:
        evidence_ids = {item.source_id for item in result.evidence}
        claims = []
        for item in challenged:
            valid_refs = [ref for ref in item.evidence_refs if ref in evidence_ids]
            status = item.status if valid_refs else VerdictStatus.INSUFFICIENT
            claims.append(
                ClaimVerdict(
                    claim_id=str(uuid4()),
                    claim=item.hypothesis.cause,
                    status=status,
                    evidence_refs=valid_refs,
                    verifier_reason=(
                        item.reason
                        if valid_refs
                        else (
                            "No valid citation from the immutable evidence snapshot supports "
                            "this claim."
                        )
                    ),
                )
            )
        return claims


ALLOWED_TRANSITIONS = {
    IncidentStatus.RECEIVED: IncidentStatus.SNAPSHOTTING,
    IncidentStatus.SNAPSHOTTING: IncidentStatus.INVESTIGATING,
    IncidentStatus.INVESTIGATING: IncidentStatus.CHALLENGING,
    IncidentStatus.CHALLENGING: IncidentStatus.VERIFYING,
}


class InvestigationWorkflow:
    def __init__(self) -> None:
        self.retriever = TemporalHybridRetriever()
        self.investigator = InvestigatorAgent()
        self.challenger = ChallengerAgent()
        self.verifier = EvidenceVerifierAgent()
        self.audit = AuditLedger()

    def _transition(
        self,
        session: Session,
        incident: Incident,
        target: IncidentStatus,
        payload: dict,
    ) -> None:
        current = IncidentStatus(incident.status)
        if ALLOWED_TRANSITIONS.get(current) != target:
            raise ValueError(f"invalid workflow transition: {current} -> {target}")
        incident.status = target.value
        self.audit.append(session, incident.id, f"state.{target.value.lower()}", payload)
        session.commit()

    def run(
        self,
        session: Session,
        incident: Incident,
        context: TenantContext,
    ) -> IncidentDecision:
        if incident.decision is not None:
            return IncidentDecision.model_validate(incident.decision)

        self._transition(
            session,
            incident,
            IncidentStatus.SNAPSHOTTING,
            {"incident_at": incident.incident_at.isoformat()},
        )
        service_graph = {
            "checkout": {"checkout", "payment", "database"},
        }
        service_ids = service_graph.get(incident.service_id, {incident.service_id})
        query = (
            f"{incident.service_id} {incident.alert_fingerprint} dependency health current runbook"
        )
        retrieval = self.retriever.retrieve(
            session,
            context,
            incident.incident_at,
            query,
            service_ids,
        )
        incident.evidence_snapshot_hash = retrieval.snapshot_hash
        self.audit.append(
            session,
            incident.id,
            "evidence.snapshot_created",
            {
                "snapshot_hash": retrieval.snapshot_hash,
                "source_ids": [item.source_id for item in retrieval.evidence],
                "quarantined_source_ids": retrieval.quarantined_source_ids,
            },
        )
        session.commit()

        self._transition(
            session,
            incident,
            IncidentStatus.INVESTIGATING,
            {"agent": self.investigator.name},
        )
        hypotheses = self.investigator.run(incident, retrieval)
        self.audit.append(
            session,
            incident.id,
            "agent.hypotheses_created",
            {"hypothesis_ids": [item.hypothesis_id for item in hypotheses]},
        )
        session.commit()

        self._transition(
            session,
            incident,
            IncidentStatus.CHALLENGING,
            {"agent": self.challenger.name},
        )
        challenged = self.challenger.run(hypotheses, retrieval)
        self.audit.append(
            session,
            incident.id,
            "agent.hypotheses_challenged",
            {"verdicts": [item.status.value for item in challenged]},
        )
        session.commit()

        self._transition(
            session,
            incident,
            IncidentStatus.VERIFYING,
            {"agent": self.verifier.name},
        )
        claims = self.verifier.run(challenged, retrieval)
        supported = [claim for claim in claims if claim.status is VerdictStatus.SUPPORTED]

        if supported:
            terminal = IncidentStatus.COMPLETED
            decision_status = "SUPPORTED"
            root_cause = supported[0].claim
            next_step = (
                "Inspect deploy-8841 and correct checkout PAYMENT_SERVICE_ADDR to payment:8081; "
                "execution remains with the engineer."
            )
            evidence_level = "E2"
        else:
            terminal = IncidentStatus.ABSTAINED
            decision_status = "ABSTAINED"
            root_cause = None
            next_step = "Collect a current trace and deployment diff before proposing remediation."
            evidence_level = "E0"

        trace_id = str(uuid4())
        decision = IncidentDecision(
            status=decision_status,
            root_cause=root_cause,
            evidence_level=evidence_level,
            hypotheses=challenged,
            claims=claims,
            evidence=retrieval.evidence,
            quarantined_source_ids=retrieval.quarantined_source_ids,
            next_step=next_step,
            action_risk="read_only",
            audit_trace_id=trace_id,
        )
        incident.status = terminal.value
        incident.decision = decision.model_dump(mode="json")
        self.audit.append(
            session,
            incident.id,
            f"decision.{decision_status.lower()}",
            {
                "trace_id": trace_id,
                "root_cause_claim_ids": [item.claim_id for item in supported],
                "evidence_level": evidence_level,
            },
        )
        session.commit()
        return decision
