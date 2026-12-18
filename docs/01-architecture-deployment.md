# Deliverable 1 — Architecture & Deployment Documentation

**Platform:** DARK-TISP (Threat Intelligence Sharing Platform)
**Version:** 1.1.0
**Audience:** Platform engineers, SOC architects, deployment teams

---

## 1. Overview

DARK-TISP is a secure, modular platform that lets multiple organisations
exchange cyber threat intelligence (CTI) under strong access controls, trust
models, encryption and standards-based interoperability. It provides a
self-contained **core** (so the platform runs on its own) and a set of
**connectors** that bridge to the recommended open-source ecosystem — MISP,
OpenCTI, TheHive/Cortex, Elastic Stack and remote TAXII feeds.

### Design principles
- **Modular** — ingestion, analysis, sharing, security and visualization are
  independent packages that can scale and evolve separately.
- **Secure by default** — RBAC + MFA, AES-256 at rest, TLS in transit,
  audit logging, TLP-driven sharing, anonymization on egress.
- **Standards-first** — STIX 2.1 data model, TAXII 2.1 distribution, so any
  compliant tool can consume DARK-TISP feeds.
- **Open-source only** — every component is free and open-source.

---

## 2. Logical architecture

```
                        ┌───────────────────────────────────────────┐
  Analysts / Partners   │                 DARK-TISP                  │
  ───────────────────▶  │                                           │
     (HTTPS / TLS)       │   ┌─────────────┐     ┌────────────────┐  │
                         │   │ Web Dashboard│     │  TAXII 2.1     │  │
                         │   │   (SPA)      │     │  Server        │  │
                         │   └──────┬──────┘     └───────┬────────┘  │
                         │          │                    │           │
                         │   ┌──────▼────────────────────▼────────┐  │
                         │   │          REST API (FastAPI)         │  │
                         │   └──┬────────┬─────────┬──────────┬────┘  │
                         │      │        │         │          │       │
                         │ ┌────▼───┐ ┌──▼─────┐ ┌─▼───────┐ ┌▼─────┐ │
                         │ │Security│ │Ingest &│ │Automated│ │Share │ │
                         │ │RBAC/MFA│ │Normal- │ │Analysis │ │/STIX │ │
                         │ │AES-256 │ │ ize    │ │Engine   │ │      │ │
                         │ └────┬───┘ └──┬─────┘ └─┬───────┘ └┬─────┘ │
                         │      └────────┴────┬────┴──────────┘       │
                         │                    │                       │
                         │             ┌──────▼───────┐               │
                         │             │  Data store  │               │
                         │             │ PostgreSQL / │               │
                         │             │   SQLite     │               │
                         │             └──────┬───────┘               │
                         └────────────────────┼───────────────────────┘
                                               │  Connectors
             ┌──────────────┬──────────────────┼───────────────┬──────────────┐
             ▼              ▼                  ▼               ▼              ▼
          ┌──────┐     ┌────────┐         ┌─────────┐    ┌─────────┐    ┌──────────┐
          │ MISP │     │OpenCTI │         │ TheHive │    │ Elastic │    │SIEM/SOAR │
          │      │     │        │         │ /Cortex │    │  Stack  │    │ /IDS     │
          └──────┘     └────────┘         └─────────┘    └─────────┘    └──────────┘
```

### Module responsibilities

| Module (package) | Responsibility |
|---|---|
| `security/` | JWT auth, TOTP MFA, RBAC, AES-256-GCM crypto, anonymization, audit |
| `ingestion/` | Normalize/refang IOCs, auto-detect type, CSV/plain-text bulk import |
| `analysis/` | Threat scoring, correlation, trend/pattern detection |
| `standards/` | STIX 2.1 serialization, TAXII 2.1 server + remote client |
| `integrations/` | Connectors to MISP, OpenCTI, TheHive, Elastic, SIEM/SOAR/IDS |
| `api/` | REST routers (auth, indicators, analysis, sharing, admin) |
| `templates/` + `static/` | Single-page analytics dashboard |

