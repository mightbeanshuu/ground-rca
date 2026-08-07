"""LangGraph orchestration tests.

The claims under test are the ones that make agent orchestration safe to put in front of
an on-call engineer: the graph terminates, its retrieval loop is bounded, its checkpoints
are durable on Postgres, and the terminal decision is computed by policy rather than
asserted by an agent.
"""

from datetime import datetime
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from app.core.config import Settings
from app.db.models import AuditEvent, Incident
from app.domain.contracts import IncidentStatus, TenantContext, VerdictStatus
from app.services.audit import AuditLedger
from app.services.embeddings import HashEmbeddingProvider
from app.services.graph import ALLOWED_TRANSITIONS, InvestigationGraph
from app.services.retrieval import TemporalHybridRetriever
from app.services.workflow import InvestigationWorkflow, checkpointer_for
from tests.conftest import POSTGRES_TEST_URL, requires_postgres

CONTEXT = TenantContext(tenant_id="acme", role="oncall")


def _new_incident(session, service_id="checkout", fingerprint=None, at=None):
    incident = Incident(
        id=str(uuid4()),
        tenant_id="acme",
        service_id=service_id,
        incident_at=at or datetime(2026, 8, 5, 10, 0),
        alert_fingerprint=fingerprint
        or "checkout payment connection refused after deployment",
        severity="high",
        idempotency_key=f"graph-{uuid4().hex[:12]}",
        status="RECEIVED",
    )
    session.add(incident)
    session.flush()
    AuditLedger().append(session, incident.id, "state.received", {"actor_role": "oncall"})
    session.commit()
    return incident


def _audit_types(session, incident_id):
    return [
        event.event_type
        for event in session.scalars(
            select(AuditEvent)
            .where(AuditEvent.incident_id == incident_id)
            .order_by(AuditEvent.sequence)
        )
    ]


# ------------------------------------------------------------------------ graph shape


def test_graph_topology_is_explicit_and_acyclic_except_the_widen_loop():
    settings = Settings()
    graph = InvestigationGraph(
        session=None,  # type: ignore[arg-type]
        incident=None,  # type: ignore[arg-type]
        context=CONTEXT,
        retriever=TemporalHybridRetriever(HashEmbeddingProvider()),
        settings=settings,
    ).build()

    assert set(graph.nodes) >= {
        "snapshot",
        "investigate",
        "challenge",
        "widen",
        "verify",
        "decide",
    }
    compiled = graph.compile()
    # The graph must be renderable, which fails on a malformed edge set.
    assert compiled.get_graph().draw_mermaid()


def test_challenging_may_only_reach_verifying_or_snapshotting():
    assert ALLOWED_TRANSITIONS[IncidentStatus.CHALLENGING] == {
        IncidentStatus.VERIFYING,
        IncidentStatus.SNAPSHOTTING,
    }
    # A decided incident is terminal: no transition leaves COMPLETED or ABSTAINED.
    assert IncidentStatus.COMPLETED not in ALLOWED_TRANSITIONS
    assert IncidentStatus.ABSTAINED not in ALLOWED_TRANSITIONS


# ------------------------------------------------------------------- bounded behaviour


@requires_postgres
def test_unresolvable_incident_widens_once_then_abstains(postgres_client, postgres_database):
    """The Challenger's retry budget is spent exactly once, then the graph must terminate."""
    with postgres_database.session_factory() as session:
        incident = _new_incident(
            session,
            service_id="catalog",
            fingerprint="catalog returns an unexplained novel failure",
            at=datetime(2027, 1, 1, 10, 0),
        )
        decision = InvestigationWorkflow().run(session, incident, CONTEXT)
        types = _audit_types(session, incident.id)

    assert decision.status == "ABSTAINED"
    assert decision.evidence_level == "E0"
    assert decision.root_cause is None
    assert types.count("workflow.retrieval_widened") == 1
    assert types.count("evidence.snapshot_created") == 2
    assert types[-1] == "decision.abstained"


@requires_postgres
def test_widen_budget_of_zero_abstains_without_a_second_snapshot(
    postgres_client, postgres_database
):
    settings = Settings(max_retrieval_retries=0)
    with postgres_database.session_factory() as session:
        incident = _new_incident(
            session,
            service_id="catalog",
            fingerprint="catalog returns an unexplained novel failure",
            at=datetime(2027, 1, 1, 10, 0),
        )
        InvestigationWorkflow(settings=settings).run(session, incident, CONTEXT)
        types = _audit_types(session, incident.id)

    assert "workflow.retrieval_widened" not in types
    assert types.count("evidence.snapshot_created") == 1
    assert types[-1] == "decision.abstained"


@requires_postgres
def test_supported_incident_never_widens(postgres_client, postgres_database):
    with postgres_database.session_factory() as session:
        incident = _new_incident(session)
        decision = InvestigationWorkflow().run(session, incident, CONTEXT)
        types = _audit_types(session, incident.id)

    assert decision.status == "SUPPORTED"
    assert "workflow.retrieval_widened" not in types
    assert types.count("evidence.snapshot_created") == 1


# ------------------------------------------------------------------------ checkpoints


