"""Password hashing and JWT access tokens."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from passlib.context import CryptContext

from ..config import settings

# pbkdf2_sha256 is pure-python and avoids native build issues across platforms.
_pwd = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(password: str) -> str:
    return _pwd.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _pwd.verify(password, hashed)
    except Exception:  # noqa: BLE001
        return False


def create_access_token(subject: str, role: str, org_id: str,
                        extra: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "role": role,
        "org": org_id,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "iss": "dark-tisp",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_mfa_setup_token(subject: str, role: str, org_id: str) -> str:
    """Short-lived token that can only be used to enrol MFA (see rbac)."""
    return create_access_token(subject, role, org_id, {
        "mfa_pending": True,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
    })


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises jwt exceptions on failure."""
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        issuer="dark-tisp",
    )
