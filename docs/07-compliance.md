# Deliverable 7 — Compliance Documentation

**Platform:** DARK-TISP
**Audience:** Compliance officers, auditors, DPO, security governance
**Scope:** Mapping of DARK-TISP processes & controls to **GDPR**, **ISO/IEC
27001:2022** and the **NIST Cybersecurity Framework (CSF 2.0)**, plus audit
checklists.

> This is implementation evidence and a self-assessment aid, not a certification
> or legal advice. Use it to prepare for formal audits.

---

## 1. GDPR mapping

CTI occasionally contains personal data (e.g. an attacker email, a victim IP).
Processing basis: **legitimate interest in network & information security**
(Recital 49).

| GDPR requirement | How DARK-TISP addresses it | Evidence |
|---|---|---|
| Art. 5(1)(c) Data minimisation | PII scrubbed; sensitive context dropped on egress | `security/anonymize.py` |
| Art. 5(1)(f) Integrity & confidentiality | AES-256-GCM at rest, TLS in transit, RBAC, MFA | `security/crypto.py`, `deploy/Caddyfile`, `security/rbac.py` |
| Art. 25 Data protection by design & default | Secure defaults (MFA on, TLP:AMBER default, least-privilege roles) | `config.py`, Deliverable 3 |
| Art. 30 Records of processing | Audit log of all actions | `models.AuditLog`, `/admin/audit` |
| Art. 32 Security of processing | Encryption, access control, monitoring, brute-force lockout | Deliverables 1 & 3 |
| Art. 33/34 Breach notification | Monitoring + alerts enable ≤72h notification; DPA clause | `/admin/monitoring`, Deliverable 2 Part B |
| Art. 15–21 Data-subject rights | Requests routed to submitting controller; pseudonymization supports erasure | Deliverable 2 Parts B/C |
| Pseudonymisation (Art. 4(5)) | Deterministic source pseudonyms; reversible identity kept out of shared copies | `anonymize.pseudonymize()` |
| Int'l transfers (Ch. V) | TLP/community gating; SCCs where applicable | Deliverable 2 |

---

## 2. ISO/IEC 27001:2022 (Annex A) mapping

| Control | Area | DARK-TISP implementation |
|---|---|---|
| A.5.15 Access control | Org | RBAC (4 roles, hierarchical) |
| A.5.16 Identity management | Org | Unique accounts per user, per-org `org_id` |
| A.5.17 Authentication information | Org | Hashed passwords (pbkdf2), TOTP MFA secrets encrypted |
| A.5.10 Acceptable use | Org | Terms of use (Deliverable 2 §5) |
| A.5.34 Privacy & PII protection | Org | Anonymization, DPA, privacy policy |
| A.8.2 Privileged access rights | Tech | `admin` role gated; least privilege |
| A.8.5 Secure authentication | Tech | MFA, token expiry, login lockout |
| A.8.15 Logging | Tech | Audit log of all security-relevant events |
| A.8.16 Monitoring activities | Tech | Suspicious-login detection, 24h alert view |
| A.8.24 Use of cryptography | Tech | AES-256-GCM at rest, TLS 1.2+ in transit |
| A.8.26 Application security requirements | Tech | Input normalization/validation, RBAC on every route |
| A.5.19/5.20 Supplier & agreements | Org | Data Sharing Agreement + DPA (Deliverable 2) |
| A.5.7 Threat intelligence | Org | The platform **is** the structured threat-intelligence capability |

---

## 3. NIST Cybersecurity Framework (CSF 2.0) mapping

| Function | Outcome | DARK-TISP contribution |
|---|---|---|
| **GOVERN (GV)** | Policy, roles, oversight | Governance framework, roles, agreements (Deliverable 2) |
| **IDENTIFY (ID)** | Risk & asset context | Shared IOCs/events build situational awareness; trust scoring |
| **PROTECT (PR)** | Access control, data security | RBAC, MFA, AES-256, TLS, anonymization |
| **DETECT (DE)** | Anomalies & monitoring | Automated analysis, correlation, audit monitoring; IDS/SIEM feeds |
| **RESPOND (RS)** | Response & coordination | TheHive case creation, SOAR payloads, STIX/TAXII sharing |
| **RECOVER (RC)** | Resilience | DB backups, disposable containers, documented redeploy |

DARK-TISP most directly strengthens **PROTECT**, **DETECT** and **RESPOND**,
and underpins **GOVERN** through its agreements and RBAC.

---

## 4. Audit checklist (pre-assessment)

**Access & authentication**
- [ ] All demo accounts removed/disabled.
- [ ] Every account has a unique owner and least-privilege role.
- [ ] MFA enforced (`DARKTISP_REQUIRE_MFA=true`) and enrolled.
- [ ] Token expiry configured (`DARKTISP_ACCESS_TOKEN_MINUTES`).

**Cryptography**
- [ ] `DARKTISP_DATA_ENCRYPTION_KEY` set from a secure source; not default.
- [ ] TLS enabled in front of the app; HSTS present.
- [ ] DB storage and backups encrypted.

**Data protection & sharing**
- [ ] TLP markings reviewed; anonymization verified on egress.
- [ ] Signed Data Sharing Agreement + DPA on file for every Participant.
- [ ] Privacy policy published; DPO contact set.
- [ ] Retention schedule applied (CTI review, audit-log retention ≥12 months).

**Logging & monitoring**
- [ ] Audit log flowing and retained; time source synced.
- [ ] Monitoring reviewed regularly; alert thresholds tuned.
- [ ] Breach-notification runbook tested.

**Operations**
- [ ] Backups taken and restore tested.
- [ ] `pytest` green; `cli status` shows expected connectors.
- [ ] Change management & annual policy review scheduled.

---

## 5. Evidence locations (quick reference)

| Evidence | Where |
|---|---|
| Access control logic | `dark_tisp/security/rbac.py` |
| Encryption at rest | `dark_tisp/security/crypto.py` |
| Anonymization/PII scrubbing | `dark_tisp/security/anonymize.py` |
| Audit & monitoring | `dark_tisp/security/audit.py`, `/admin/audit`, `/admin/monitoring` |
| Agreements & privacy | Deliverable 2 |
| Config hardening | Deliverable 3, `.env.example` |

See also: Deliverable 2 (agreements), Deliverable 3 (controls config).
