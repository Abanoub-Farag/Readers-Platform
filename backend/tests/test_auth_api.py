import asyncio
import hashlib
from datetime import UTC, datetime, timedelta

import jwt
from app.domain.accounts.entities import RefreshToken, User
from app.infrastructure.config import get_settings
from app.infrastructure.db.models import RefreshToken as RefreshTokenModel
from app.infrastructure.db.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from app.infrastructure.db.user_repository import SqlAlchemyUserRepository
from app.infrastructure.security.tokens import JwtTokenProvider
from sqlalchemy import select, update
from tests.test_authentication import FakeClock


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def _register(client, email: str = "reader@example.com") -> dict:
    response = await client.post(
        "/auth/register",
        json={
            "email": email,
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password": "password123",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_register_login_and_current_user(client) -> None:
    registered = await _register(client)

    me = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {registered['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "reader@example.com"

    login = await client.post(
        "/auth/login",
        json={"email": "Reader@Example.com", "password": "password123"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


async def test_register_rejects_duplicate_and_invalid_password(client) -> None:
    await _register(client)

    duplicate = await client.post(
        "/auth/register",
        json={
            "email": "reader@example.com",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password": "password123",
        },
    )
    assert duplicate.status_code == 409

    invalid = await client.post(
        "/auth/register",
        json={
            "email": "other@example.com",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password": "short",
        },
    )
    assert invalid.status_code == 422


async def test_login_rejects_invalid_credentials(client) -> None:
    await _register(client)

    unknown = await client.post(
        "/auth/login",
        json={"email": "missing@example.com", "password": "password123"},
    )
    wrong_password = await client.post(
        "/auth/login",
        json={"email": "reader@example.com", "password": "wrong-password"},
    )

    assert unknown.status_code == 401
    assert unknown.json()["detail"] == "Invalid email or password"
    assert wrong_password.status_code == 401
    assert wrong_password.json()["detail"] == unknown.json()["detail"]


async def test_refresh_rotation_logout_and_stored_hash(client, session_factory) -> None:
    registered = await _register(client)
    original = registered["refresh_token"]

    rotated = await client.post("/auth/refresh", json={"refresh_token": original})
    assert rotated.status_code == 200, rotated.text
    successor = rotated.json()["refresh_token"]
    assert successor != original

    async with session_factory() as session:
        rows = (await session.execute(select(RefreshTokenModel))).scalars().all()

    hashes = {row.token_hash for row in rows}
    assert _hash(original) in hashes
    assert _hash(successor) in hashes
    assert original not in hashes
    assert successor not in hashes
    assert all(len(row.token_hash) == 64 for row in rows)
    parent = next(row for row in rows if row.token_hash == _hash(original))
    assert parent.revoked_at is not None
    assert parent.replaced_by_id is not None

    logged_out = await client.post("/auth/logout", json={"refresh_token": successor})
    assert logged_out.status_code == 204
    assert logged_out.content == b""

    reused = await client.post("/auth/refresh", json={"refresh_token": successor})
    assert reused.status_code == 401


async def test_reuse_revokes_the_rotated_token(client) -> None:
    registered = await _register(client)
    rotated = await client.post(
        "/auth/refresh",
        json={"refresh_token": registered["refresh_token"]},
    )
    successor = rotated.json()["refresh_token"]

    reuse = await client.post(
        "/auth/refresh",
        json={"refresh_token": registered["refresh_token"]},
    )
    assert reuse.status_code == 401

    successor_refresh = await client.post(
        "/auth/refresh", json={"refresh_token": successor}
    )
    assert successor_refresh.status_code == 401


async def test_expired_refresh_token_is_rejected(client, session_factory) -> None:
    registered = await _register(client)
    login = await client.post(
        "/auth/login",
        json={"email": "reader@example.com", "password": "password123"},
    )
    active = login.json()["refresh_token"]

    async with session_factory() as session:
        await session.execute(
            update(RefreshTokenModel)
            .where(RefreshTokenModel.token_hash == _hash(registered["refresh_token"]))
            .values(expires_at=datetime.now(UTC) - timedelta(minutes=1))
        )
        await session.commit()

    expired = await client.post(
        "/auth/refresh",
        json={"refresh_token": registered["refresh_token"]},
    )
    assert expired.status_code == 401

    still_active = await client.post("/auth/refresh", json={"refresh_token": active})
    assert still_active.status_code == 200


async def test_access_token_validation(client) -> None:
    missing = await client.get("/auth/me")
    assert missing.status_code == 401

    registered = await _register(client)
    current = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {registered['access_token']}"},
    )
    assert current.status_code == 200

    settings = get_settings()
    expired_token = JwtTokenProvider(
        secret=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        access_ttl=timedelta(minutes=15),
        clock=FakeClock(datetime.now(UTC) - timedelta(hours=1)),
    ).create_access_token("1")
    expired = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401

    wrong_type = jwt.encode(
        {
            "sub": "1",
            "type": "refresh",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    rejected = await client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {wrong_type}"},
    )
    assert rejected.status_code == 401


async def test_concurrent_refresh_leaves_at_most_one_usable_token(client) -> None:
    registered = await _register(client)
    original = registered["refresh_token"]

    responses = await asyncio.gather(
        client.post("/auth/refresh", json={"refresh_token": original}),
        client.post("/auth/refresh", json={"refresh_token": original}),
    )
    assert all(response.status_code in {200, 401} for response in responses)

    issued = [
        response.json()["refresh_token"]
        for response in responses
        if response.status_code == 200
    ]
    follow_ups = await asyncio.gather(
        *[
            client.post("/auth/refresh", json={"refresh_token": token})
            for token in issued
        ]
    )
    assert sum(response.status_code == 200 for response in follow_ups) <= 1

    original_again = await client.post(
        "/auth/refresh", json={"refresh_token": original}
    )
    assert original_again.status_code == 401


async def test_rotation_claim_is_exclusive(session_factory) -> None:
    now = datetime.now(UTC)
    async with session_factory() as session:
        users = SqlAlchemyUserRepository(session)
        tokens = SqlAlchemyRefreshTokenRepository(session)
        user = await users.add(
            User(
                email="reader@example.com",
                first_name="Ada",
                last_name="Lovelace",
                hashed_password="hashed-password",
            )
        )
        current = await tokens.add(
            RefreshToken(
                user_id=user.id,
                token_hash="current",
                expires_at=now + timedelta(days=1),
            )
        )
        first = await tokens.add(
            RefreshToken(
                user_id=user.id,
                token_hash="first",
                expires_at=now + timedelta(days=1),
            )
        )
        second = await tokens.add(
            RefreshToken(
                user_id=user.id,
                token_hash="second",
                expires_at=now + timedelta(days=1),
            )
        )
        await session.commit()

    async def claim(successor_id: int) -> bool:
        async with session_factory() as session:
            repository = SqlAlchemyRefreshTokenRepository(session)
            claimed = await repository.claim_for_rotation(current.id, now, successor_id)
            await session.commit()
            return claimed

    results = await asyncio.gather(claim(first.id), claim(second.id))
    assert results.count(True) == 1
    assert results.count(False) == 1
