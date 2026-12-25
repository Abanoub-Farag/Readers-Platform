import hashlib
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from app.application.accounts.authentication import AuthenticationService
from app.domain.accounts.entities import RefreshToken, User
from app.domain.accounts.exceptions import (
    EmailAlreadyRegistered,
    InvalidAccessToken,
    InvalidCredentials,
    InvalidRefreshToken,
    RefreshTokenReuse,
)
from app.infrastructure.security.password import Argon2PasswordHasher
from app.infrastructure.security.tokens import JwtTokenProvider


@dataclass
class FakeClock:
    current: datetime

    def now(self) -> datetime:
        return self.current


class InMemoryUsers:
    def __init__(self) -> None:
        self.users: dict[int, User] = {}
        self._next_id = 1

    async def get_by_email(self, email: str) -> User | None:
        for user in self.users.values():
            if user.email == email:
                return replace(user)
        return None

    async def get_by_id(self, user_id: int) -> User | None:
        user = self.users.get(user_id)
        return None if user is None else replace(user)

    async def add(self, user: User) -> User:
        if any(existing.email == user.email for existing in self.users.values()):
            raise EmailAlreadyRegistered()

        stored = replace(user, id=self._next_id)
        self._next_id += 1
        self.users[stored.id] = stored
        return replace(stored)


class InMemoryRefreshTokens:
    def __init__(self) -> None:
        self.tokens: dict[int, RefreshToken] = {}
        self._next_id = 1

    async def add(self, token: RefreshToken) -> RefreshToken:
        stored = replace(token, id=self._next_id)
        self._next_id += 1
        self.tokens[stored.id] = stored
        return replace(stored)

    async def get_by_hash_for_update(self, token_hash: str) -> RefreshToken | None:
        for token in self.tokens.values():
            if token.token_hash == token_hash:
                return replace(token)
        return None

    async def claim_for_rotation(
        self,
        token_id: int,
        revoked_at: datetime,
        replaced_by_id: int,
    ) -> bool:
        token = self.tokens.get(token_id)
        if (
            token is None
            or token.revoked_at is not None
            or token.expires_at <= revoked_at
        ):
            return False

        token.revoked_at = revoked_at
        token.replaced_by_id = replaced_by_id
        return True

    async def revoke(self, token_id: int, revoked_at: datetime) -> None:
        token = self.tokens.get(token_id)
        if token is not None and token.revoked_at is None:
            token.revoked_at = revoked_at

    async def revoke_active_for_user(self, user_id: int, revoked_at: datetime) -> None:
        for token in self.tokens.values():
            if token.user_id == user_id and token.revoked_at is None:
                token.revoked_at = revoked_at


class SequencedTokens:
    def __init__(self, clock: FakeClock) -> None:
        self._jwt = JwtTokenProvider(
            secret="test-secret",
            algorithm="HS256",
            access_ttl=timedelta(minutes=15),
            clock=clock,
        )
        self._next_refresh = 0

    def create_access_token(self, subject: str) -> str:
        return self._jwt.create_access_token(subject)

    def read_access_subject(self, token: str) -> str:
        return self._jwt.read_access_subject(token)

    def create_refresh_token(self) -> str:
        self._next_refresh += 1
        return f"refresh-{self._next_refresh}"

    def hash_refresh_token(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()


class FastPasswordHasher:
    def hash(self, password: str) -> str:
        return f"hash:{password}"

    def verify(self, password: str, password_hash: str | None) -> bool:
        if password_hash is None:
            return False
        return password_hash == self.hash(password)


def _service(
    clock: FakeClock | None = None,
) -> tuple[AuthenticationService, InMemoryUsers, InMemoryRefreshTokens, FakeClock]:
    clock = clock or FakeClock(datetime(2026, 12, 25, tzinfo=UTC))
    users = InMemoryUsers()
    refresh_tokens = InMemoryRefreshTokens()
    service = AuthenticationService(
        users=users,
        refresh_tokens=refresh_tokens,
        password_hasher=FastPasswordHasher(),
        tokens=SequencedTokens(clock),
        clock=clock,
        refresh_token_ttl=timedelta(days=1),
    )
    return service, users, refresh_tokens, clock


async def test_register_stores_password_and_refresh_hashes() -> None:
    service, users, refresh_tokens, _clock = _service()

    tokens = await service.register(
        "Reader@Example.com", "Ada", "Lovelace", "password123"
    )

    stored_user = next(iter(users.users.values()))
    assert stored_user.email == "reader@example.com"
    assert stored_user.hashed_password == "hash:password123"
    assert stored_user.hashed_password != "password123"
    assert tokens.refresh_token == "refresh-1"
    assert next(iter(refresh_tokens.tokens.values())).token_hash != tokens.refresh_token

    user = await service.get_user_from_access_token(tokens.access_token)
    assert user.email == "reader@example.com"


async def test_register_rejects_duplicate_email() -> None:
    service, _users, _refresh_tokens, _clock = _service()
    await service.register("reader@example.com", "Ada", "Lovelace", "password123")

    with pytest.raises(EmailAlreadyRegistered):
        await service.register("Reader@Example.com", "Ada", "Lovelace", "password123")


async def test_login_accepts_matching_credentials_and_email_case() -> None:
    service, _users, _refresh_tokens, _clock = _service()
    await service.register("reader@example.com", "Ada", "Lovelace", "password123")

    tokens = await service.login("Reader@Example.com", "password123")

    assert tokens.access_token
    assert tokens.refresh_token == "refresh-2"


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("missing@example.com", "password123"),
        ("reader@example.com", "wrong-password"),
    ],
)
async def test_login_rejects_invalid_credentials(email: str, password: str) -> None:
    service, _users, _refresh_tokens, _clock = _service()
    await service.register("reader@example.com", "Ada", "Lovelace", "password123")

    with pytest.raises(InvalidCredentials):
        await service.login(email, password)


