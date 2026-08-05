from __future__ import annotations

import math
import re
from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import KnowledgeDocument
from app.domain.contracts import EvidenceRef, TenantContext

TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_.:-]+")


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text)]


def _lexical_score(query: str, text: str) -> float:
    query_tokens = set(_tokens(query))
    text_tokens = set(_tokens(text))
    if not query_tokens or not text_tokens:
        return 0.0
    return len(query_tokens & text_tokens) / math.sqrt(len(query_tokens) * len(text_tokens))


def _hash_vector(text: str, dimensions: int = 256) -> list[float]:
    vector = [0.0] * dimensions
    tokens = _tokens(text)
    features = tokens + [
        f"{left}::{right}" for left, right in zip(tokens, tokens[1:], strict=False)
    ]
    for feature in features:
        digest = sha256(feature.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def _cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


@dataclass(frozen=True)
class RetrievalResult:
    evidence: list[EvidenceRef]
    quarantined_source_ids: list[str]
    snapshot_hash: str


class TemporalHybridRetriever:
    """Deterministic MVP retriever with hard filters before scoring.

    The feature-hash vector is a dependency-free baseline, not a claim of semantic
    embedding quality. A later provider must beat it on the locked evaluation.
    """

    def retrieve(
        self,
        session: Session,
        context: TenantContext,
        incident_at,
        query: str,
        service_ids: set[str],
        limit: int = 8,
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

        query_vector = _hash_vector(query)
        scored: list[tuple[KnowledgeDocument, float, float]] = []
        for document in candidates:
            lexical = _lexical_score(query, document.content)
            vector = _cosine(query_vector, _hash_vector(document.content))
            if lexical > 0 or vector > 0:
                scored.append((document, lexical, vector))

        lexical_rank = {
            item[0].id: rank
            for rank, item in enumerate(
                sorted(scored, key=lambda value: value[1], reverse=True),
                start=1,
            )
        }
        vector_rank = {
            item[0].id: rank
            for rank, item in enumerate(
                sorted(scored, key=lambda value: value[2], reverse=True),
                start=1,
            )
        }
        fused = sorted(
            scored,
            key=lambda item: (
                1 / (60 + lexical_rank[item[0].id])
                + 1 / (60 + vector_rank[item[0].id])
            ),
            reverse=True,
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
                    1 / (60 + lexical_rank[document.id])
                    + 1 / (60 + vector_rank[document.id]),
                    6,
                ),
            )
            for document, lexical, vector in fused
        ]
        snapshot_material = "|".join(sorted(item.checksum for item in evidence))
        snapshot_hash = sha256(snapshot_material.encode("utf-8")).hexdigest()
        return RetrievalResult(
            evidence=evidence,
            quarantined_source_ids=quarantined,
            snapshot_hash=snapshot_hash,
        )
