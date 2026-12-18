"""Authentication: login, MFA enrolment, current-user."""
from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import User
from ..schemas import LoginRequest, Token, UserOut
from ..security import audit, auth, mfa
from ..security.rbac import get_current_user, get_enrolling_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


@router.post("/login", response_model=Token)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    user = db.query(User).filter(User.username == body.username).first()

    if audit.detect_suspicious_logins(db, body.username):
        audit.log(db, username=body.username, action="login_blocked",
                  detail="too many failed attempts", source_ip=ip, severity="alert")
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="Account temporarily locked. Try again later.")

    if not user or not auth.verify_password(body.password, user.hashed_password):
        audit.log(db, username=body.username, action="login_failed",
                  source_ip=ip, severity="warn")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid username or password")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Account disabled")

    # MFA gate
    if user.mfa_enabled:
        if not body.mfa_code:
            return Token(access_token="", mfa_required=True)
        secret = mfa.decrypt_secret(user.mfa_secret_enc)
        if not mfa.verify(secret or "", body.mfa_code):
            audit.log(db, username=user.username, action="mfa_failed",
                      source_ip=ip, severity="warn")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Invalid MFA code")

    elif settings.require_mfa:
        audit.log(db, username=user.username, action="mfa_setup_required", source_ip=ip)
        return Token(access_token="", mfa_setup_required=True,
                     setup_token=auth.create_mfa_setup_token(
                         user.username, user.role.value, user.org_id))

    token = auth.create_access_token(user.username, user.role.value, user.org_id)
    audit.log(db, username=user.username, action="login_success", source_ip=ip)
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/mfa/setup")
def mfa_setup(user: User = Depends(get_enrolling_user), db: Session = Depends(get_db)):
    """Generate a TOTP secret + QR code for enrolment (not yet enabled)."""
    secret = mfa.new_secret()
    user.mfa_secret_enc = mfa.encrypt_secret(secret)
    db.commit()
    uri = mfa.provisioning_uri(user.username, secret)
    qr_b64 = base64.b64encode(mfa.qr_png(uri)).decode("ascii")
    return {"provisioning_uri": uri, "qr_png_base64": qr_b64, "secret": secret,
            "note": "Scan in Aegis (or any TOTP app), then POST /auth/mfa/enable with a code."}


@router.post("/mfa/enable")
def mfa_enable(payload: dict, user: User = Depends(get_enrolling_user),
               db: Session = Depends(get_db)):
    """Confirm enrolment by verifying one code, then switch MFA on."""
    secret = mfa.decrypt_secret(user.mfa_secret_enc)
    if not secret:
        raise HTTPException(status_code=400, detail="Run /auth/mfa/setup first")
    if not mfa.verify(secret, str(payload.get("code", ""))):
        raise HTTPException(status_code=400, detail="Invalid code")
    user.mfa_enabled = True
    db.commit()
    audit.log(db, username=user.username, action="mfa_enabled")
    return {"status": "mfa_enabled",
            "access_token": auth.create_access_token(user.username, user.role.value, user.org_id)}


@router.get("/policy")
def policy():
    return {"require_mfa": settings.require_mfa,
            "access_token_minutes": settings.access_token_minutes}
