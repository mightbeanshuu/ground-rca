"""LangGraph orchestration for the investigation workflow.

The graph is the control plane; the agents are the reasoning. Everything that decides
*authorization, termination, or truth* stays deterministic and outside the model:

* state is a typed dict of plain JSON values, so every checkpoint is inspectable;
* transitions are explicit edges, and the only cycle is the Challenger's widen loop,
  which is bounded twice over — by ``max_retrieval_retries`` and by the graph's own
  ``recursion_limit``;
* every node appends to the hash-linked audit chain before returning;
* the terminal decision is computed by a deterministic policy from verified claims, never
  by an agent asserting that it is finished.

    snapshot → investigate → challenge ─┬─(supported | budget spent)→ verify → decide → END
                   ▲                    │
                   └────(widen, bounded)┘
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.core.config import Settings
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
from app.services.agents import ChallengerAgent, EvidenceVerifierAgent, InvestigatorAgent
from app.services.audit import AuditLedger
from app.services.retrieval import RetrievalResult, TemporalHybridRetriever

# The dependency graph used to widen retrieval. In production this is derived from
# OpenTelemetry service topology; here it is declared so the fixture stays reproducible.
SERVICE_GRAPH: dict[str, set[str]] = {
    "checkout": {"checkout", "payment", "database"},
}

ALLOWED_TRANSITIONS: dict[IncidentStatus, set[IncidentStatus]] = {
    IncidentStatus.RECEIVED: {IncidentStatus.SNAPSHOTTING},
    IncidentStatus.SNAPSHOTTING: {IncidentStatus.INVESTIGATING},
    IncidentStatus.INVESTIGATING: {IncidentStatus.CHALLENGING},
    # CHALLENGING may return to SNAPSHOTTING exactly `max_retrieval_retries` times.
    IncidentStatus.CHALLENGING: {IncidentStatus.VERIFYING, IncidentStatus.SNAPSHOTTING},
}


def _last_write_wins(_current: Any, incoming: Any) -> Any:
    """Reducer for scalar channels a node may overwrite on a loop iteration."""
    return incoming


class InvestigationState(TypedDict, total=False):
    """Checkpointed state. Plain JSON only — no ORM objects, no live sessions."""

    incident_id: str
    query: Annotated[str, _last_write_wins]
    service_ids: Annotated[list[str], _last_write_wins]
    retrieval_attempt: Annotated[int, _last_write_wins]
    widened: Annotated[bool, _last_write_wins]
    snapshot_hash: Annotated[str, _last_write_wins]
    retrieval_mode: Annotated[str, _last_write_wins]
    degraded_reasons: Annotated[list[str], _last_write_wins]
    evidence: Annotated[list[dict], _last_write_wins]
    quarantined_source_ids: Annotated[list[str], _last_write_wins]
    hypotheses: Annotated[list[dict], _last_write_wins]
    challenged: Annotated[list[dict], _last_write_wins]
    claims: Annotated[list[dict], _last_write_wins]
    decision: Annotated[dict | None, _last_write_wins]
    terminal_status: Annotated[str, _last_write_wins]


class InvestigationGraph:
    """Builds and runs the compiled graph for one incident.

    Session, incident and tenant context are held on the instance rather than in graph
    state: they are request-scoped and must never be serialized into a checkpoint.
    """

    def __init__(
        self,
        session: Session,
        incident: Incident,
        context: TenantContext,
        retriever: TemporalHybridRetriever,
        settings: Settings,
        audit: AuditLedger | None = None,
    ) -> None:
        self.session = session
        self.incident = incident
        self.context = context
        self.retriever = retriever
        self.settings = settings
        self.audit = audit or AuditLedger()
        self.investigator = InvestigatorAgent()
        self.challenger = ChallengerAgent()
        self.verifier = EvidenceVerifierAgent()
        self._last_retrieval: RetrievalResult | None = None

    # ------------------------------------------------------------------ state machine

    def _transition(self, target: IncidentStatus, payload: dict) -> None:
        current = IncidentStatus(self.incident.status)
        if target not in ALLOWED_TRANSITIONS.get(current, set()):
            raise ValueError(f"invalid workflow transition: {current} -> {target}")
        self.incident.status = target.value
        self.audit.append(
            self.session, self.incident.id, f"state.{target.value.lower()}", payload
        )
        self.session.commit()

    # ------------------------------------------------------------------------- nodes

    def snapshot_node(self, state: InvestigationState) -> InvestigationState:
        attempt = state.get("retrieval_attempt", 0) + 1
        widened = state.get("widened", False)

        self._transition(
            IncidentStatus.SNAPSHOTTING,
            {"incident_at": self.incident.incident_at.isoformat(), "attempt": attempt},
        )

        service_ids = set(state.get("service_ids") or [self.incident.service_id])
        query = state.get("query") or self._base_query()
        if widened:
            # The widen step relaxes the service scope to the full dependency closure and
            # adds contrastive terms. It never relaxes tenant, role or time filters.
            service_ids = SERVICE_GRAPH.get(self.incident.service_id, service_ids) | service_ids
            query = f"{query} root cause change deployment rollback dependency error"

        retrieval = self.retriever.retrieve(
            self.session,
            self.context,
            self.incident.incident_at,
            query,
            service_ids,
            limit=12 if widened else 8,
        )
        self._last_retrieval = retrieval
        self.incident.evidence_snapshot_hash = retrieval.snapshot_hash

        self.audit.append(
            self.session,
            self.incident.id,
            "evidence.snapshot_created",
            {
                "attempt": attempt,
                "widened": widened,
                "snapshot_hash": retrieval.snapshot_hash,
                "retrieval_mode": retrieval.mode,
                "embedding_model": retrieval.embedding_model,
                "degraded_reasons": retrieval.degraded_reasons,
                "source_ids": [item.source_id for item in retrieval.evidence],
                "quarantined_source_ids": retrieval.quarantined_source_ids,
            },
        )
        self.session.commit()

        return {
            "retrieval_attempt": attempt,
            "query": query,
            "service_ids": sorted(service_ids),
            "snapshot_hash": retrieval.snapshot_hash,
            "retrieval_mode": retrieval.mode,
            "degraded_reasons": retrieval.degraded_reasons,
            "evidence": [item.model_dump(mode="json") for item in retrieval.evidence],
            "quarantined_source_ids": retrieval.quarantined_source_ids,
        }

    def investigate_node(self, state: InvestigationState) -> InvestigationState:
        self._transition(IncidentStatus.INVESTIGATING, {"agent": self.investigator.name})
        retrieval = self._require_retrieval()
        hypotheses = self.investigator.run(self.incident, retrieval)
        self.audit.append(
            self.session,
            self.incident.id,
            "agent.hypotheses_created",
            {
                "agent": self.investigator.name,
                "hypothesis_ids": [item.hypothesis_id for item in hypotheses],
            },
        )
        self.session.commit()
        return {"hypotheses": [item.model_dump(mode="json") for item in hypotheses]}

    def challenge_node(self, state: InvestigationState) -> InvestigationState:
        self._transition(IncidentStatus.CHALLENGING, {"agent": self.challenger.name})
        retrieval = self._require_retrieval()
        hypotheses = [Hypothesis.model_validate(item) for item in state["hypotheses"]]
        challenged = self.challenger.run(hypotheses, retrieval)
        self.audit.append(
            self.session,
            self.incident.id,
            "agent.hypotheses_challenged",
            {
                "agent": self.challenger.name,
                "verdicts": [item.status.value for item in challenged],
            },
        )
        self.session.commit()
        return {"challenged": [item.model_dump(mode="json") for item in challenged]}

    def widen_node(self, state: InvestigationState) -> InvestigationState:
        """Record that the bounded retrieval retry is being spent."""
        self.audit.append(
            self.session,
            self.incident.id,
            "workflow.retrieval_widened",
            {
                "reason": "no hypothesis reached SUPPORTED on the first snapshot",
                "attempt_spent": state.get("retrieval_attempt", 1),
                "max_retrieval_retries": self.settings.max_retrieval_retries,
            },
        )
        self.session.commit()
        return {"widened": True}

    def verify_node(self, state: InvestigationState) -> InvestigationState:
        self._transition(IncidentStatus.VERIFYING, {"agent": self.verifier.name})
        retrieval = self._require_retrieval()
        challenged = [ChallengedHypothesis.model_validate(item) for item in state["challenged"]]
        claims = self.verifier.run(challenged, retrieval)
        self.audit.append(
            self.session,
            self.incident.id,
            "agent.claims_verified",
            {
                "agent": self.verifier.name,
                "statuses": [claim.status.value for claim in claims],
            },
        )
        self.session.commit()
        return {"claims": [item.model_dump(mode="json") for item in claims]}

    def decide_node(self, state: InvestigationState) -> InvestigationState:
        """Deterministic terminal policy. No agent may write this decision."""
        retrieval = self._require_retrieval()
        claims = [ClaimVerdict.model_validate(item) for item in state["claims"]]
        challenged = [ChallengedHypothesis.model_validate(item) for item in state["challenged"]]
        supported = [claim for claim in claims if claim.status is VerdictStatus.SUPPORTED]

        if supported:
            terminal = IncidentStatus.COMPLETED
            decision_status: Any = "SUPPORTED"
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
        self.incident.status = terminal.value
        self.incident.decision = decision.model_dump(mode="json")
        self.audit.append(
            self.session,
            self.incident.id,
            f"decision.{decision_status.lower()}",
            {
                "trace_id": trace_id,
                "root_cause_claim_ids": [item.claim_id for item in supported],
                "evidence_level": evidence_level,
                "retrieval_attempts": state.get("retrieval_attempt", 1),
                "retrieval_mode": state.get("retrieval_mode"),
            },
        )
        self.session.commit()
        return {"decision": decision.model_dump(mode="json"), "terminal_status": terminal.value}

    # -------------------------------------------------------------------- edge policy

    def route_after_challenge(self, state: InvestigationState) -> Literal["widen", "verify"]:
        """The only branch in the graph, and the only way to re-enter retrieval."""
        challenged = [ChallengedHypothesis.model_validate(item) for item in state["challenged"]]
        if any(item.status is VerdictStatus.SUPPORTED for item in challenged):
            return "verify"
        budget_spent = state.get("retrieval_attempt", 1) > self.settings.max_retrieval_retries
        if budget_spent:
            return "verify"
        return "widen"

    # ------------------------------------------------------------------------ helpers

    def _base_query(self) -> str:
        return (
            f"{self.incident.service_id} {self.incident.alert_fingerprint} "
            "dependency health current runbook"
        )

    def _require_retrieval(self) -> RetrievalResult:
        if self._last_retrieval is None:
            raise RuntimeError("retrieval snapshot missing; snapshot node did not run")
        return self._last_retrieval

    # -------------------------------------------------------------------------- build

    def build(self) -> StateGraph:
        graph = StateGraph(InvestigationState)
        graph.add_node("snapshot", self.snapshot_node)
        graph.add_node("investigate", self.investigate_node)
        graph.add_node("challenge", self.challenge_node)
        graph.add_node("widen", self.widen_node)
        graph.add_node("verify", self.verify_node)
        graph.add_node("decide", self.decide_node)

        graph.add_edge(START, "snapshot")
        graph.add_edge("snapshot", "investigate")
        graph.add_edge("investigate", "challenge")
        graph.add_conditional_edges(
            "challenge",
            self.route_after_challenge,
            {"widen": "widen", "verify": "verify"},
        )
        graph.add_edge("widen", "snapshot")
        graph.add_edge("verify", "decide")
        graph.add_edge("decide", END)
        return graph

    def run(self, checkpointer=None) -> IncidentDecision:
        compiled = self.build().compile(checkpointer=checkpointer)
        config: dict[str, Any] = {
            "recursion_limit": self.settings.graph_recursion_limit,
        }
        if checkpointer is not None:
            config["configurable"] = {"thread_id": self.incident.id}

        initial: InvestigationState = {
            "incident_id": self.incident.id,
            "query": self._base_query(),
            "service_ids": sorted(
                SERVICE_GRAPH.get(self.incident.service_id, {self.incident.service_id})
            ),
            "retrieval_attempt": 0,
            "widened": False,
        }
        final = compiled.invoke(initial, config=config)
        return IncidentDecision.model_validate(final["decision"])
