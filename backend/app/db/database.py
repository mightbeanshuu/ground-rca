from collections.abc import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import EMBEDDING_DIMENSIONS, Base
from app.db.types import PGVECTOR_AVAILABLE

# Statements that only make sense on PostgreSQL. They run before create_all because the
# vector column type cannot be created until the extension exists.
PG_PRE_SCHEMA_STATEMENTS = (
    "CREATE EXTENSION IF NOT EXISTS vector",
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
)

# Index DDL is expressed directly rather than through SQLAlchemy `Index` objects because
# these are expression and operator-class indexes with no portable SQLite equivalent.
PG_POST_SCHEMA_STATEMENTS = (
    # Full-text search over document content.
    "CREATE INDEX IF NOT EXISTS ix_knowledge_documents_content_fts "
    "ON knowledge_documents USING gin (to_tsvector('english', content))",
    # Role containment check: acl_roles @> '[\"oncall\"]'.
    "CREATE INDEX IF NOT EXISTS ix_knowledge_documents_acl_roles "
    "ON knowledge_documents USING gin (acl_roles jsonb_path_ops)",
    # The hard temporal + tenant filter that runs before any scoring.
    "CREATE INDEX IF NOT EXISTS ix_knowledge_documents_tenant_window "
    "ON knowledge_documents (tenant_id, service_id, valid_from, valid_to)",
)


def _pg_vector_index_statement(dimensions: int) -> str:
    """HNSW ANN index for cosine distance.

    pgvector caps HNSW-indexable vectors at 2000 dimensions. Above that the column stays
    searchable via exact scan, which is correct but slower, so the index is skipped rather
    than failing schema creation.
    """
    if dimensions > 2000:
        return ""
    return (
        "CREATE INDEX IF NOT EXISTS ix_knowledge_documents_embedding_hnsw "
        "ON knowledge_documents USING hnsw (embedding vector_cosine_ops)"
    )


class Database:
    def __init__(self, url: str) -> None:
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.url = url
        self.is_postgres = url.startswith("postgres")
        self.engine = create_engine(url, connect_args=connect_args, pool_pre_ping=self.is_postgres)
        self.session_factory = sessionmaker(
            bind=self.engine,
            class_=Session,
            expire_on_commit=False,
        )

    @property
    def supports_vector_search(self) -> bool:
        """True only when the deployment can run a real pgvector ANN query."""
        return self.is_postgres and PGVECTOR_AVAILABLE

    def create_schema(self) -> None:
        if self.is_postgres:
            with self.engine.begin() as connection:
                for statement in PG_PRE_SCHEMA_STATEMENTS:
                    connection.execute(text(statement))

        Base.metadata.create_all(self.engine)

        if self.is_postgres:
            with self.engine.begin() as connection:
                statements = list(PG_POST_SCHEMA_STATEMENTS)
                vector_index = _pg_vector_index_statement(EMBEDDING_DIMENSIONS)
                if vector_index and PGVECTOR_AVAILABLE:
                    statements.append(vector_index)
                for statement in statements:
                    connection.execute(text(statement))

    def session(self) -> Iterator[Session]:
        with self.session_factory() as session:
            yield session
