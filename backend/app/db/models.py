from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import get_settings
from app.db.types import acl_column_type, embedding_column_type
from app.services.embeddings import build_embedding_provider


class Base(DeclarativeBase):
    pass


def utc_now_naive() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _configured_embedding_dimensions() -> int:
    """Resolve the vector width for the active provider.

    pgvector columns are fixed-width, so this is read once at import. Changing the
    provider therefore requires a re-index, which ``scripts/reindex.py`` performs and
    which the retriever detects via ``embedding_model`` if it is skipped.
    """
    settings = get_settings()
    provider = build_embedding_provider(settings.embedding_provider, settings.embedding_model)
    return provider.dimensions


EMBEDDING_DIMENSIONS = _configured_embedding_dimensions()


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), index=True)
    service_id: Mapped[str] = mapped_column(String(64), index=True)
    source_type: Mapped[str] = mapped_column(String(32), index=True)
    version: Mapped[str] = mapped_column(String(32))
    valid_from: Mapped[datetime] = mapped_column(DateTime, index=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    acl_roles: Mapped[list[str]] = mapped_column(acl_column_type())
    trust_level: Mapped[str] = mapped_column(String(24), default="trusted")
    quarantined: Mapped[bool] = mapped_column(default=False)
    checksum: Mapped[str] = mapped_column(String(64), unique=True)
    content: Mapped[str] = mapped_column(Text)

    # Populated at ingest. `embedding_model` records which provider produced the vector so
    # a query vector from a different model is never silently compared against it.
    embedding: Mapped[list[float] | None] = mapped_column(
        embedding_column_type(EMBEDDING_DIMENSIONS),
        nullable=True,
    )
    embedding_model: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_incident_tenant_idempotency"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64), index=True)
    service_id: Mapped[str] = mapped_column(String(64), index=True)
    incident_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    alert_fingerprint: Mapped[str] = mapped_column(String(500))
    severity: Mapped[str] = mapped_column(String(16))
    idempotency_key: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="RECEIVED")
    evidence_snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now_naive,
        onupdate=utc_now_naive,
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        UniqueConstraint("incident_id", "sequence", name="uq_audit_incident_sequence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now_naive)
