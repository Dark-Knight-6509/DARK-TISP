"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from .models import Role, TLP


# ---------- Auth ----------
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    mfa_required: bool = False        # enrolled: send the 6-digit code
    mfa_setup_required: bool = False  # not enrolled: use setup_token to enrol first
    setup_token: str = ""


class LoginRequest(BaseModel):
    username: str
    password: str
    mfa_code: str | None = None


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    email: EmailStr
    password: str = Field(min_length=12)
    role: Role = Role.VIEWER
    org_id: str = "DEMO"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str
    role: Role
    org_id: str
    mfa_enabled: bool
    is_active: bool


# ---------- Indicators ----------
class IndicatorCreate(BaseModel):
    type: str | None = None  # auto-detected if omitted
    value: str
    description: str = ""
    sensitive_context: str | None = None
    tlp: TLP = TLP.AMBER
    confidence: int = Field(default=50, ge=0, le=100)
    tags: list[str] = Field(default_factory=list)


class IndicatorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    uuid: str
    type: str
    value: str
    description: str
    tlp: TLP
    confidence: int
    threat_score: float
    source_org: str
    trust_score: int
    tags: list[str]
    is_anonymized: bool
    stix_id: str | None
    first_seen: datetime
    last_seen: datetime


class EventCreate(BaseModel):
    title: str
    description: str = ""
    tlp: TLP = TLP.AMBER
    threat_level: int = Field(default=3, ge=1, le=4)
    indicators: list[IndicatorCreate] = Field(default_factory=list)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    uuid: str
    title: str
    description: str
    tlp: TLP
    threat_level: int
    source_org: str
    created_at: datetime


# ---------- Analysis ----------
class Correlation(BaseModel):
    indicator_a: str
    indicator_b: str
    reason: str
    strength: float


class AnalysisReport(BaseModel):
    total_indicators: int
    correlations: list[Correlation]
    top_tags: dict[str, int]
    emerging_types: dict[str, int]
    high_threat: list[IndicatorOut]
