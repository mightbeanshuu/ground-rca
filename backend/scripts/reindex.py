"""Re-embed the corpus with the currently configured provider.

Run this after changing GROUND_RCA_EMBEDDING_PROVIDER or GROUND_RCA_EMBEDDING_MODEL.
Until it completes, the retriever ranks stale rows by full-text search alone and reports
the gap in `degraded_reasons` rather than comparing vectors across models.

    GROUND_RCA_DATABASE_URL=postgresql+psycopg://... \
    GROUND_RCA_EMBEDDING_PROVIDER=openai \
    uv run python scripts/reindex.py

Switching to a provider with a different vector width also changes the pgvector column
type. Drop and recreate `knowledge_documents` (or run a migration) before reindexing;
this script reports the mismatch instead of silently truncating.
"""

from __future__ import annotations

import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.db.database import Database
from app.db.models import EMBEDDING_DIMENSIONS, KnowledgeDocument
from app.services.embeddings import build_embedding_provider

BATCH_SIZE = 64


def main() -> int:
    settings = get_settings()
    embedder = build_embedding_provider(settings.embedding_provider, settings.embedding_model)

    if embedder.dimensions != EMBEDDING_DIMENSIONS:
        print(
            f"refusing to reindex: provider emits {embedder.dimensions} dimensions but the "
            f"column is vector({EMBEDDING_DIMENSIONS}). Migrate the column first.",
            file=sys.stderr,
        )
        return 2

    database = Database(settings.database_url)
    database.create_schema()

    with database.session_factory() as session:
        documents = list(session.scalars(select(KnowledgeDocument)))
        stale = [doc for doc in documents if doc.embedding_model != embedder.model_id]
        if not stale:
            print(f"up to date: {len(documents)} documents already embedded by {embedder.model_id}")
            return 0

        print(f"reindexing {len(stale)}/{len(documents)} documents with {embedder.model_id}")
        for start in range(0, len(stale), BATCH_SIZE):
            batch = stale[start : start + BATCH_SIZE]
            vectors = embedder.embed_documents([doc.content for doc in batch])
            for document, vector in zip(batch, vectors, strict=True):
                document.embedding = vector
                document.embedding_model = embedder.model_id
            session.commit()
            print(f"  {min(start + BATCH_SIZE, len(stale))}/{len(stale)}")

    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
