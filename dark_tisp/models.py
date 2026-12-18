"""SQLAlchemy ORM models for DARK-TISP."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    """RBAC roles, ordered from most to least privileged."""

    ADMIN = "admin"            # full control, user & policy management
    ANALYST = "analyst"        # run analysis, share, manage own org data
    CONTRIBUTOR = "contributor"  # submit indicators only
    VIEWER = "viewer"          # read-only access


class TLP(str, enum.Enum):
    """Traffic Light Protocol sharing designations."""

    WHITE = "white"
    GREEN = "green"
    AMBER = "amber"
    RED = "red"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.VIEWER)
    org_id: Mapped[str] = mapped_column(String(64), default="DEMO", index=True)
    # TOTP secret, stored AES-256-GCM encrypted at rest
    mfa_secret_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class SharingGroup(Base):
    """A trust community. Trust score models source credibility (0-100)."""

    __tablename__ = "sharing_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    trust_score: Mapped[int] = mapped_column(Integer, default=50)
    # JSON list of org_ids that belong to this sharing group
    member_orgs: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Event(Base):
    """A threat event / report grouping one or more indicators."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), default=_uuid, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    tlp: Mapped[TLP] = mapped_column(Enum(TLP), default=TLP.AMBER)
    threat_level: Mapped[int] = mapped_column(Integer, default=3)  # 1 high .. 4 undef
    source_org: Mapped[str] = mapped_column(String(64), default="DEMO", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    indicators: Mapped[list["Indicator"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )


class Indicator(Base):
    """An Indicator of Compromise (IOC)."""

    __tablename__ = "indicators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uuid: Mapped[str] = mapped_column(String(36), default=_uuid, unique=True, index=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("events.id"), nullable=True)

    type: Mapped[str] = mapped_column(String(32), index=True)   # normalized type
    value: Mapped[str] = mapped_column(String(1024), index=True)  # normalized value
    description: Mapped[str] = mapped_column(Text, default="")
    # Sensitive analyst context / source identity, AES-256-GCM encrypted at rest
    sensitive_context_enc: Mapped[str | None] = mapped_column(Text, nullable=True)

    tlp: Mapped[TLP] = mapped_column(Enum(TLP), default=TLP.AMBER)
    confidence: Mapped[int] = mapped_column(Integer, default=50)   # 0-100
    threat_score: Mapped[float] = mapped_column(Float, default=0.0)  # computed
    source_org: Mapped[str] = mapped_column(String(64), default="DEMO", index=True)
    trust_score: Mapped[int] = mapped_column(Integer, default=50)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    is_anonymized: Mapped[bool] = mapped_column(Boolean, default=False)
    stix_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    event: Mapped["Event | None"] = relationship(back_populates="indicators")


class AuditLog(Base):
    """Immutable-by-convention activity log for monitoring & compliance."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, index=True
    )
    username: Mapped[str] = mapped_column(String(64), default="system", index=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    resource: Mapped[str] = mapped_column(String(128), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    source_ip: Mapped[str] = mapped_column(String(64), default="")
    severity: Mapped[str] = mapped_column(String(16), default="info")  # info/warn/alert
