"""Role-Based Access Control: role hierarchy and FastAPI dependencies."""
from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Role, User
from . import auth

# Higher number => more privilege. Used for "at least this role" checks.
_RANK = {
    Role.VIEWER: 1,
    Role.CONTRIBUTOR: 2,
    Role.ANALYST: 3,
    Role.ADMIN: 4,
}

_bearer = HTTPBearer(auto_error=True)


def _user_from_token(creds: HTTPAuthorizationCredentials, db: Session) -> tuple[User, dict]:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = auth.decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise cred_exc
    user = db.query(User).filter(User.username == payload.get("sub")).first()
    if not user or not user.is_active:
        raise cred_exc
    return user, payload


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """Signed-in user. Refuses accounts that still have to set up MFA."""
    user, payload = _user_from_token(creds, db)
    if payload.get("mfa_pending") or (settings.require_mfa and not user.mfa_enabled):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="MFA setup required",
        )
    return user


def get_enrolling_user(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """User for the MFA enrolment endpoints only; also accepts a setup token."""
    user, _ = _user_from_token(creds, db)
    if user.mfa_enabled:
        # Otherwise a stolen token could replace the owner's authenticator.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MFA is already on. Ask an administrator to reset it.",
        )
    return user


def require_role(minimum: Role):
    """Dependency factory: require at least ``minimum`` role."""

    def _checker(user: User = Depends(get_current_user)) -> User:
        if _RANK[user.role] < _RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role '{minimum.value}' or higher",
            )
        return user

    return _checker


def can(user: User, minimum: Role) -> bool:
    return _RANK[user.role] >= _RANK[minimum]
