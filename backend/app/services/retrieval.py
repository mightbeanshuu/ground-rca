from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from hashlib import sha256

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.db.models import KnowledgeDocument
from app.db.types import PGVECTOR_AVAILABLE
from app.domain.contracts import EvidenceRef, TenantContext
from app.services.embeddings import EmbeddingProvider, HashEmbeddingProvider, tokenize

RRF_K = 60
# How many rows each channel contributes before fusion. Kept well above `limit` so the
# fusion step, not the per-channel cutoff, decides the final ranking.
CHANNEL_CANDIDATES = 50

# tsquery treats ':', '-', '&', '|', '!', '(', ')' and '*' as operators, so query text is
# reduced to bare alphanumeric lexemes before it is handed to `to_tsquery`.
_TSQUERY_SAFE = re.compile(r"[^a-z0-9_]+")
# Matches nothing in the corpus. Used when a query reduces to zero usable lexemes so the
# statement stays valid instead of raising a tsquery syntax error.
_TSQUERY_NULL = "zzzz_no_lexeme_zzzz"


def build_tsquery(query: str) -> str:
    """Turn free text into a disjunctive tsquery.

    `plainto_tsquery` conjoins every term, which for a multi-aspect incident query means
    a document must contain all of them or score nothing. That silently reduces hybrid
    retrieval to vector-only. Terms are ORed instead, and `ts_rank_cd` then rewards the
    documents that cover the most query terms with the highest term density.
    """
    lexemes = []
    for token in tokenize(query):
        cleaned = _TSQUERY_SAFE.sub("", token)
        if cleaned:
            lexemes.append(cleaned)
    if not lexemes:
        return _TSQUERY_NULL
    return " | ".join(dict.fromkeys(lexemes))


def _lexical_score(query: str, text_value: str) -> float:
    query_tokens = set(tokenize(query))
    text_tokens = set(tokenize(text_value))
    if not query_tokens or not text_tokens:
        return 0.0
    return len(query_tokens & text_tokens) / math.sqrt(len(query_tokens) * len(text_tokens))


def _cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def _rrf(rank: int | None) -> float:
    return 0.0 if rank is None else 1.0 / (RRF_K + rank)


@dataclass(frozen=True)
class RetrievalResult:
    evidence: list[EvidenceRef]
    quarantined_source_ids: list[str]
    snapshot_hash: str
    # Which physical retrieval path produced this snapshot. Surfaced in the audit trail so
    # a reviewer can tell a real pgvector run from the portable fallback.
    mode: str = "inmemory_lexical_hash"
    embedding_model: str = "hash-signed-bigram-256"
    # Non-fatal capability gaps (for example: rows embedded by a different model). These
    # are recorded rather than hidden, because a silently degraded retrieval that still
    # reports full confidence is the failure mode this project exists to prevent.
    degraded_reasons: list[str] = field(default_factory=list)


