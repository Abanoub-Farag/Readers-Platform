from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.accounts.entities import RefreshToken
from app.infrastructure.db.models import RefreshToken as RefreshTokenModel


class SqlAlchemyRefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token: RefreshToken) -> RefreshToken:
        row = RefreshTokenModel(
            user_id=token.user_id,
            token_hash=token.token_hash,
            expires_at=token.expires_at,
            revoked_at=token.revoked_at,
            replaced_by_id=token.replaced_by_id,
        )
        self._session.add(row)
        await self._session.flush()
        return _to_entity(row)

    async def get_by_hash_for_update(self, token_hash: str) -> RefreshToken | None:
        statement = select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash == token_hash
        )
        if self._session.get_bind().dialect.name == "postgresql":
            statement = statement.with_for_update()

        result = await self._session.execute(statement)
        row = result.scalar_one_or_none()
        return None if row is None else _to_entity(row)

    async def claim_for_rotation(
        self,
        token_id: int,
        revoked_at: datetime,
        replaced_by_id: int,
    ) -> bool:
        """Revoke the current token only if it is still active.

        The conditional update is the atomic rotation step. Combined with
        SELECT FOR UPDATE on PostgreSQL, concurrent refreshes of the same
        token cannot both claim it.
        """
        result = await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.id == token_id,
                RefreshTokenModel.revoked_at.is_(None),
                RefreshTokenModel.expires_at > revoked_at,
            )
            .values(revoked_at=revoked_at, replaced_by_id=replaced_by_id)
            .execution_options(synchronize_session="fetch")
        )
        if result.rowcount == 1:
            return True
        if result.rowcount == 0:
            return False

        row = await self._session.get(RefreshTokenModel, token_id)
        return (
            row is not None
            and row.replaced_by_id == replaced_by_id
            and row.revoked_at is not None
        )

    async def revoke(self, token_id: int, revoked_at: datetime) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.id == token_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
            .execution_options(synchronize_session="fetch")
        )

    async def revoke_active_for_user(self, user_id: int, revoked_at: datetime) -> None:
        await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
            .execution_options(synchronize_session="fetch")
        )


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def _to_entity(row: RefreshTokenModel) -> RefreshToken:
    revoked_at = None if row.revoked_at is None else _as_utc(row.revoked_at)
    created_at = None if row.created_at is None else _as_utc(row.created_at)
    return RefreshToken(
        id=row.id,
        user_id=row.user_id,
        token_hash=row.token_hash,
        expires_at=_as_utc(row.expires_at),
        revoked_at=revoked_at,
        replaced_by_id=row.replaced_by_id,
        created_at=created_at,
    )
