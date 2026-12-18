"""Sharing & interoperability: STIX export, SIEM/SOAR/IDS feeds, connector push."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..integrations import connector_status
from ..integrations import siem as siem_export
from ..models import Indicator, Role, TLP, User
from ..security import audit
from ..security.anonymize import allowed_to_share, anonymize_indicator
from ..security.rbac import get_current_user, require_role
from ..standards.stix import to_bundle

router = APIRouter(prefix="/share", tags=["sharing"])


def _shareable_objects(db: Session, cross_community: bool = True) -> list[Indicator]:
    out = []
    for ind in db.query(Indicator).all():
        if allowed_to_share(ind.tlp, cross_community):
            out.append(ind)
    return out


def _as_dicts(indicators: list[Indicator], anonymize: bool) -> list[dict]:
    rows = []
    for i in indicators:
        d = {
            "type": i.type, "value": i.value, "description": i.description,
            "tlp": i.tlp.value, "confidence": i.confidence,
            "threat_score": i.threat_score, "tags": i.tags or [],
            "source_org": i.source_org,
        }
        rows.append(anonymize_indicator(d) if anonymize else d)
    return rows


@router.get("/stix")
def export_stix(anonymize: bool = True,
                user: User = Depends(require_role(Role.ANALYST)),
                db: Session = Depends(get_db)):
    """Export shareable indicators as a STIX 2.1 bundle."""
    indicators = _shareable_objects(db)
    bundle = to_bundle(indicators)
    audit.log(db, username=user.username, action="export_stix",
              detail=f"{len(indicators)} indicators")
    return bundle


@router.get("/siem/splunk", response_class=PlainTextResponse)
def export_splunk(user: User = Depends(require_role(Role.ANALYST)),
                  db: Session = Depends(get_db)):
    rows = _as_dicts(_shareable_objects(db), anonymize=False)
    audit.log(db, username=user.username, action="export_siem", detail="splunk")
    return siem_export.to_splunk_lookup(rows)


@router.get("/siem/suricata", response_class=PlainTextResponse)
def export_suricata(user: User = Depends(require_role(Role.ANALYST)),
                    db: Session = Depends(get_db)):
    rows = _as_dicts(_shareable_objects(db), anonymize=False)
    audit.log(db, username=user.username, action="export_ids", detail="suricata")
    return siem_export.to_suricata_rules(rows)


@router.post("/siem/soar", response_class=PlainTextResponse)
def export_soar(payload: dict,
                user: User = Depends(require_role(Role.ANALYST)),
                db: Session = Depends(get_db)):
    title = payload.get("event", "dark-tisp export")
    rows = _as_dicts(_shareable_objects(db), anonymize=True)
    return siem_export.to_soar_payload(title, rows)


@router.get("/connectors")
def connectors(user: User = Depends(get_current_user)):
    return connector_status()


@router.post("/push/{target}")
def push_to_connector(target: str,
                      user: User = Depends(require_role(Role.ANALYST)),
                      db: Session = Depends(get_db)):
    """Push shareable (anonymized) indicators to an external platform."""
    rows = _as_dicts(_shareable_objects(db), anonymize=True)
    target = target.lower()
    try:
        if target == "misp":
            from ..integrations.misp import push_event
            ref = push_event("DARK-TISP shared indicators", rows)
        elif target == "opencti":
            from ..integrations.opencti import push_bulk
            ref = str(push_bulk(rows))
        elif target == "thehive":
            from ..integrations.thehive import create_case
            ref = create_case("DARK-TISP shared indicators",
                              "Auto-shared from DARK-TISP", rows)
        elif target == "elastic":
            from ..integrations.elastic import index_indicators
            ref = str(index_indicators(rows))
        else:
            raise HTTPException(status_code=404, detail=f"Unknown target '{target}'")
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    audit.log(db, username=user.username, action="connector_push",
              resource=target, detail=f"{len(rows)} indicators")
    return {"target": target, "pushed": len(rows), "reference": ref}
