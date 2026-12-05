from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounts.models.refresh_token import RefreshToken


class RefreshTokenRepository:

    def __init__(self, db: AsyncSession):
        self.db = db


    async def create(self, refresh_token: RefreshToken) -> RefreshToken:

        try: 
            self.db.add(refresh_token)
            await self.db.commit()
            await self.db.refresh(refresh_token)

            return refresh_token

        except Exception:
            await self.db.rollback()
            raise


    async def get_by_hash(self, token_hash: str) -> RefreshToken:

        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash
            )
        )

        return result.scalar_one_or_none()


    async def revoke(self, refresh_token: RefreshToken) -> RefreshToken:

        try:
            refresh_token.revoked_at = datetime.now(timezone.utc)

            await self.db.commit()
            await self.db.refresh(refresh_token)

            return refresh_token

        except Exception:
            await self.db.rollback()
            raise


    def is_valid(self, refresh_token: RefreshToken) -> bool:

        now = datetime.now(timezone.utc)

        return (
            refresh_token.revoked_at is None
            and refresh_token.expires_at > now
        )