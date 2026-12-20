from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.session import engine
import app.db.models
from app.modules.accounts.api.auth import router as auth_router 

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Readers Platform",
        lifespan=lifespan
    )

    app.include_router(auth_router)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status" : "ok"}

    return app


app = create_app()