# Deliverable 6 — Reporting Dashboards

**Platform:** DARK-TISP
**Modules:** web dashboard (`templates/`, `static/`), `api/routes_analysis.py`,
`api/routes_admin.py`
**Audience:** Analysts, SOC managers

DARK-TISP provides an interactive analytics dashboard plus exportable reports
so teams can see sharing trends, threat severity and source reliability at a
glance and feed numbers into external reporting.

---

## 1. Accessing the dashboard

Open **`http://localhost:8080/ui`** (or your HTTPS URL) and sign in. The UI is
a single-page app (Chart.js) that talks to the REST API with your JWT; what you
can see/do depends on your **role** (Deliverable 3).

Tabs: **Overview · Indicators · Analysis · Sharing · Admin** (Admin is visible
to admins only).

---

## 2. Overview tab (at-a-glance KPIs)

**Stat cards:** total indicators, events, high-threat count, distinct IOC types.

**Charts** (from `GET /analysis/stats`):

| Chart | Shows | Why it matters |
|---|---|---|
| Indicators by Type (doughnut) | IP / domain / hash / URL / … mix | Coverage & data composition |
| TLP Distribution (doughnut) | White/Green/Amber/Red split, TLP-coloured | Shareability & sensitivity |
| Threat Severity (bar) | low / medium / high buckets | Where to focus response |
| Top Tags (bar) | most common tags | Dominant threats/campaigns |

---

## 3. Indicators tab (operational view)

- **Submit** an indicator (value, description, tags, TLP, confidence) —
  contributor role and up.
- **Search** indicators live (substring match on value).
- **Table** shows type, value, TLP pill, confidence, **threat score**
  (colour-coded high/med/low), tags and source org.

---

## 4. Analysis tab (automated analysis report)

**Run Automated Analysis** executes the engine (Deliverable 4) and shows:
- summary cards (analyzed, correlations, high-threat, distinct tags);
- a **correlations table** (indicator A ↔ indicator B, reason, strength).

---

## 5. Sharing tab (distribution & reporting exports)

- **Download STIX 2.1 Bundle** — standards export (JSON).
- **Splunk Lookup (CSV)** — SIEM-ready lookup table.
- **Suricata/Snort Rules** — IDS signatures.
- **Connectors table** — install/config status + per-target **Push**.
- The **TAXII 2.1 feed URL** for partners to subscribe.

These double as **exportable reports** for management and for ingestion by
other tools.

---

## 6. Admin tab (monitoring & activity)

For admins (`GET /admin/monitoring`, `GET /admin/audit`):

- **Monitoring cards (last 24h):** events, **failed logins**, **alerts**,
  warnings — highlighted red when non-zero (suspicious-behaviour detection).
- **Audit log table:** timestamp, user, action, resource, severity pill — the
  immutable-by-convention record used for incident investigation and
  compliance evidence (Deliverable 7).

---

## 7. Source-reliability reporting

Source credibility is modelled by the **trust score** on each sharing group
(0–100) and carried onto indicators (`trust_score`). It:
- weights the automated **threat score** (higher-trust sources count more);
- lets managers report on which communities/sources produce actionable,
  high-quality intel;
- feeds the governance process (trust-score adjustments, Deliverable 2 §D.4).

---

## 8. Programmatic & scheduled reporting

Build custom/periodic reports from the same APIs:

```powershell
# daily snapshot (jq optional)
curl -s -H "Authorization: Bearer <TOKEN>" http://localhost:8080/analysis/stats
```

Example scheduled report script (`scripts/daily_report.py`):
```python
import json, datetime
from dark_tisp.database import SessionLocal, init_db
from dark_tisp.analysis.engine import build_report

init_db(); db = SessionLocal()
r = build_report(db)
snapshot = {
    "date": datetime.date.today().isoformat(),
    "total": r["total_indicators"],
    "correlations": len(r["correlations"]),
    "top_tags": r["top_tags"],
    "emerging_types": r["emerging_types"],
    "high_threat": [f"{i.type}:{i.value}" for i in r["high_threat"]],
}
print(json.dumps(snapshot, indent=2))
db.close()
```
Schedule it (Task Scheduler/cron) to email or post daily metrics.

---

## 9. Richer visualization with Kibana (optional)

For long-term trend dashboards over very large corpora, push to the Elastic
connector (Deliverable 5 §4) and build Kibana dashboards (threat score over
time, type/tag trends, per-org contribution). DARK-TISP's built-in dashboard
remains the real-time operational view.

See also: Deliverable 4 (the engine behind the numbers), Deliverable 7
(audit log as compliance evidence).
