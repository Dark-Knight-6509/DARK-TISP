# 🛡️ DARK-TISP — Threat Intelligence Sharing Platform

**DARK-TISP** is a secure, modular, open-source **Threat Intelligence Sharing
Platform (TISP)**. It lets multiple organisations exchange cyber threat
intelligence (IOCs, events, context) under strong access controls, trust
models, encryption and standards-based interoperability — and it bridges to the
wider open-source CTI ecosystem (**MISP, OpenCTI, TheHive/Cortex, Elastic
Stack** and remote **TAXII** feeds).

> Built for the project *"Implementing Security Measures within a Threat
> Intelligence Sharing Platform."* See [`docs/`](docs/) for the full set of
> deliverables and [`report/`](report/) for the slide report.

---

## ✨ What DARK-TISP does

| Capability | How |
|---|---|
| **Secure data sharing** | TLP-based policy, trust-scored sharing groups, anonymization on egress |
| **Access control** | JWT auth, **RBAC** (admin / analyst / contributor / viewer), **MFA (TOTP)** |
| **Encryption** | **AES-256-GCM** for sensitive fields at rest; **TLS** in transit (reverse proxy) |
| **Automated analysis** | Threat scoring, correlation (shared tags / events / networks / domains), trend detection |
| **Ingestion & normalization** | Auto-detect & refang IOCs; CSV / plain-text / STIX bulk import |
| **Standards & interoperability** | **STIX 2.1** export, built-in **TAXII 2.1** server, SIEM/SOAR/IDS feeds |
| **Integrations** | Connectors for MISP, OpenCTI, TheHive/Cortex, Elastic Stack |
| **Monitoring & reporting** | Audit log, suspicious-login detection, interactive analytics dashboard |

---

## 🚀 Quick start (local, 2 minutes)

Requires **Python 3.10+**.

```powershell
# 1. Get into the project
cd D:\CLAUDE\DARK-TISP

# 2. Create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install the core
pip install -r requirements.txt
pip install -e .

# 4. Generate secrets and create your .env
copy .env.example .env
python -m dark_tisp.cli keygen        # paste the two printed lines into .env

# 5. Seed demo users + threat data
python -m dark_tisp.cli seed

# 6. Run it
python -m dark_tisp.cli run
```

Or use the launcher, which runs the server in the background on this PC only.
Add `D:\CLAUDE\DARK-TISP\bin` to your PATH once, then from any folder:

```powershell
dark-tisp start       # start in the background
dark-tisp open        # open the dashboard
dark-tisp status      # server state and configuration
dark-tisp logs        # recent log lines
dark-tisp stop        # stop it
```

Open **http://localhost:8080/ui** and sign in with a demo account:

| Username | Password | Role |
|---|---|---|
| `admin` | `Admin!Passw0rd!` | admin |
| `analyst` | `Analyst!Passw0rd!` | analyst |
| `contributor` | `Contrib!Passw0rd!` | contributor |
| `viewer` | `Viewer!Passw0rd!` | viewer |

**MFA is required for every account.** The first sign-in shows a QR code:

1. Install [Aegis](https://getaegis.app) (free, open source, Android). Any other TOTP app also works.
2. In Aegis tap **+**, then **Scan QR code**, and save the entry.
3. Type the 6-digit code on the sign-in page and press **Turn on MFA**.

Each account has its own entry in Aegis. Lost phone: `dark-tisp reset-mfa <username>`.

> API docs (OpenAPI/Swagger) are at **http://localhost:8080/docs**.
> **The demo passwords are public.** Create new accounts and disable these before any real use.

---

## 🐳 Run with Docker

```powershell
copy .env.example .env
python -m dark_tisp.cli keygen        # paste secrets into .env
docker compose up --build             # dashboard at http://localhost:8080/ui
```

Add HTTPS (TLS in transit) with the bundled reverse proxy:

```powershell
docker compose --profile tls up --build   # https://localhost
```

---

## 🔌 Enabling integrations

The core runs with **no** external platform. To bridge to the CTI ecosystem:

```powershell
pip install -r requirements-integrations.txt
```

Then set the relevant `*_URL` / `*_KEY` variables in `.env` and check status:

```powershell
python -m dark_tisp.cli status
```

Reference compose definitions for the external platforms live in
[`docker-compose.integrations.yml`](docker-compose.integrations.yml). See
[`docs/05-integration-manuals.md`](docs/05-integration-manuals.md) for the
full wiring guide.

---

## 🧱 Architecture

```
          ┌────────────────────────── DARK-TISP core ──────────────────────────┐
 Analysts │  Web dashboard (SPA)     REST API (FastAPI)      TAXII 2.1 server   │
   &  ────┼─────────────┬───────────────────┬─────────────────────┬────────────┤
 Partners │   Security  │   Ingestion &     │    Automated         │ Standards  │
          │  (RBAC/MFA/ │  Normalization    │    Analysis engine   │ (STIX 2.1) │
          │  AES-256)   │                   │  (score/correlate)   │            │
          └──────┬──────┴─────────┬─────────┴──────────┬──────────┴─────┬──────┘
                 │                │                    │                │
            PostgreSQL       Connectors ───────────────┴──── SIEM / SOAR / IDS
            / SQLite       (MISP, OpenCTI, TheHive, Elastic, remote TAXII)
```

Full diagrams and data-flow: [`docs/01-architecture-deployment.md`](docs/01-architecture-deployment.md).

---

## 📁 Repository layout

```
dark_tisp/            # the platform package
  security/           # auth, MFA, RBAC, AES-256 crypto, anonymization, audit
  ingestion/          # normalization & bulk feeds
  analysis/           # scoring, correlation, trend detection
  standards/          # STIX 2.1 + TAXII 2.1 server/client
  integrations/       # MISP / OpenCTI / TheHive / Elastic / SIEM connectors
  api/                # REST routers
  templates/ static/  # web dashboard
docs/                 # all project deliverables (architecture, DSA, guides…)
report/               # PowerPoint slide report
deploy/               # reverse-proxy (TLS) config
tests/                # test suite
```

---

## 🧪 Tests

```powershell
pip install pytest
pytest -q
```

---

## 📜 License

Apache-2.0. Bundled/interoperating projects keep their own licenses.
