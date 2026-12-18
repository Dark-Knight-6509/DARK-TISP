"""Automated analysis engine.

Implements three capabilities called for in the project brief:

  1. Threat scoring   — weighted score from confidence, source trust,
                         tag severity and freshness.
  2. Correlation      — link indicators that share tags, events, or belong
                         to the same /24 network or parent domain.
  3. Trend detection  — surface top tags, emerging indicator types and the
                         current set of high-threat indicators.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..models import Indicator

# Tags that raise the computed threat score.
_SEVERE_TAGS = {
    "apt": 25, "ransomware": 25, "c2": 20, "malware": 15, "exploit": 15,
    "phishing": 10, "botnet": 15, "trojan": 12, "critical": 20,
}


def score_indicator(ind: Indicator) -> float:
    """Return a 0-100 threat score for an indicator."""
    # Base: confidence weighted by source trust.
    base = 0.6 * ind.confidence + 0.4 * ind.trust_score
    # Tag severity bonus.
    bonus = sum(_SEVERE_TAGS.get(str(t).lower(), 0) for t in (ind.tags or []))
    # Freshness: decay over 90 days.
    last = ind.last_seen or ind.created_at or datetime.now(timezone.utc)
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    age_days = (datetime.now(timezone.utc) - last).days
    freshness = max(0.0, 1.0 - age_days / 90.0)
    score = (base + bonus) * (0.7 + 0.3 * freshness)
    return round(min(100.0, score), 2)


def _net24(value: str) -> str | None:
    parts = value.split(".")
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        return ".".join(parts[:3]) + ".0/24"
    return None


def _parent_domain(value: str) -> str | None:
    bits = value.split(".")
    return ".".join(bits[-2:]) if len(bits) >= 2 else None


def correlate(indicators: list[Indicator], max_pairs: int = 200) -> list[dict]:
    """Find correlations between indicators."""
    results: list[dict] = []
    n = len(indicators)
    for i in range(n):
        for j in range(i + 1, n):
            a, b = indicators[i], indicators[j]
            reason = None
            strength = 0.0

            shared = set(map(str.lower, a.tags or [])) & set(map(str.lower, b.tags or []))
            if shared:
                reason = f"shared tags: {', '.join(sorted(shared))}"
                strength = min(1.0, 0.3 + 0.2 * len(shared))
            elif a.event_id and a.event_id == b.event_id:
                reason = "same threat event"
                strength = 0.7
            elif a.type == "ip-addr" and b.type == "ip-addr":
                if _net24(a.value) and _net24(a.value) == _net24(b.value):
                    reason = f"same /24 network ({_net24(a.value)})"
                    strength = 0.5
            elif a.type == "domain" and b.type == "domain":
                if _parent_domain(a.value) and _parent_domain(a.value) == _parent_domain(b.value):
                    reason = f"same parent domain ({_parent_domain(a.value)})"
                    strength = 0.5

            if reason:
                results.append({
                    "indicator_a": f"{a.type}:{a.value}",
                    "indicator_b": f"{b.type}:{b.value}",
                    "reason": reason,
                    "strength": round(strength, 2),
                })
                if len(results) >= max_pairs:
                    return results
    return results


def build_report(db: Session, recent_days: int = 30) -> dict:
    """Produce a platform-wide automated analysis report."""
    indicators = db.query(Indicator).all()

    # Refresh threat scores.
    for ind in indicators:
        ind.threat_score = score_indicator(ind)
    db.commit()

    correlations = correlate(indicators)

    tag_counter: Counter = Counter()
    for ind in indicators:
        tag_counter.update(str(t).lower() for t in (ind.tags or []))

    since = datetime.now(timezone.utc) - timedelta(days=recent_days)
    type_counter: Counter = Counter()
    for ind in indicators:
        created = ind.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if created >= since:
            type_counter.update([ind.type])

    high = sorted(
        [i for i in indicators if i.threat_score >= 70],
        key=lambda x: x.threat_score,
        reverse=True,
    )[:20]

    return {
        "total_indicators": len(indicators),
        "correlations": correlations,
        "top_tags": dict(tag_counter.most_common(10)),
        "emerging_types": dict(type_counter.most_common(10)),
        "high_threat": high,
    }
