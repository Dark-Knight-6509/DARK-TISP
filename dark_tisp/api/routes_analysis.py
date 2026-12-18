"""Automated analysis & dashboard statistics endpoints."""
from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..analysis.engine import build_report
from ..database import get_db
from ..models import Indicator, Role, User
from ..schemas import AnalysisReport
from ..security import audit
from ..security.rbac import get_current_user, require_role

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.get("/report", response_model=AnalysisReport)
def analysis_report(user: User = Depends(require_role(Role.ANALYST)),
                    db: Session = Depends(get_db)):
    """Run the correlation + trend-detection engine across all indicators."""
    report = build_report(db)
    audit.log(db, username=user.username, action="analysis_run",
              detail=f"{len(report['correlations'])} correlations")
    return report


@router.get("/stats")
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Aggregated counts for the reporting dashboard charts."""
    indicators = db.query(Indicator).all()
    type_counts: Counter = Counter(i.type for i in indicators)
    tlp_counts: Counter = Counter(i.tlp.value for i in indicators)
    tag_counts: Counter = Counter(
        str(t).lower() for i in indicators for t in (i.tags or [])
    )
    buckets = {"low (0-39)": 0, "medium (40-69)": 0, "high (70-100)": 0}
    for i in indicators:
        if i.threat_score >= 70:
            buckets["high (70-100)"] += 1
        elif i.threat_score >= 40:
            buckets["medium (40-69)"] += 1
        else:
            buckets["low (0-39)"] += 1
    return {
        "total_indicators": len(indicators),
        "total_events": len({i.event_id for i in indicators if i.event_id}),
        "by_type": dict(type_counts.most_common()),
        "by_tlp": dict(tlp_counts),
        "top_tags": dict(tag_counts.most_common(8)),
        "threat_buckets": buckets,
        "high_threat_count": buckets["high (70-100)"],
    }
