# Deliverable 4 — Automated Analysis Tools

**Platform:** DARK-TISP
**Module:** `dark_tisp/analysis/` (+ `dark_tisp/ingestion/`)
**Audience:** Analysts, detection engineers

DARK-TISP ships a configured automated-analysis engine that performs **threat
scoring**, **correlation** and **trend/pattern detection** over all ingested
indicators. This document explains how it works, how to run it, and how to tune
it.

---

## 1. Ingestion & normalization (feeds the analysis)

Before analysis, every indicator is normalized (`dark_tisp/ingestion/`):

- **Type auto-detection** — IP, domain, URL, email, MD5/SHA1/SHA256, CVE,
  filename, registry key.
- **Refang** — `hxxp://` → `http://`, `1.1.1[.]1` → `1.1.1.1`,
  `user[at]x[dot]com` → `user@x.com`.
- **Canonicalization** — lowercase hashes/domains, uppercase CVE IDs, strip
  trailing dots.

Bulk ingest (analyst role):
```
POST /indicators/bulk
{ "format": "text", "data": "1.1.1[.]1\nevil.com\n44d88612fea8a8f36de82e1278abb02f" }
# or  "format":"csv" with headers: value,type,description,tlp,confidence,tags
```

---

## 2. Threat scoring

`analysis.engine.score_indicator()` produces a **0–100** score:

```
base      = 0.6 × confidence + 0.4 × source_trust_score
tag_bonus = Σ severity weights of matched tags
freshness = 1 − (age_in_days / 90)        # clamped to [0,1]
score     = min(100, (base + tag_bonus) × (0.7 + 0.3 × freshness))
```

**Severity tag weights** (configurable in `engine.py`):

| Tag | Weight | Tag | Weight |
|---|---|---|---|
| apt | 25 | botnet | 15 |
| ransomware | 25 | malware | 15 |
| critical | 20 | exploit | 15 |
| c2 | 20 | trojan | 12 |
| | | phishing | 10 |

Scores drive the dashboard severity buckets (low / medium / high) and the
"high-threat" watchlist. Re-scoring happens automatically whenever the analysis
report is generated.

---

## 3. Correlation engine

`analysis.engine.correlate()` links indicators that are likely part of the same
activity. Current rules and their strengths:

| Relationship | Example | Strength |
|---|---|---|
| **Shared tags** | two IOCs both tagged `apt,c2` | 0.3 + 0.2·(#shared), ≤1.0 |
| **Same threat event** | IOCs grouped in one event | 0.7 |
| **Same /24 network** | `185.220.101.45` ↔ `185.220.101.77` | 0.5 |
| **Same parent domain** | `login.evil.example` ↔ `cdn.evil.example` | 0.5 |

Output is a list of `{indicator_a, indicator_b, reason, strength}` pairs,
surfaced on the dashboard's **Analysis** tab and via the API.

---

## 4. Trend / pattern detection

`analysis.engine.build_report()` returns a platform-wide report:

- `total_indicators` — corpus size.
- `correlations` — all discovered links (capped for performance).
- `top_tags` — most common tags across the corpus (theme detection).
- `emerging_types` — indicator-type counts over the last **30 days**
  (what's trending now).
- `high_threat` — indicators scoring ≥ 70, ranked.

---

## 5. Running the analysis

### 5.1 API / dashboard
```
GET /analysis/report     # analyst role — full correlation + trend report
GET /analysis/stats      # any authenticated user — dashboard aggregates
```
Dashboard: **Analysis → Run Automated Analysis**.

### 5.2 Script (headless / scheduled)
Create `scripts/run_analysis.py`:
```python
from dark_tisp.database import SessionLocal, init_db
from dark_tisp.analysis.engine import build_report

init_db()
db = SessionLocal()
report = build_report(db)
print("Indicators:", report["total_indicators"])
print("Correlations:", len(report["correlations"]))
print("Top tags:", report["top_tags"])
print("High threat:", [f"{i.type}:{i.value} ({i.threat_score})" for i in report["high_threat"]])
db.close()
```
Run on a schedule (Windows Task Scheduler / cron) to refresh scores and emit
alerts into your SIEM.

---

## 6. Tuning & extending

| To change… | Edit |
|---|---|
| Score formula / weights | `_SEVERE_TAGS` and `score_indicator()` in `engine.py` |
| New correlation rule | add a branch in `correlate()` (e.g. ASN, JA3, registrant) |
| Trend window | `recent_days` argument to `build_report()` |
| New IOC type / detection | `dark_tisp/ingestion/normalize.py` regex table |

**Extension ideas** (hooks are in place): enrichment via Cortex analyzers
(TheHive connector), ML clustering of campaigns, sightings decay, and
confidence reconciliation across sources.

---

## 7. Validation

Unit tests for scoring, normalization and correlation inputs live in
`tests/test_core.py`; the end-to-end `/analysis/report` path is covered in
`tests/test_api.py`. Run `pytest -q`.

See also: Deliverable 6 (how results are visualized), Deliverable 5 (pushing
results to SIEM/SOAR/IDS).
