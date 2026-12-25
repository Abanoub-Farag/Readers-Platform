from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.accounts.authentication import AuthenticationService
from app.domain.accounts.entities import User
from app.domain.accounts.exceptions import InvalidAccessToken
from app.infrastructure.config import get_settings
from app.infrastructure.db.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from app.infrastructure.db.session import get_db
from app.infrastructure.db.user_repository import SqlAlchemyUserRepository
from app.infrastructure.security.clock import SystemClock
from app.infrastructure.security.password import Argon2PasswordHasher
from app.infrastructure.security.tokens import JwtTokenProvider

bearer_scheme = HTTPBearer(auto_error=False)

_password_hasher = Argon2PasswordHasher()
_clock = SystemClock()


def get_auth_service(session: AsyncSession = Depends(get_db)) -> AuthenticationService:
    settings = get_settings()
    return AuthenticationService(
        users=SqlAlchemyUserRepository(session),
        refresh_tokens=SqlAlchemyRefreshTokenRepository(session),
        password_hasher=_password_hasher,
        tokens=JwtTokenProvider(
            secret=settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
            access_ttl=timedelta(minutes=settings.access_token_expire_minutes),
            clock=_clock,
        ),
        clock=_clock,
        refresh_token_ttl=timedelta(days=settings.refresh_token_expire_days),
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    service: AuthenticationService = Depends(get_auth_service),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise InvalidAccessToken()

    return await service.get_user_from_access_token(credentials.credentials)


AuthServiceDep = Annotated[AuthenticationService, Depends(get_auth_service)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]
