"""Indicator (IOC) submission, search and bulk ingestion."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..analysis.engine import score_indicator
from ..database import get_db
from ..ingestion import normalize_indicator
from ..ingestion.feeds import from_csv, from_plaintext
from ..models import Indicator, Role, TLP, User
from ..schemas import IndicatorCreate, IndicatorOut
from ..security import audit
from ..security.crypto import encrypt
from ..security.rbac import get_current_user, require_role

router = APIRouter(prefix="/indicators", tags=["indicators"])


def _persist(db: Session, data: IndicatorCreate, user: User) -> Indicator:
    t, v = normalize_indicator(data.value, data.type)
    ind = Indicator(
        type=t,
        value=v,
        description=data.description,
        sensitive_context_enc=encrypt(data.sensitive_context),
        tlp=data.tlp,
        confidence=data.confidence,
        tags=data.tags,
        source_org=user.org_id,
        trust_score=50,
    )
    ind.threat_score = score_indicator(ind)
    db.add(ind)
    db.commit()
    db.refresh(ind)
    return ind


@router.post("", response_model=IndicatorOut, status_code=201)
def create_indicator(body: IndicatorCreate,
                     user: User = Depends(require_role(Role.CONTRIBUTOR)),
                     db: Session = Depends(get_db)):
    ind = _persist(db, body, user)
    audit.log(db, username=user.username, action="indicator_created",
              resource=f"{ind.type}:{ind.value}")
    return ind


@router.get("", response_model=list[IndicatorOut])
def list_indicators(
    q: str | None = Query(None, description="substring match on value"),
    type: str | None = None,
    tlp: TLP | None = None,
    min_score: float = 0.0,
    limit: int = Query(100, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Indicator)
    if q:
        query = query.filter(Indicator.value.contains(q))
    if type:
        query = query.filter(Indicator.type == type)
    if tlp:
        query = query.filter(Indicator.tlp == tlp)
    if min_score:
        query = query.filter(Indicator.threat_score >= min_score)
    return query.order_by(Indicator.threat_score.desc()).limit(limit).all()


@router.get("/{indicator_id}", response_model=IndicatorOut)
def get_indicator(indicator_id: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    ind = db.get(Indicator, indicator_id)
    if not ind:
        raise HTTPException(status_code=404, detail="Indicator not found")
    return ind


@router.post("/bulk", response_model=dict)
def bulk_ingest(payload: dict,
                user: User = Depends(require_role(Role.ANALYST)),
                db: Session = Depends(get_db)):
    """Bulk-ingest indicators. Body: {"format": "text|csv", "data": "..."}."""
    fmt = (payload.get("format") or "text").lower()
    blob = payload.get("data", "")
    records = from_csv(blob) if fmt == "csv" else from_plaintext(blob)
    created = 0
    for rec in records:
        tlp = rec.get("tlp", "amber")
        ind = IndicatorCreate(
            type=rec.get("type"),
            value=rec["value"],
            description=rec.get("description", ""),
            tlp=TLP(tlp) if tlp in [t.value for t in TLP] else TLP.AMBER,
            confidence=rec.get("confidence", 50),
            tags=rec.get("tags", []),
        )
        _persist(db, ind, user)
        created += 1
    audit.log(db, username=user.username, action="bulk_ingest",
              detail=f"{created} indicators ({fmt})")
    return {"ingested": created, "format": fmt}


@router.delete("/{indicator_id}", status_code=204)
def delete_indicator(indicator_id: int,
                     user: User = Depends(require_role(Role.ANALYST)),
                     db: Session = Depends(get_db)):
    ind = db.get(Indicator, indicator_id)
    if not ind:
        raise HTTPException(status_code=404, detail="Indicator not found")
    db.delete(ind)
    db.commit()
    audit.log(db, username=user.username, action="indicator_deleted",
              resource=str(indicator_id), severity="warn")
