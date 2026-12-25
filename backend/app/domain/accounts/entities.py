from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    email: str
    first_name: str
    last_name: str
    hashed_password: str
    id: int | None = None


@dataclass
class RefreshToken:
    user_id: int
    token_hash: str
    expires_at: datetime
    id: int | None = None
    revoked_at: datetime | None = None
    replaced_by_id: int | None = None
    created_at: datetime | None = None

    def is_expired(self, now: datetime) -> bool:
        return self.expires_at <= now

    def was_revoked(self) -> bool:
        return self.revoked_at is not None