---

## 3. Data-flow diagram (submission → analysis → sharing)

```
  (1) SUBMIT                (2) NORMALIZE            (3) ENRICH/SCORE
  Analyst/API/feed  ─────▶  ingestion.normalize ──▶  analysis.score_indicator
  IOC + context             (type detect, refang)    (confidence×trust+tags)
        │                                                    │
        │                                                    ▼
        │                                           (4) STORE (encrypted
        │                                               sensitive fields,
        │                                               AES-256-GCM)
        │                                                    │
        ▼                                                    ▼
  (7) AUDIT LOG   ◀───────────────────────────────  (5) CORRELATE
  every action                                        analysis.correlate
                                                             │
                                                             ▼
                                                     (6) SHARE (policy gate)
                                                     TLP check → anonymize →
                                                     STIX bundle / TAXII /
                                                     connector push / SIEM feed
```

**Policy gate (step 6):** TLP:RED never leaves the originating community;
TLP:AMBER is community-only; TLP:GREEN/WHITE may cross communities. On egress,
source identity and embedded PII are stripped or pseudonymized.

---

## 4. Deployment topologies

### 4.1 Single-node demo (evaluation / training)
- SQLite backend, no external platforms.
- One process: `python -m dark_tisp.cli run`.
- Use for the multi-organisation **simulation** before production rollout.

### 4.2 Production (recommended)
- **PostgreSQL** backend (durable, concurrent).
- **Caddy reverse proxy** terminating **TLS** (HTTPS) in front of the app.
- DARK-TISP container(s) behind the proxy; horizontal scaling via multiple
  API replicas sharing the database.
- External CTI platforms (MISP/OpenCTI/TheHive/ELK) on their own hosts,
  reached via connectors over authenticated HTTPS.

```
Internet ──TLS──▶ Caddy (443) ──▶ DARK-TISP API (xN) ──▶ PostgreSQL
                                        │
                                        └─▶ Connectors ─▶ MISP / OpenCTI /
                                                          TheHive / Elastic
```

### 4.3 Container orchestration
- `docker-compose.yml` — core stack (db + app + optional TLS proxy).
- `docker-compose.integrations.yml` — reference definitions for the external
  platforms, enabled per profile (`--profile misp|opencti|thehive|elk`).
- For large multi-org deployments, port the compose services to Kubernetes
  (Deployment + Service + Ingress + Secret + PVC) — the images are the same.

---

## 5. Scalability & availability

| Concern | Approach |
|---|---|
| Large data volumes | PostgreSQL with indexed `type`/`value`/`timestamp` columns; move search to Elastic connector for very large corpora |
| Throughput | Stateless API — run N replicas behind the proxy; JWT means no server session affinity |
| Multi-organisation | Every record carries `source_org`; sharing groups + trust scores partition visibility |
| Resilience | DB backups/replication; containers are disposable and re-seed idempotently |
| Standards distribution | TAXII 2.1 endpoint lets partners *pull* on their own schedule, decoupling load |

---

## 6. Deployment checklist

- [ ] `python -m dark_tisp.cli keygen` → set `DARKTISP_JWT_SECRET` and
      `DARKTISP_DATA_ENCRYPTION_KEY` in `.env`.
- [ ] Set `DARKTISP_ENV=production` and a PostgreSQL `DARKTISP_DATABASE_URL`.
- [ ] Put the app behind TLS (`docker compose --profile tls up`).
- [ ] Change/disable all demo accounts; create real accounts with least
      privilege (see Deliverable 3).
- [ ] Set `DARKTISP_REQUIRE_MFA=true` and enrol MFA for every account.
- [ ] Configure connectors and run `python -m dark_tisp.cli status` to verify.
- [ ] Agree data-sharing policies with all participants (see Deliverable 2)
      **before** go-live.
- [ ] Run the multi-org simulation and the test suite (`pytest`).

See also: [README.md](../README.md), Deliverable 3 (configuration), Deliverable
5 (integrations).
