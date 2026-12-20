from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_201_CREATED, HTTP_401_UNAUTHORIZED

from app.modules.accounts.repositories.user import UserRepository
from app.modules.accounts.repositories.refresh_token import RefreshTokenRepository
from app.core.security import create_access_token, create_refresh_token, hash_refresh_token, verify_password, hash_password
from app.modules.accounts.schemas.auth import (
    LoginRequest,
    RegisterRequest, 
    TokenResponse,
    Refresh_Request,
    LogoutRequest
)
from app.core.config import get_settings
from app.modules.accounts.models.refresh_token import RefreshToken

settings = get_settings()


class AuthService:

    def __init__(self, db: AsyncSession):
        self.user_repository = UserRepository(db)
        self.refresh_token_repository = RefreshTokenRepository(db)


    async def authenticate(self, credentials: LoginRequest):

        user = await self.user_repository.get_by_email(
            credentials.email
        )

        if not user or not verify_password(
            credentials.password,
            user.hashed_password
        ):
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        return user


    async def login(self, credentials: LoginRequest) -> TokenResponse:

        user = await self.authenticate(credentials)

        access_token = create_access_token(str(user.id))

        refresh_token = create_refresh_token()

        refresh_token_hash = hash_refresh_token(refresh_token)

        refresh_token_record = RefreshToken(
            user_id=user.id,
            token_hash=refresh_token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(
                days=settings.refresh_token_expire_days
            )
        )

        await self.refresh_token_repository.create(refresh_token_record)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
        )


    async def refresh(self, credentials: Refresh_Request) -> TokenResponse:

        token_hash = hash_refresh_token(credentials.refresh_token)

        refresh_token_record = await self.refresh_token_repository.get_by_hash(token_hash)

        if not refresh_token_record or not self.refresh_token_repository.is_valid(refresh_token_record):
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token",
            )

        access_token = create_access_token(
            str(refresh_token_record.user_id)
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=credentials.refresh_token
        )


    async def logout(self, credentials: LogoutRequest) -> None:

        token_hash = hash_refresh_token(credentials.refresh_token)

        refresh_token_record = await self.refresh_token_repository.get_by_hash(
            token_hash
        )

        if not refresh_token_record or not self.refresh_token_repository.is_valid(
            refresh_token_record
        ):
            raise HTTPException(
                status_code=HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token",
            )

        await self.refresh_token_repository.revoke(refresh_token_record)


    async def register(self, credentials: RegisterRequest) -> dict:

        user_email = credentials.email
        user_first_name = credentials.first_name
        user_last_name = credentials.last_name
        user_password = credentials.password

        user = await self.user_repository.get_by_email(email=user_email)

        if user is not None:
            raise Exception("user already has account")

        password_hashed = hash_password(user_password)

        user_data = {
            "email": user_email,
            "first_name": user_first_name,
            "last_name": user_last_name,
            "hashed_password": password_hashed
        }

        user = await self.user_repository.create(user_data=user_data)

        access_token = create_access_token(str(user.id))
        refresh_token = create_refresh_token()
        refresh_token_hashed = hash_refresh_token(refresh_token)

        refresh_token_record = RefreshToken(
            user_id=user.id,
            token_hash=refresh_token_hashed,
            expires_at=datetime.now(timezone.utc) + timedelta(
                days=settings.refresh_token_expire_days
            )
        )

        await self.refresh_token_repository.create(refresh_token=refresh_token_record)

        return {
            "status": HTTP_201_CREATED,
            "access_token": access_token,
            "refresh_token": refresh_token
        }