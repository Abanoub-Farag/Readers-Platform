from dataclasses import dataclass
from datetime import datetime, timedelta

from app.application.accounts.ports import (
    Clock,
    PasswordHasher,
    RefreshTokenRepository,
    TokenProvider,
    UserRepository,
)
from app.domain.accounts.entities import RefreshToken, User
from app.domain.accounts.exceptions import (
    EmailAlreadyRegistered,
    InvalidAccessToken,
    InvalidCredentials,
    InvalidRefreshToken,
    RefreshTokenReuse,
)


@dataclass(frozen=True)
class AuthTokens:
    access_token: str
    refresh_token: str


class AuthenticationService:
    def __init__(
        self,
        users: UserRepository,
        refresh_tokens: RefreshTokenRepository,
        password_hasher: PasswordHasher,
        tokens: TokenProvider,
        clock: Clock,
        refresh_token_ttl: timedelta,
    ) -> None:
        self._users = users
        self._refresh_tokens = refresh_tokens
        self._passwords = password_hasher
        self._tokens = tokens
        self._clock = clock
        self._refresh_token_ttl = refresh_token_ttl

    async def register(
        self,
        email: str,
        first_name: str,
        last_name: str,
        password: str,
    ) -> AuthTokens:
        normalized_email = _normalize_email(email)
        if await self._users.get_by_email(normalized_email) is not None:
            raise EmailAlreadyRegistered()

        user = await self._users.add(
            User(
                email=normalized_email,
                first_name=first_name,
                last_name=last_name,
                hashed_password=self._passwords.hash(password),
            )
        )
        if user.id is None:
            raise RuntimeError("User id was not generated")

        return await self._issue_tokens(user.id)

    async def login(self, email: str, password: str) -> AuthTokens:
        user = await self._users.get_by_email(_normalize_email(email))
        password_hash = None if user is None else user.hashed_password
        password_matches = self._passwords.verify(password, password_hash)
        if user is None or user.id is None or not password_matches:
            raise InvalidCredentials()

        return await self._issue_tokens(user.id)

    async def refresh(self, refresh_token: str) -> AuthTokens:
        token_hash = self._tokens.hash_refresh_token(refresh_token)
        current = await self._refresh_tokens.get_by_hash_for_update(token_hash)
        now = self._clock.now()

        if current is None or current.id is None:
            raise InvalidRefreshToken()

        if current.was_revoked():
            await self._refresh_tokens.revoke_active_for_user(current.user_id, now)
            raise RefreshTokenReuse()

        if current.is_expired(now):
            raise InvalidRefreshToken()

        raw_successor = self._tokens.create_refresh_token()
        successor = await self._refresh_tokens.add(
            RefreshToken(
                user_id=current.user_id,
                token_hash=self._tokens.hash_refresh_token(raw_successor),
                expires_at=now + self._refresh_token_ttl,
            )
        )
        if successor.id is None:
            raise RuntimeError("Refresh token id was not generated")

        claimed = await self._refresh_tokens.claim_for_rotation(
            current.id,
            now,
            successor.id,
        )
        if not claimed:
            await self._discard_unclaimed_successor(
                current, token_hash, successor.id, now
            )

        return AuthTokens(
            access_token=self._tokens.create_access_token(str(current.user_id)),
            refresh_token=raw_successor,
        )

    async def logout(self, refresh_token: str) -> None:
        token_hash = self._tokens.hash_refresh_token(refresh_token)
        current = await self._refresh_tokens.get_by_hash_for_update(token_hash)
        now = self._clock.now()

        if (
            current is None
            or current.id is None
            or current.was_revoked()
            or current.is_expired(now)
        ):
            raise InvalidRefreshToken()

        await self._refresh_tokens.revoke(current.id, now)

    async def get_user_from_access_token(self, access_token: str) -> User:
        try:
            user_id = int(self._tokens.read_access_subject(access_token))
        except (TypeError, ValueError) as exc:
            raise InvalidAccessToken() from exc

        user = await self._users.get_by_id(user_id)
        if user is None or user.id is None:
            raise InvalidAccessToken()

        return user

    async def _issue_tokens(self, user_id: int) -> AuthTokens:
        now = self._clock.now()
        raw_refresh = self._tokens.create_refresh_token()
        await self._refresh_tokens.add(
            RefreshToken(
                user_id=user_id,
                token_hash=self._tokens.hash_refresh_token(raw_refresh),
                expires_at=now + self._refresh_token_ttl,
            )
        )
        return AuthTokens(
            access_token=self._tokens.create_access_token(str(user_id)),
            refresh_token=raw_refresh,
        )

    async def _discard_unclaimed_successor(
        self,
        current: RefreshToken,
        token_hash: str,
        successor_id: int,
        now: datetime,
    ) -> None:
        await self._refresh_tokens.revoke(successor_id, now)
        latest = await self._refresh_tokens.get_by_hash_for_update(token_hash)
        if latest is not None and latest.was_revoked():
            await self._refresh_tokens.revoke_active_for_user(current.user_id, now)
            raise RefreshTokenReuse()

        raise InvalidRefreshToken()


def _normalize_email(email: str) -> str:
    return email.strip().casefold()
