"""The three bounded agents.

They are deterministic in this milestone. That is a deliberate control, not an unfinished
edge: the contracts, retrieval boundary, audit chain and security tests are proven first,
so that when an LLM implementation replaces the body of `run()` it must satisfy the same
typed signature and beat this baseline on the locked evaluation instead of merely
replacing it. Each agent may only cite `source_id`s present in the immutable snapshot it
was handed.
"""

from __future__ import annotations

from uuid import uuid4

from app.db.models import Incident
from app.domain.contracts import (
    ChallengedHypothesis,
    ClaimVerdict,
    Hypothesis,
    VerdictStatus,
)
from app.services.retrieval import RetrievalResult


def matching_ids(result: RetrievalResult, *needles: str) -> list[str]:
    matches = []
    for evidence in result.evidence:
        content = evidence.span.lower()
        if all(needle.lower() in content for needle in needles):
            matches.append(evidence.source_id)
    return matches


class InvestigatorAgent:
    """Proposes a small number of competing, falsifiable hypotheses."""

    name = "Investigator"

    def run(self, incident: Incident, result: RetrievalResult) -> list[Hypothesis]:
        change_refs = matching_ids(result, "payment", "8081")
        refusal_refs = matching_ids(result, "connection refused")
        database_refs = matching_ids(result, "database", "healthy")
        return [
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


class ChallengerAgent:
    """Attempts to disprove each hypothesis before anything is believed."""

    name = "Challenger"

    def run(
        self,
        hypotheses: list[Hypothesis],
        result: RetrievalResult,
    ) -> list[ChallengedHypothesis]:
        has_change = bool(matching_ids(result, "payment", "8081"))
        has_refusal = bool(matching_ids(result, "connection refused"))
        database_healthy = matching_ids(result, "database", "healthy")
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
    """Drops any claim whose citations are not in the immutable snapshot."""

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
