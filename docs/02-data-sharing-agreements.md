# Deliverable 2 — Data Sharing Agreement Templates & Governance Framework

**Platform:** DARK-TISP
**Audience:** Legal, compliance, SOC leads, participating-organisation owners
**Status:** Template — adapt, have reviewed by counsel, and get all
participants to sign **before** the platform goes live.

> These templates are a starting point for a Threat Intelligence Sharing
> Agreement. They are **not** legal advice; have them reviewed by qualified
> counsel in your jurisdiction.

---

## Part A — Threat Intelligence Sharing Agreement (TISA) template

### 1. Parties
This Threat Intelligence Sharing Agreement ("Agreement") is entered into by the
organisations listed in **Schedule 1 (Participants)**, each a "Participant",
operating within the DARK-TISP platform ("Platform") governed by
**_________________________** ("Operator").

### 2. Purpose
Participants join to exchange cyber threat intelligence ("CTI") — indicators of
compromise, threat events, tactics, techniques and related context — to improve
collective detection and response. CTI shared under this Agreement is used
**solely for cybersecurity defence** and not for any other purpose.

### 3. Definitions
- **CTI / Shared Data** — any indicator, event, report or context submitted.
- **TLP** — the Traffic Light Protocol marking applied to each item.
- **Sharing Community** — a trust group of Participants (see §6).
- **Personal Data** — as defined by applicable law (e.g. GDPR Art. 4).

### 4. Traffic Light Protocol (handling rules)
All shared data carries a TLP marking that **binds** recipients:

| Marking | Meaning | Redistribution |
|---|---|---|
| **TLP:RED** | Named recipients only | Must not be shared beyond the originating exchange |
| **TLP:AMBER** | Limited distribution | Within the recipient's organisation / community only |
| **TLP:GREEN** | Community-wide | Within the sharing community; not public |
| **TLP:WHITE/CLEAR** | Unlimited | May be shared publicly, respecting copyright |

DARK-TISP **enforces** these rules technically (see Deliverable 3 §anonymization
and the sharing policy gate). Participants also agree to honour them
operationally.

### 5. Terms of use
Each Participant agrees to:
1. Submit CTI they are **lawfully entitled** to share.
2. Apply an accurate TLP marking and confidence to each submission.
3. Use received CTI **only** for cybersecurity defence.
4. **Not** attempt to re-identify anonymized sources.
5. **Not** re-share data in breach of its TLP marking.
6. Keep platform credentials secure and enable MFA.
7. Report suspected data misuse or compromise to the Operator without undue
   delay.

### 6. Trust model & sharing communities
- Participants belong to one or more **Sharing Communities** with an assigned
  **trust score** reflecting source credibility and vetting.
- Contribution and visibility rights are controlled by RBAC (see Deliverable 3).
- The Operator may adjust a Participant's trust score or suspend access for
  repeated low-quality or policy-violating submissions.

### 7. Data quality & liability
- CTI is provided **"as is"**, without warranty of accuracy or fitness.
- No Participant is liable for good-faith sharing of CTI later found
  inaccurate, except to the extent required by law.
- Participants validate CTI before acting on it (e.g. before blocking).

### 8. Personal data & privacy
- Participants **minimise** personal data in submissions; where unavoidable,
  it is pseudonymized/anonymized (see Part C and Deliverable 7).
- Processing is for the legitimate interest of network and information
  security (GDPR Recital 49). A Data Processing Addendum (Part B) applies where
  personal data is processed.

### 9. Term & termination
- This Agreement is effective from the last signature date and continues until
  terminated by a Participant on **___ days'** written notice.
- On termination, a Participant stops submitting and may retain previously
  received CTI only for defensive use, subject to TLP and law.

### 10. Governing law
This Agreement is governed by the laws of **_________________**. Disputes are
resolved by **_________________**.

**Schedule 1 — Participants:** _(org name, primary contact, sharing community,
effective date)_
**Signatures:** _(authorised signatory per Participant)_

---

## Part B — Data Processing Addendum (DPA) summary

Where CTI contains personal data, the following applies:

| Clause | Summary |
|---|---|
| Roles | Each Participant is an independent controller for data it submits; the Operator is a processor for platform hosting. |
| Lawful basis | Legitimate interest — network & information security. |
| Purpose limitation | Cybersecurity defence only. |
| Data minimisation | Only data necessary for the purpose; PII scrubbed/pseudonymized. |
| Security | AES-256 at rest, TLS in transit, RBAC, MFA, audit logging. |
| Sub-processors | Listed and approved; changes notified in advance. |
| Data-subject rights | Handled per Deliverable 7; requests routed to the submitting controller. |
| Breach notification | Operator notifies affected Participants without undue delay (≤72h where GDPR applies). |
| Retention & deletion | Per §Retention policy below. |
| International transfer | Appropriate safeguards (e.g. SCCs) where data leaves the EEA. |

---

## Part C — Privacy policy (platform)

1. **What we process** — account data (username, email, org, role, MFA secret —
   encrypted), submitted CTI, and audit logs of platform activity.
2. **Why** — to operate the sharing platform and secure it.
3. **Lawful basis** — legitimate interest in information security.
4. **Security** — encryption at rest/in transit, strict access control, MFA,
   monitoring. MFA secrets and sensitive context are AES-256-GCM encrypted.
5. **Sharing** — CTI is shared only per TLP and sharing-community membership;
   source identity is anonymized on cross-community egress.
6. **Retention** — accounts kept while active; CTI retained for its defensive
   usefulness (default review at **12 months**); audit logs retained for
   **≥12 months** for security and compliance.
7. **Your rights** — access, rectification, erasure and objection, exercised via
   the submitting controller; contact the Operator's DPO at **______________**.

---

## Part D — Governance framework

### D.1 Roles & bodies
| Body / role | Responsibility |
|---|---|
| **Steering Committee** | Membership decisions, policy, dispute resolution |
| **Platform Operator** | Runs the platform, security, availability, access |
| **Data Protection Officer (DPO)** | Privacy compliance, data-subject requests |
| **Org Admins** | Manage their own org's users and submissions |
| **Analysts / Contributors** | Produce and curate CTI |

### D.2 Onboarding a new Participant
1. Sign the TISA (Part A) and DPA (Part B).
2. Operator creates the org and an Org Admin account (least privilege).
3. Assign to sharing community/communities with an initial trust score.
4. Mandatory security setup: MFA enrolment, user training (Deliverable 8).

### D.3 Policy lifecycle
- Policies reviewed at least **annually** and after any major incident.
- Material changes require Steering Committee approval and Participant notice.

### D.4 Dispute & misuse handling
- Suspected misuse → Operator investigates using audit logs → Steering
  Committee decides remedy (warning, trust-score reduction, suspension).

### D.5 Mapping to platform controls
| Agreement clause | Enforced by |
|---|---|
| TLP handling (§4) | Sharing policy gate + anonymization (Deliverable 3) |
| Access & contribution rights (§6) | RBAC roles (Deliverable 3) |
| Security (§8, Part C) | AES-256, TLS, MFA, audit (Deliverables 1, 3) |
| Misuse detection (D.4) | Audit log + monitoring (Deliverable 6) |

See also: Deliverable 3 (RBAC & anonymization config), Deliverable 7
(compliance mapping to GDPR/ISO 27001/NIST).