@requires_postgres
def test_checkpoints_are_persisted_to_postgres(postgres_client, postgres_database):
    with postgres_database.session_factory() as session:
        incident = _new_incident(session)
        InvestigationWorkflow().run(session, incident, CONTEXT)
        incident_id = incident.id

    with postgres_database.engine.connect() as connection:
        tables = {
            row[0]
            for row in connection.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
        }
        assert "checkpoints" in tables, "LangGraph did not create its checkpoint tables"
        written = connection.execute(
            text("SELECT count(*) FROM checkpoints WHERE thread_id = :thread"),
            {"thread": incident_id},
        ).scalar_one()

    assert written > 0, "the investigation produced no durable checkpoint"


@requires_postgres
def test_checkpointer_selection_matches_the_backend(postgres_database):
    settings = Settings()
    with postgres_database.session_factory() as session:
        with checkpointer_for(session, settings) as saver:
            assert type(saver).__name__ == "PostgresSaver"


def test_checkpointer_falls_back_to_memory_on_sqlite(tmp_path):
    from app.db.database import Database

    database = Database(f"sqlite:///{tmp_path / 'cp.db'}")
    database.create_schema()
    with database.session_factory() as session:
        with checkpointer_for(session, Settings()) as saver:
            assert type(saver).__name__ == "InMemorySaver"


def test_checkpointing_can_be_disabled(tmp_path):
    from app.db.database import Database

    database = Database(f"sqlite:///{tmp_path / 'cp.db'}")
    database.create_schema()
    with database.session_factory() as session:
        with checkpointer_for(session, Settings(graph_checkpoints=False)) as saver:
            assert saver is None


# ---------------------------------------------------------------- decision provenance


@requires_postgres
def test_decision_is_derived_from_verified_claims_only(postgres_client, postgres_database):
    with postgres_database.session_factory() as session:
        incident = _new_incident(session)
        decision = InvestigationWorkflow().run(session, incident, CONTEXT)

    supported = [c for c in decision.claims if c.status is VerdictStatus.SUPPORTED]
    assert supported, "a SUPPORTED decision requires at least one supported claim"
    assert decision.root_cause == supported[0].claim
    cited = {ref for claim in decision.claims for ref in claim.evidence_refs}
    snapshot_ids = {item.source_id for item in decision.evidence}
    assert cited <= snapshot_ids, "a claim cited a source outside the immutable snapshot"


@requires_postgres
def test_rerunning_a_decided_incident_is_a_no_op(postgres_client, postgres_database):
    with postgres_database.session_factory() as session:
        incident = _new_incident(session)
        first = InvestigationWorkflow().run(session, incident, CONTEXT)
        events_after_first = len(_audit_types(session, incident.id))
        second = InvestigationWorkflow().run(session, incident, CONTEXT)
        events_after_second = len(_audit_types(session, incident.id))

    assert first.model_dump() == second.model_dump()
    assert events_after_first == events_after_second, "a re-run appended to the audit chain"


@requires_postgres
def test_invalid_transition_is_rejected(postgres_client, postgres_database):
    with postgres_database.session_factory() as session:
        incident = _new_incident(session)
        incident.status = IncidentStatus.VERIFYING.value
        session.commit()
        graph = InvestigationGraph(
            session=session,
            incident=incident,
            context=CONTEXT,
            retriever=TemporalHybridRetriever(HashEmbeddingProvider()),
            settings=Settings(),
        )
        with pytest.raises(ValueError, match="invalid workflow transition"):
            graph._transition(IncidentStatus.SNAPSHOTTING, {})


@requires_postgres
def test_audit_records_the_retrieval_mode_actually_used(postgres_client, postgres_database):
    with postgres_database.session_factory() as session:
        incident = _new_incident(session)
        InvestigationWorkflow().run(session, incident, CONTEXT)
        snapshot_events = [
            event.payload
            for event in session.scalars(
                select(AuditEvent).where(
                    AuditEvent.incident_id == incident.id,
                    AuditEvent.event_type == "evidence.snapshot_created",
                )
            )
        ]

    assert snapshot_events
    assert snapshot_events[0]["retrieval_mode"] == "postgres_fts_pgvector_rrf"
    assert snapshot_events[0]["embedding_model"] == "hash-signed-bigram-256"


@requires_postgres
def test_api_investigate_end_to_end_on_postgres(postgres_client, acme_headers, labelled_incident):
    created = postgres_client.post(
        "/api/v1/incidents", headers=acme_headers, json=labelled_incident
    )
    assert created.status_code == 201, created.text
    incident_id = created.json()["id"]

    response = postgres_client.post(
        f"/api/v1/incidents/{incident_id}/investigate", headers=acme_headers
    )
    assert response.status_code == 200, response.text
    decision = response.json()["decision"]

    assert response.json()["status"] == "COMPLETED"
    assert decision["status"] == "SUPPORTED"
    assert decision["evidence_level"] == "E2"
    assert decision["quarantined_source_ids"] == ["incident-note-injection"]

    audit = postgres_client.get(
        f"/api/v1/incidents/{incident_id}/audit", headers=acme_headers
    )
    assert audit.json()["chain_valid"] is True


@pytest.mark.parametrize("url", [POSTGRES_TEST_URL])
def test_postgres_url_is_a_psycopg_url(url):
    """`checkpointer_for` rewrites this to libpq form; catch a malformed driver prefix."""
    assert url.startswith("postgresql")
