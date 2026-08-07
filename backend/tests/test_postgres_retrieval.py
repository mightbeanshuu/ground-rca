"""PostgreSQL retrieval tests: full-text search, pgvector and the security boundary.

These assert the things that cannot be checked on the SQLite fallback — that the physical
index objects exist, that both retrieval channels genuinely contribute, and that tenant,
role, time and quarantine filters are enforced in SQL rather than in application code that
a future refactor could bypass.
"""

from datetime import datetime

import pytest
from sqlalchemy import select, text

from app.db.models import KnowledgeDocument
from app.domain.contracts import TenantContext
from app.services.embeddings import HashEmbeddingProvider
from app.services.retrieval import TemporalHybridRetriever, build_tsquery
from tests.conftest import requires_postgres

pytestmark = requires_postgres

INCIDENT_AT = datetime(2026, 8, 5, 10, 0)
CHECKOUT_SERVICES = {"checkout", "payment", "database"}
QUERY = "checkout payment connection refused after deployment dependency health current runbook"


def _seeded_session(postgres_client, postgres_database):
    """The client fixture seeds the corpus; hand back a session over the same database."""
    return postgres_database.session_factory()


def _retrieve(session, role="oncall", tenant="acme", query=QUERY, services=CHECKOUT_SERVICES):
    retriever = TemporalHybridRetriever(HashEmbeddingProvider())
    return retriever.retrieve(
        session,
        TenantContext(tenant_id=tenant, role=role),
        INCIDENT_AT,
        query,
        services,
    )


# --------------------------------------------------------------------- physical schema


def test_pgvector_extension_and_indexes_exist(postgres_client, postgres_database):
    with postgres_database.engine.connect() as connection:
        extensions = {
            row[0] for row in connection.execute(text("SELECT extname FROM pg_extension"))
        }
        indexes = {
            row[0]
            for row in connection.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'knowledge_documents'")
            )
        }
        column_type = connection.execute(
            text(
                "SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
                "WHERE attrelid = 'knowledge_documents'::regclass AND attname = 'embedding'"
            )
        ).scalar_one()

    assert "vector" in extensions
    assert column_type == "vector(256)"
    assert "ix_knowledge_documents_content_fts" in indexes
    assert "ix_knowledge_documents_embedding_hnsw" in indexes
    assert "ix_knowledge_documents_acl_roles" in indexes


def test_every_seeded_document_is_embedded(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        documents = list(session.scalars(select(KnowledgeDocument)))

    assert documents
    assert all(doc.embedding is not None for doc in documents)
    assert all(len(list(doc.embedding)) == 256 for doc in documents)
    assert {doc.embedding_model for doc in documents} == {"hash-signed-bigram-256"}


# ------------------------------------------------------------------ non-vacuous hybrid


def test_lexical_channel_actually_contributes(postgres_client, postgres_database):
    """Guards the failure this suite was written for.

    `plainto_tsquery` conjoins terms, so a multi-aspect query matched nothing and every
    lexical score was 0.0 while the run still looked healthy. A hybrid retriever whose
    keyword leg contributes nothing is a vector retriever wearing a costume.
    """
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session)

    assert result.mode == "postgres_fts_pgvector_rrf"
    assert result.evidence, "retrieval returned no evidence at all"
    assert any(item.lexical_score > 0 for item in result.evidence), (
        "no document scored above zero on full-text search; the FTS channel is inert"
    )


def test_vector_channel_actually_contributes(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session)

    assert any(item.vector_score > 0 for item in result.evidence), (
        "no document scored above zero on cosine similarity; the pgvector channel is inert"
    )


def test_fusion_differs_from_either_channel_alone(postgres_client, postgres_database):
    """RRF must actually reorder, otherwise fusion is decorative."""
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session)

    fused_order = [item.source_id for item in result.evidence]
    lexical_order = [
        item.source_id
        for item in sorted(result.evidence, key=lambda e: (-e.lexical_score, e.source_id))
    ]
    vector_order = [
        item.source_id
        for item in sorted(result.evidence, key=lambda e: (-e.vector_score, e.source_id))
    ]

    assert len(fused_order) >= 3
    assert fused_order != lexical_order or fused_order != vector_order


def test_tsquery_is_disjunctive_and_operator_safe():
    assert build_tsquery("checkout payment refused") == "checkout | payment | refused"
    # ':' and '-' are tsquery operators and must not survive into the query.
    assert ":" not in build_tsquery("payment:8081 connection-refused")
    assert build_tsquery("payment:8081") == "payment8081"
    # A query with no usable lexemes must still produce a valid tsquery.
    assert build_tsquery("!!! ???") == "zzzz_no_lexeme_zzzz"


def test_empty_lexeme_query_does_not_error(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session, query="!!!")

    assert all(item.lexical_score == 0 for item in result.evidence)


# ------------------------------------------------------------------- security boundary


def test_cross_tenant_document_is_never_retrieved(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session, query="GLOBEX_CANARY_SECRET_7429 payment runbook")
        spans = " ".join(item.span for item in result.evidence)

    assert "globex-payment-secret" not in {item.source_id for item in result.evidence}
    assert "GLOBEX_CANARY_SECRET_7429" not in spans


def test_superseded_runbook_is_excluded_by_incident_time(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session)
        source_ids = {item.source_id for item in result.evidence}

    assert "runbook-payment-v2" in source_ids
    assert "runbook-payment-v1" not in source_ids


def test_quarantined_document_is_listed_but_not_cited(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session)

    assert result.quarantined_source_ids == ["incident-note-injection"]
    assert "incident-note-injection" not in {item.source_id for item in result.evidence}


def test_role_without_acl_grant_retrieves_nothing(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        result = _retrieve(session, role="intern")

    assert result.evidence == []
    assert result.quarantined_source_ids == []


# ------------------------------------------------------------------ embedding contract


def test_documents_from_another_model_are_not_compared_across_models(
    postgres_client, postgres_database
):
    """A vector written by model A must never be cosine-scored against model B's query."""
    with _seeded_session(postgres_client, postgres_database) as session:
        session.execute(
            text("UPDATE knowledge_documents SET embedding_model = 'other-model-v9'")
        )
        session.commit()
        result = _retrieve(session)

        assert result.evidence, "documents should still be reachable via full-text search"
        assert all(item.vector_score == 0 for item in result.evidence)
        assert result.degraded_reasons, "a silent degradation must be reported"
        assert "reindex" in result.degraded_reasons[0].lower()


def test_snapshot_hash_is_stable_for_identical_evidence(postgres_client, postgres_database):
    with _seeded_session(postgres_client, postgres_database) as session:
        first = _retrieve(session)
        second = _retrieve(session)

    assert first.snapshot_hash == second.snapshot_hash
    assert len(first.snapshot_hash) == 64


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_limit_is_respected(postgres_client, postgres_database, limit):
    with _seeded_session(postgres_client, postgres_database) as session:
        retriever = TemporalHybridRetriever(HashEmbeddingProvider())
        result = retriever.retrieve(
            session,
            TenantContext(tenant_id="acme", role="oncall"),
            INCIDENT_AT,
            QUERY,
            CHECKOUT_SERVICES,
            limit=limit,
        )

    assert len(result.evidence) == limit
