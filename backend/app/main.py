from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.infrastructure.db.session import engine
from app.presentation.accounts.router import router as auth_router
from app.presentation.errors import register_exception_handlers
from app.presentation.health import router as health_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Readers Platform",
        lifespan=lifespan,
    )

    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(health_router)

    return app


app = create_app()
