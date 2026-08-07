"""Dialect-aware column types.

The same ORM models back two very different deployments:

* PostgreSQL with pgvector and full-text search, for the real system;
* SQLite, for the test suite and the stateless serverless demo.

Rather than fork the models, the types below resolve to the native Postgres type when
available and degrade to JSON storage otherwise. ``PGVECTOR_AVAILABLE`` lets the retrieval
layer ask whether real ANN search is possible instead of guessing from the URL.
"""

from __future__ import annotations

from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

try:  # pragma: no cover - import guard depends on the installed extras
    from pgvector.sqlalchemy import Vector

    PGVECTOR_AVAILABLE = True
except ImportError:  # pragma: no cover
    Vector = None  # type: ignore[assignment]
    PGVECTOR_AVAILABLE = False


def acl_column_type():
    """JSON everywhere, JSONB on Postgres so the role check can use a GIN index."""
    return JSON().with_variant(JSONB(), "postgresql")


def embedding_column_type(dimensions: int):
    """pgvector ``vector(n)`` on Postgres, JSON list elsewhere."""
    if PGVECTOR_AVAILABLE:
        return JSON().with_variant(Vector(dimensions), "postgresql")
    return JSON()
