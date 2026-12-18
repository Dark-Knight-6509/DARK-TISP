"""Audit logging and lightweight suspicious-behaviour monitoring."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..models import AuditLog


def log(db: Session, *, username: str, action: str, resource: str = "",
        detail: str = "", source_ip: str = "", severity: str = "info") -> None:
    """Record an audit event."""
    entry = AuditLog(
        username=username,
        action=action,
        resource=resource,
        detail=detail,
        source_ip=source_ip,
        severity=severity,
    )
    db.add(entry)
    db.commit()


def detect_suspicious_logins(db: Session, username: str,
                             window_minutes: int = 10,
                             threshold: int = 5) -> bool:
    """Flag brute-force-style repeated login failures within a time window.

    Wrong MFA codes count too, so a known password does not allow code guessing.
    """
    since = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    count = (
        db.query(AuditLog)
        .filter(
            AuditLog.username == username,
            AuditLog.action.in_(("login_failed", "mfa_failed")),
            AuditLog.timestamp >= since,
        )
        .count()
    )
    return count >= threshold
