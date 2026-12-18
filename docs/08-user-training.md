# Deliverable 8 — User Training Guide

**Platform:** DARK-TISP
**Audience:** All users — viewers, contributors, analysts, admins
**Goal:** Submit, search, analyse, share and collaborate on threat intelligence
confidently and safely.

---

## 1. Getting started

### 1.1 Sign in
1. Open the platform URL (e.g. `https://tisp.example.org` or
   `http://localhost:8080/ui`).
2. Enter your **username** and **password**.
3. Enter the **6-digit code** from Aegis. The first time, set up MFA as below.

### 1.2 Set up MFA with Aegis (first sign-in)
1. Install **Aegis** on your Android phone (any other TOTP app also works).
2. Sign in with your username and password. A QR code is shown.
3. In Aegis tap **+**, choose **Scan QR code** and save the entry.
4. Type the 6-digit code on the page and press **Turn on MFA**.
> Protect Aegis with a password and keep a backup of it. Never share codes or
> your password. If you lose your phone, ask an administrator to reset your MFA.

### 1.3 Know your role
| Your role | You can |
|---|---|
| **Viewer** | Browse indicators and dashboards |
| **Contributor** | + Submit indicators |
| **Analyst** | + Run analysis, bulk import, export & share, push to tools |
| **Admin** | + Manage users, sharing groups, view audit & monitoring |

---

## 2. Submitting threat intelligence

### 2.1 Single indicator (dashboard)
1. Go to the **Indicators** tab.
2. In **Submit Indicator**, paste the IOC value — you do **not** need to pick
   the type; DARK-TISP auto-detects it and refangs defanged values
   (`1.1.1[.]1`, `hxxp://…`).
3. Add a short **description** and **tags** (e.g. `apt,c2,phishing`).
4. Choose the **TLP** (how widely it may be shared) and a **confidence**.
5. Click **Add Indicator**.

**Choosing TLP correctly** (important — it controls sharing):

| TLP | Use when | Effect in DARK-TISP |
|---|---|---|
| RED | Highly sensitive, named recipients only | Never leaves your community |
| AMBER | Limited, need-to-know | Community-only |
| GREEN | Useful to the whole community | Shareable within community |
| WHITE | Safe to share widely | Can cross communities / be public |

**Tagging tips:** reuse consistent tags — they power correlation and trend
detection. High-severity tags (`apt`, `ransomware`, `c2`, `critical`) raise the
automated threat score.

### 2.2 Bulk import (analyst)
Use `POST /indicators/bulk`:
- **Plain text** — one IOC per line.
- **CSV** — headers `value,type,description,tlp,confidence,tags`
  (tags separated by `|`).

---

## 3. Searching & reading indicators

- **Indicators** tab → type in the **search box** to filter by value (live).
- Each row shows: type, value, **TLP pill**, confidence, **threat score**
  (red ≥70, amber 40–69, grey <40), tags and source org.
- API search:
  `GET /indicators?q=evil.com&type=domain&min_score=70&tlp=amber`.

**Reading the threat score:** it combines confidence, source trust, severity
tags and freshness. Treat ≥70 as priority for action; still **validate** before
blocking.

---

## 4. Running automated analysis (analyst)

1. Go to the **Analysis** tab → **Run Automated Analysis**.
2. Review the summary cards and the **correlations table** — it shows which
   indicators are linked and why (shared tags, same event, same /24 network,
   same parent domain).
3. Use correlations to pivot: related IOCs often belong to one campaign.

---

## 5. Sharing & exporting (analyst)

**Sharing** tab:
- **Download STIX 2.1 Bundle** — give partners a standards file.
- **Splunk Lookup (CSV)** / **Suricata-Snort Rules** — drop straight into your
  SIEM/IDS.
- **Connectors → Push** — send to MISP, OpenCTI, TheHive or Elastic (if
  configured).
- Share the **TAXII feed URL** so partners can auto-pull.

DARK-TISP automatically **anonymizes** cross-community shares (removes source
identity and PII) and **blocks TLP:RED** from leaving — but you are still
responsible for marking data correctly.

---

## 6. Collaboration & incident coordination

- **Events** group related indicators into a single campaign/report — use them
  to tell a coherent story.
- **Push to TheHive** turns shared intel into an incident-response **case** with
  observables your team can work and enrich (Cortex analyzers).
- **SOAR payloads** let you trigger automated playbooks (block, notify,
  enrich).
- Agree with partners, per the **Data Sharing Agreement** (Deliverable 2), how
  quickly and in what form you coordinate on high-severity items.

---

## 7. Security do's and don'ts

**Do**
- Protect Aegis with a password; keep your password long and unique.
- Mark TLP and confidence accurately.
- Validate intel before acting on it.
- Report anything suspicious (odd logins, data that looks mis-shared).

**Don't**
- Share credentials or MFA codes.
- Re-share data against its TLP marking.
- Try to re-identify an anonymized source.
- Submit intel you aren't entitled to share.

---

## 8. Quick reference

| I want to… | Where |
|---|---|
| See the big picture | **Overview** tab |
| Add an IOC | **Indicators** tab → Submit |
| Find an IOC | **Indicators** tab → search |
| Find linked IOCs | **Analysis** tab → Run |
| Give partners a file | **Sharing** tab → STIX / CSV / rules |
| Send to MISP/OpenCTI/TheHive/Elastic | **Sharing** tab → Push |
| Manage users / see audit | **Admin** tab (admins) |
| API playground | `/docs` |

---

## 9. Training exercise (hands-on, uses demo data)

After `python -m dark_tisp.cli seed`:
1. Sign in as **analyst** (`analyst` / `Analyst!Passw0rd!`).
2. Submit `malware-c2[.]example` tagged `apt,c2`, TLP:AMBER.
3. Run **Analysis** — find the correlation to the seeded APT29 indicators.
4. Download the **STIX bundle** and open it to see the standards format.
5. Sign in as **viewer** and confirm you **cannot** submit (RBAC in action).

> Change all demo passwords before any real use (Deliverable 3).

See also: Deliverable 3 (admin setup), Deliverable 6 (dashboard details).
