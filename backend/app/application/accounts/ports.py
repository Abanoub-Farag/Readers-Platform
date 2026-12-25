from datetime import datetime
from typing import Protocol

from app.domain.accounts.entities import RefreshToken, User


class UserRepository(Protocol):
    async def get_by_email(self, email: str) -> User | None: ...

    async def get_by_id(self, user_id: int) -> User | None: ...

    async def add(self, user: User) -> User: ...


class RefreshTokenRepository(Protocol):
    async def add(self, token: RefreshToken) -> RefreshToken: ...

    async def get_by_hash_for_update(self, token_hash: str) -> RefreshToken | None: ...

    async def claim_for_rotation(
        self,
        token_id: int,
        revoked_at: datetime,
        replaced_by_id: int,
    ) -> bool: ...

    async def revoke(self, token_id: int, revoked_at: datetime) -> None: ...

    async def revoke_active_for_user(
        self, user_id: int, revoked_at: datetime
    ) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password: str, password_hash: str | None) -> bool: ...


class TokenProvider(Protocol):
    def create_access_token(self, subject: str) -> str: ...

    def read_access_subject(self, token: str) -> str: ...

    def create_refresh_token(self) -> str: ...

    def hash_refresh_token(self, token: str) -> str: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
