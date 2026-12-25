from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.domain.accounts.exceptions import (
    EmailAlreadyRegistered,
    InvalidAccessToken,
    InvalidCredentials,
    InvalidRefreshToken,
    RefreshTokenReuse,
)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(EmailAlreadyRegistered)
    async def email_already_registered(
        request: Request,
        exc: EmailAlreadyRegistered,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": "Email already registered"},
        )

    @app.exception_handler(InvalidCredentials)
    async def invalid_credentials(
        request: Request,
        exc: InvalidCredentials,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid email or password"},
        )

    @app.exception_handler(InvalidRefreshToken)
    async def invalid_refresh_token(
        request: Request,
        exc: InvalidRefreshToken,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or expired refresh token"},
        )

    @app.exception_handler(RefreshTokenReuse)
    async def refresh_token_reuse(
        request: Request,
        exc: RefreshTokenReuse,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or expired refresh token"},
        )

    @app.exception_handler(InvalidAccessToken)
    async def invalid_access_token(
        request: Request,
        exc: InvalidAccessToken,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or expired access token"},
            headers={"WWW-Authenticate": "Bearer"},
        )
