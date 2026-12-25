class AuthenticationError(Exception):
    """Base class for authentication failures."""


class EmailAlreadyRegistered(AuthenticationError):
    """Raised when registration uses an email that already has an account."""


class InvalidCredentials(AuthenticationError):
    """Raised when email or password does not match an account."""


class InvalidRefreshToken(AuthenticationError):
    """Raised when a refresh token is missing, expired, or otherwise unusable."""


class RefreshTokenReuse(AuthenticationError):
    """Raised when a revoked refresh token is presented again."""


class InvalidAccessToken(AuthenticationError):
    """Raised when an access token is missing, expired, or malformed."""