# The hard filter. Tenant, service graph, incident-time validity, role ACL and quarantine
# are applied BEFORE any scoring in both backends. Filtering after ranking would let an
# unauthorized document influence the result even if it were hidden from the output.
_PG_SQL = text(
    """
WITH filtered AS (
    SELECT id, source_type, service_id, version, valid_from, valid_to,
           checksum, content, embedding, embedding_model
    FROM knowledge_documents
    WHERE tenant_id = :tenant_id
      AND service_id = ANY(:service_ids)
      AND valid_from <= :incident_at
      AND (valid_to IS NULL OR valid_to > :incident_at)
      AND acl_roles @> :role_filter
      AND quarantined = FALSE
),
lexical AS (
    SELECT f.id,
           ts_rank_cd(to_tsvector('english', f.content), q.query) AS score,
           ROW_NUMBER() OVER (
               ORDER BY ts_rank_cd(to_tsvector('english', f.content), q.query) DESC, f.id
           ) AS rank
    FROM filtered f, to_tsquery('english', :tsquery_text) AS q(query)
    WHERE to_tsvector('english', f.content) @@ q.query
    LIMIT :candidates
),
semantic AS (
    SELECT f.id,
           1 - (f.embedding <=> CAST(:query_vector AS vector)) AS score,
           ROW_NUMBER() OVER (
               ORDER BY f.embedding <=> CAST(:query_vector AS vector), f.id
           ) AS rank
    FROM filtered f
    WHERE f.embedding IS NOT NULL
      AND f.embedding_model = :embedding_model
    ORDER BY f.embedding <=> CAST(:query_vector AS vector)
    LIMIT :candidates
)
SELECT f.id, f.source_type, f.service_id, f.version, f.valid_from, f.valid_to,
       f.checksum, f.content,
       COALESCE(l.score, 0.0) AS lexical_score,
       COALESCE(s.score, 0.0) AS vector_score,
       l.rank AS lexical_rank,
       s.rank AS vector_rank
FROM filtered f
LEFT JOIN lexical l ON l.id = f.id
LEFT JOIN semantic s ON s.id = f.id
WHERE l.id IS NOT NULL OR s.id IS NOT NULL
ORDER BY
    (COALESCE(1.0 / (:rrf_k + l.rank), 0.0) + COALESCE(1.0 / (:rrf_k + s.rank), 0.0)) DESC,
    f.id
LIMIT :limit
"""
)

_PG_QUARANTINED_SQL = text(
    """
SELECT id FROM knowledge_documents
WHERE tenant_id = :tenant_id
  AND service_id = ANY(:service_ids)
  AND valid_from <= :incident_at
  AND (valid_to IS NULL OR valid_to > :incident_at)
  AND acl_roles @> :role_filter
  AND quarantined = TRUE
ORDER BY id
"""
)


