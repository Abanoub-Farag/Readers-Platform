import hashlib
import secrets
from datetime import timedelta

import jwt

from app.application.accounts.ports import Clock
from app.domain.accounts.exceptions import InvalidAccessToken


class JwtTokenProvider:
    def __init__(
        self,
        secret: str,
        algorithm: str,
        access_ttl: timedelta,
        clock: Clock,
    ) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._access_ttl = access_ttl
        self._clock = clock

    def create_access_token(self, subject: str) -> str:
        now = self._clock.now()
        payload = {
            "sub": subject,
            "iat": now,
            "exp": now + self._access_ttl,
            "type": "access",
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def read_access_subject(self, token: str) -> str:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
            )
        except jwt.PyJWTError as exc:
            raise InvalidAccessToken() from exc

        if payload.get("type") != "access" or not payload.get("sub"):
            raise InvalidAccessToken()

        return str(payload["sub"])

    def create_refresh_token(self) -> str:
        return secrets.token_urlsafe(64)

    def hash_refresh_token(self, token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
