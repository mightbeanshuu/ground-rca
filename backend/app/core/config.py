from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GROUND_RCA_",
        env_file=".env",
        extra="ignore",
    )

    app_name: str = "GROUND//RCA API"

    # SQLite remains the default so tests and the stateless serverless demo run with no
    # infrastructure. Point this at postgresql+psycopg://... to enable FTS + pgvector.
    database_url: str = "sqlite:///./ground_rca.db"
    seed_demo_data: bool = True
    cors_origins: str = "http://localhost:5173"

    # Embeddings. "hash" is the offline deterministic baseline; "openai" is provider-backed
    # and requires OPENAI_API_KEY plus the `openai` extra.
    embedding_provider: str = "hash"
    embedding_model: str | None = None

    # LangGraph orchestration. Checkpoints persist to Postgres when the database URL is a
    # Postgres URL and langgraph-checkpoint-postgres is installed; otherwise in-memory.
    graph_checkpoints: bool = True
    graph_recursion_limit: int = 12
    # How many times the Challenger may send the graph back for a widened retrieval before
    # the workflow must terminate. This is the bounded-loop guarantee.
    max_retrieval_retries: int = 1

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgres")


@lru_cache
def get_settings() -> Settings:
    return Settings()