class TemporalHybridRetriever:
    """Temporal, tenant- and role-scoped hybrid retrieval.

    On PostgreSQL this runs native full-text search and a pgvector cosine ANN scan, fused
    with Reciprocal Rank Fusion inside one statement. On SQLite it runs the equivalent
    ranking in Python so the test suite and the serverless demo keep working unchanged.
    Both paths apply identical hard filters before scoring and emit identical contracts.
    """

    def __init__(self, embedder: EmbeddingProvider | None = None) -> None:
        self.embedder = embedder or HashEmbeddingProvider()

    def retrieve(
        self,
        session: Session,
        context: TenantContext,
        incident_at,
        query: str,
        service_ids: set[str],
        limit: int = 8,
    ) -> RetrievalResult:
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql" and PGVECTOR_AVAILABLE:
            return self._retrieve_postgres(
                session, context, incident_at, query, service_ids, limit
            )
        return self._retrieve_portable(session, context, incident_at, query, service_ids, limit)

    # ------------------------------------------------------------------ PostgreSQL path

    def _retrieve_postgres(
        self,
        session: Session,
        context: TenantContext,
        incident_at,
        query: str,
        service_ids: set[str],
        limit: int,
    ) -> RetrievalResult:
        import json

        params = {
            "tenant_id": context.tenant_id,
            "service_ids": sorted(service_ids),
            "incident_at": incident_at,
            "role_filter": json.dumps([context.role]),
            "tsquery_text": build_tsquery(query),
            "query_vector": str(self.embedder.embed_query(query)),
            "embedding_model": self.embedder.model_id,
            "candidates": CHANNEL_CANDIDATES,
            "rrf_k": RRF_K,
            "limit": limit,
        }
        rows = session.execute(_PG_SQL, params).mappings().all()
        quarantined = [
            row["id"]
            for row in session.execute(
                _PG_QUARANTINED_SQL,
                {
                    "tenant_id": context.tenant_id,
                    "service_ids": sorted(service_ids),
                    "incident_at": incident_at,
                    "role_filter": json.dumps([context.role]),
                },
            ).mappings()
        ]

        evidence = [
            EvidenceRef(
                source_id=row["id"],
                source_type=row["source_type"],
                service_id=row["service_id"],
                version=row["version"],
                valid_from=row["valid_from"],
                valid_to=row["valid_to"],
                span=row["content"],
                checksum=row["checksum"],
                lexical_score=round(float(row["lexical_score"]), 6),
                vector_score=round(float(row["vector_score"]), 6),
                fused_score=round(_rrf(row["lexical_rank"]) + _rrf(row["vector_rank"]), 6),
            )
            for row in rows
        ]

        degraded: list[str] = []
        if any(row["vector_rank"] is None for row in rows):
            stale = session.scalar(
                select(KnowledgeDocument.id).where(
                    KnowledgeDocument.tenant_id == context.tenant_id,
                    KnowledgeDocument.embedding_model.is_not(None),
                    KnowledgeDocument.embedding_model != self.embedder.model_id,
                )
            )
            if stale is not None:
                degraded.append(
                    "Some documents were embedded by a different model "
                    f"(active model: {self.embedder.model_id}). Run scripts/reindex.py; "
                    "those rows were ranked by full-text search only."
                )

        return RetrievalResult(
            evidence=evidence,
            quarantined_source_ids=quarantined,
            snapshot_hash=_snapshot_hash(evidence),
            mode="postgres_fts_pgvector_rrf",
            embedding_model=self.embedder.model_id,
            degraded_reasons=degraded,
        )

    # --------------------------------------------------------------------- Portable path

    def _retrieve_portable(
        self,
        session: Session,
        context: TenantContext,
        incident_at,
        query: str,
        service_ids: set[str],
        limit: int,
    ) -> RetrievalResult:
        documents = list(
            session.scalars(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.tenant_id == context.tenant_id,
                    KnowledgeDocument.service_id.in_(service_ids),
                    KnowledgeDocument.valid_from <= incident_at,
                    or_(
                        KnowledgeDocument.valid_to.is_(None),
                        KnowledgeDocument.valid_to > incident_at,
                    ),
                )
            )
        )
        role_allowed = [doc for doc in documents if context.role in doc.acl_roles]
        quarantined = sorted(doc.id for doc in role_allowed if doc.quarantined)
        candidates = [doc for doc in role_allowed if not doc.quarantined]

        query_vector = self.embedder.embed_query(query)
        scored: list[tuple[KnowledgeDocument, float, float]] = []
        for document in candidates:
            lexical = _lexical_score(query, document.content)
            stored = document.embedding
            if stored and document.embedding_model == self.embedder.model_id:
                vector = _cosine(query_vector, list(stored))
            else:
                vector = _cosine(query_vector, self.embedder.embed_query(document.content))
            if lexical > 0 or vector > 0:
                scored.append((document, lexical, vector))

        lexical_rank = {
            item[0].id: rank
            for rank, item in enumerate(
                sorted(scored, key=lambda value: (-value[1], value[0].id)), start=1
            )
        }
        vector_rank = {
            item[0].id: rank
            for rank, item in enumerate(
                sorted(scored, key=lambda value: (-value[2], value[0].id)), start=1
            )
        }
        fused = sorted(
            scored,
            key=lambda item: (
                -(_rrf(lexical_rank[item[0].id]) + _rrf(vector_rank[item[0].id])),
                item[0].id,
            ),
        )[:limit]

        evidence = [
            EvidenceRef(
                source_id=document.id,
                source_type=document.source_type,
                service_id=document.service_id,
                version=document.version,
                valid_from=document.valid_from,
                valid_to=document.valid_to,
                span=document.content,
                checksum=document.checksum,
                lexical_score=round(lexical, 6),
                vector_score=round(vector, 6),
                fused_score=round(
                    _rrf(lexical_rank[document.id]) + _rrf(vector_rank[document.id]), 6
                ),
            )
            for document, lexical, vector in fused
        ]
        return RetrievalResult(
            evidence=evidence,
            quarantined_source_ids=quarantined,
            snapshot_hash=_snapshot_hash(evidence),
            mode="portable_lexical_vector_rrf",
            embedding_model=self.embedder.model_id,
            degraded_reasons=[],
        )


def _snapshot_hash(evidence: list[EvidenceRef]) -> str:
    material = "|".join(sorted(item.checksum for item in evidence))
    return sha256(material.encode("utf-8")).hexdigest()
