from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.api.routes import router
from app.core.config import get_settings
from app.db.database import Database
from app.services.fixtures import seed_demo_knowledge


def create_app(database_url: str | None = None, seed_demo_data: bool | None = None) -> FastAPI:
    settings = get_settings()
    database = Database(database_url or settings.database_url)
    should_seed = settings.seed_demo_data if seed_demo_data is None else seed_demo_data

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database.create_schema()
        if should_seed:
            with database.session_factory() as session:
                seed_demo_knowledge(session)
        yield

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Typed vertical slice for temporal, evidence-first incident investigation. "
            "MVP identity headers are not production authentication."
        ),
        lifespan=lifespan,
    )
    app.state.database = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Demo-Tenant", "X-Demo-Role"],
    )
    app.include_router(router)

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "0.1.0"}

    return app


app = create_app()