async def test_refresh_rotates_and_rejects_the_previous_token() -> None:
    service, _users, refresh_tokens, _clock = _service()
    issued = await service.register(
        "reader@example.com", "Ada", "Lovelace", "password123"
    )

    rotated = await service.refresh(issued.refresh_token)

    assert rotated.refresh_token == "refresh-2"
    assert rotated.refresh_token != issued.refresh_token
    with pytest.raises(RefreshTokenReuse):
        await service.refresh(issued.refresh_token)

    stored = list(refresh_tokens.tokens.values())
    original = next(token for token in stored if token.replaced_by_id is not None)
    successor = next(token for token in stored if token.id == original.replaced_by_id)
    assert original.revoked_at is not None
    assert successor.revoked_at is not None


async def test_refresh_rejects_unknown_token() -> None:
    service, _users, _refresh_tokens, _clock = _service()

    with pytest.raises(InvalidRefreshToken):
        await service.refresh("missing-token")


async def test_expired_refresh_token_does_not_revoke_another_active_token() -> None:
    service, _users, _refresh_tokens, clock = _service()
    first = await service.register(
        "reader@example.com", "Ada", "Lovelace", "password123"
    )
    second = await service.login("reader@example.com", "password123")
    clock.current = clock.current + timedelta(days=2)

    with pytest.raises(InvalidRefreshToken):
        await service.refresh(first.refresh_token)

    rotated = await service.refresh(second.refresh_token)
    assert rotated.refresh_token == "refresh-3"


async def test_logout_revokes_refresh_token() -> None:
    service, _users, _refresh_tokens, _clock = _service()
    tokens = await service.register(
        "reader@example.com", "Ada", "Lovelace", "password123"
    )

    await service.logout(tokens.refresh_token)

    with pytest.raises(RefreshTokenReuse):
        await service.refresh(tokens.refresh_token)
    with pytest.raises(InvalidRefreshToken):
        await service.logout(tokens.refresh_token)


async def test_access_token_expiration_and_type_are_enforced() -> None:
    clock = FakeClock(datetime(2026, 12, 25, tzinfo=UTC))
    provider = JwtTokenProvider("test-secret", "HS256", timedelta(minutes=15), clock)
    expired = provider.create_access_token("1")
    clock.current = clock.current + timedelta(hours=1)

    with pytest.raises(InvalidAccessToken):
        provider.read_access_subject(expired)

    wrong_type = jwt.encode(
        {
            "sub": "1",
            "type": "refresh",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "test-secret",
        algorithm="HS256",
    )
    with pytest.raises(InvalidAccessToken):
        provider.read_access_subject(wrong_type)


async def test_argon2_hashes_and_rejects_mismatches() -> None:
    hasher = Argon2PasswordHasher()
    hashed = hasher.hash("password123")

    assert hashed != "password123"
    assert hashed.startswith("$argon2")
    assert hasher.verify("password123", hashed) is True
    assert hasher.verify("wrong-password", hashed) is False
    assert hasher.verify("password123", None) is False
