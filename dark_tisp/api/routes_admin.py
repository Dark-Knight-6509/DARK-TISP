"""Administration: users, sharing groups, audit log & monitoring."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AuditLog, Role, SharingGroup, User
from ..schemas import UserCreate, UserOut
from ..security import audit, auth, mfa
from ..security.rbac import require_role

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, admin: User = Depends(require_role(Role.ADMIN)),
                db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=409, detail="Username already exists")
    user = User(
        username=body.username,
        email=body.email,
        hashed_password=auth.hash_password(body.password),
        role=body.role,
        org_id=body.org_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    audit.log(db, username=admin.username, action="user_created",
              resource=body.username, detail=f"role={body.role.value}")
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(admin: User = Depends(require_role(Role.ADMIN)),
               db: Session = Depends(get_db)):
    return db.query(User).all()


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, payload: dict,
                admin: User = Depends(require_role(Role.ADMIN)),
                db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if "is_active" in payload:
        user.is_active = bool(payload["is_active"])
    if "role" in payload:
        user.role = Role(payload["role"])
    if payload.get("mfa_enabled") is False:     # lost phone: user enrols again
        mfa.reset(user)
        audit.log(db, username=admin.username, action="mfa_reset",
                  resource=user.username, severity="warn")
    db.commit()
    db.refresh(user)
    audit.log(db, username=admin.username, action="user_updated",
              resource=user.username, severity="warn")
    return user


@router.get("/audit")
def audit_log(limit: int = 100, admin: User = Depends(require_role(Role.ADMIN)),
              db: Session = Depends(get_db)):
    rows = (db.query(AuditLog).order_by(AuditLog.timestamp.desc())
            .limit(limit).all())
    return [{"timestamp": r.timestamp.isoformat(), "username": r.username,
             "action": r.action, "resource": r.resource, "detail": r.detail,
             "source_ip": r.source_ip, "severity": r.severity} for r in rows]


@router.get("/monitoring")
def monitoring(admin: User = Depends(require_role(Role.ADMIN)),
               db: Session = Depends(get_db)):
    """Suspicious-behaviour summary over the last 24h."""
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    recent = db.query(AuditLog).filter(AuditLog.timestamp >= since).all()
    alerts = [r for r in recent if r.severity == "alert"]
    warns = [r for r in recent if r.severity == "warn"]
    failed = [r for r in recent if r.action == "login_failed"]
    return {
        "window_hours": 24,
        "events": len(recent),
        "alerts": len(alerts),
        "warnings": len(warns),
        "failed_logins": len(failed),
        "recent_alerts": [
            {"timestamp": r.timestamp.isoformat(), "username": r.username,
             "action": r.action, "detail": r.detail}
            for r in alerts[-10:]
        ],
    }


@router.post("/sharing-groups", status_code=201)
def create_group(payload: dict, admin: User = Depends(require_role(Role.ADMIN)),
                 db: Session = Depends(get_db)):
    group = SharingGroup(
        name=payload["name"],
        description=payload.get("description", ""),
        trust_score=int(payload.get("trust_score", 50)),
        member_orgs=payload.get("member_orgs", []),
    )
    db.add(group)
    db.commit()
    db.refresh(group)
    audit.log(db, username=admin.username, action="sharing_group_created",
              resource=group.name)
    return {"id": group.id, "name": group.name, "trust_score": group.trust_score,
            "member_orgs": group.member_orgs}


@router.get("/sharing-groups")
def list_groups(admin: User = Depends(require_role(Role.ADMIN)),
                db: Session = Depends(get_db)):
    return [{"id": g.id, "name": g.name, "description": g.description,
             "trust_score": g.trust_score, "member_orgs": g.member_orgs}
            for g in db.query(SharingGroup).all()]
