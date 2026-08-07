"""Public entry point for running an investigation.

This module owns two things the graph should not: choosing the checkpointer for the active
deployment, and guaranteeing that a decided incident is never recomputed. Everything else
lives in `app.services.graph`.
"""

from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.models import Incident
from app.domain.contracts import IncidentDecision, TenantContext
from app.services.embeddings import build_embedding_provider
from app.services.graph import ALLOWED_TRANSITIONS, SERVICE_GRAPH, InvestigationGraph
from app.services.retrieval import TemporalHybridRetriever

__all__ = [
    "ALLOWED_TRANSITIONS",
    "SERVICE_GRAPH",
    "InvestigationWorkflow",
    "checkpointer_for",
]


@contextmanager
def checkpointer_for(session: Session, settings: Settings):
    """Yield the strongest checkpointer this deployment can honestly provide.

    PostgreSQL gets durable checkpoints so an interrupted investigation resumes from its
    last completed node. Anything else gets an in-memory saver, which is real state for
    the life of the request but is not durability and is not described as such.
    """
    if not settings.graph_checkpoints:
        yield None
        return

    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        try:
            from langgraph.checkpoint.postgres import PostgresSaver

            url = session.get_bind().engine.url.render_as_string(hide_password=False)
            # LangGraph's saver expects a libpq URL, not a SQLAlchemy driver URL.
            libpq_url = url.replace("postgresql+psycopg://", "postgresql://")
            with PostgresSaver.from_conn_string(libpq_url) as saver:
                saver.setup()
                yield saver
            return
        except ImportError:
            pass

    from langgraph.checkpoint.memory import InMemorySaver

    yield InMemorySaver()


class InvestigationWorkflow:
    """Runs the LangGraph investigation for one incident."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.retriever = TemporalHybridRetriever(
            build_embedding_provider(
                self.settings.embedding_provider,
                self.settings.embedding_model,
            )
        )

    def run(
        self,
        session: Session,
        incident: Incident,
        context: TenantContext,
    ) -> IncidentDecision:
        if incident.decision is not None:
            # Idempotency: a decided incident is immutable. Re-running would append a second
            # decision to the audit chain and let the same question yield two answers.
            return IncidentDecision.model_validate(incident.decision)

        graph = InvestigationGraph(
            session=session,
            incident=incident,
            context=context,
            retriever=self.retriever,
            settings=self.settings,
        )
        with checkpointer_for(session, self.settings) as checkpointer:
            return graph.run(checkpointer=checkpointer)
