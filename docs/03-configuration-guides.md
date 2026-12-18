# Deliverable 3 — Configuration Guides

**Platform:** DARK-TISP
**Audience:** Administrators, SOC engineers
Covers: **RBAC setup · MFA · Encryption (AES-256 + TLS) · STIX/TAXII ·
Anonymization**

All commands assume you are in `D:\CLAUDE\DARK-TISP` with the virtual
environment active (`.\.venv\Scripts\Activate.ps1`).

---

## 1. Secrets & encryption keys

DARK-TISP needs two secrets. Generate them and paste into `.env`:

```powershell
python -m dark_tisp.cli keygen
```

This prints:
```
DARKTISP_JWT_SECRET=<48-byte url-safe token>
DARKTISP_DATA_ENCRYPTION_KEY=<base64 32-byte key>
```

| Variable | Used for |
|---|---|
| `DARKTISP_JWT_SECRET` | Signing JWT access tokens (HS256) |
| `DARKTISP_DATA_ENCRYPTION_KEY` | **AES-256-GCM** encryption of sensitive fields at rest |

> In production the app **refuses to start** without a real
> `DARKTISP_DATA_ENCRYPTION_KEY`. Rotate keys by re-encrypting data during a
> maintenance window; keep the previous key until migration completes.

---

## 2. Encryption at rest (AES-256-GCM)

Implemented in `dark_tisp/security/crypto.py`. The following are **always**
encrypted before they touch the database:

- Each user's **MFA/TOTP secret** (`users.mfa_secret_enc`).
- Each indicator's **sensitive context / source identity**
  (`indicators.sensitive_context_enc`).

Encrypted values are stored as `gcm$<base64(nonce|ciphertext|tag)>`. AES-GCM
provides confidentiality **and** integrity (tampering is detected on decrypt).

Verify encryption is active:
```powershell
python -c "from dark_tisp.security.crypto import encrypt,decrypt; t=encrypt('secret'); print(t[:4], decrypt(t))"
# -> gcm$ secret
```

**Field-level vs full-disk:** DARK-TISP encrypts sensitive fields at the
application layer. For defence in depth, also enable full-disk/volume
encryption on the database host and encrypted DB backups.

---

## 3. Encryption in transit (TLS)

The app speaks HTTP internally; terminate **TLS** at the bundled reverse proxy.

```powershell
docker compose --profile tls up --build
# HTTPS at https://localhost ; HTTP :80 redirects to HTTPS
```

For a public domain, edit [`deploy/Caddyfile`](../deploy/Caddyfile):
```
tisp.example.org {
    reverse_proxy dark-tisp:8080
}
```
Caddy auto-provisions Let's Encrypt certificates. Security headers (HSTS,
`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`) are preset.

---

## 4. Authentication & MFA

### 4.1 Policy
```ini
# .env
DARKTISP_REQUIRE_MFA=true
DARKTISP_ACCESS_TOKEN_MINUTES=30
```

With `DARKTISP_REQUIRE_MFA=true` (the default) an account without MFA gets no
access to data: a correct password only opens the MFA setup page. Restart the
server after changing this setting.

### 4.2 Set up MFA with Aegis (first sign-in)
1. Install Aegis on an Android phone (any other TOTP app also works).
2. Sign in on the dashboard. A QR code is shown.
3. In Aegis tap **+**, choose **Scan QR code** and save the entry.
4. Type the 6-digit code and press **Turn on MFA**.
5. Later sign-ins require username + password + 6-digit code.

API clients: `POST /auth/login` returns a `setup_token` (valid for 10 minutes,
setup only). Use it for `POST /auth/mfa/setup`, then `POST /auth/mfa/enable`
with `{"code":"123456"}`, which returns the access token.

### 4.3 Lost phone
MFA cannot be replaced by the user once it is on. To let a user enrol again:
- Administrator: `PATCH /admin/users/{id}` with `{"mfa_enabled": false}`.
- On the server, also for a locked-out administrator: `dark-tisp reset-mfa <username>`.

Both are written to the audit log. `dark-tisp status` lists accounts still
waiting for MFA setup.

Brute-force protection: **5 wrong passwords or MFA codes in 10 minutes** locks login attempts
and raises an audit **alert** (`dark_tisp/security/audit.py`).

---

## 5. RBAC setup

Four roles, least-privilege by design (`dark_tisp/security/rbac.py`):

| Role | Can do | Typical holder |
|---|---|---|
| **viewer** | Read indicators & dashboards | Partner read-only user |
| **contributor** | + Submit indicators | Automated feeds, junior analysts |
| **analyst** | + Run analysis, bulk ingest, export/share, push to connectors | SOC analysts |
| **admin** | + Manage users, sharing groups, audit, monitoring | Org admins / operators |

Roles are **hierarchical** — each includes the ones below it.

### 5.1 Create users (admin only)
```powershell
# Get an admin token first (POST /auth/login). Then:
curl -s -X POST http://localhost:8080/admin/users ^
  -H "Authorization: Bearer <ADMIN_TOKEN>" -H "Content-Type: application/json" ^
  --data "{""username"":""jdoe"",""email"":""jdoe@org.example"",""password"":""ChangeMe!Longer12"",""role"":""analyst"",""org_id"":""ORG-A""}"
```

### 5.2 Change role / disable a user
```
PATCH /admin/users/{id}   body: {"role":"viewer"}   or   {"is_active": false}
```

### 5.3 Sharing groups & trust model
```
POST /admin/sharing-groups
{ "name":"Trusted Partners", "trust_score":80,
  "member_orgs":["ORG-A","ORG-B","ORG-C"] }
```
Trust score (0–100) feeds the automated **threat scoring** (higher-trust
sources weigh more) and the governance process.

---

## 6. STIX 2.1 configuration

DARK-TISP emits standards-compliant STIX 2.1 Indicator SDOs and Bundles
(`dark_tisp/standards/stix.py`).

- Indicator → STIX pattern mapping, e.g.
  `ip-addr` → `[ipv4-addr:value = '…']`, `sha256` → `[file:hashes.'SHA-256' = '…']`.
- TLP is attached as a STIX **marking-definition** reference.
- Export shareable indicators:
  ```
  GET /share/stix?anonymize=true        # returns a STIX 2.1 bundle (JSON)
  ```
  (From the dashboard: **Sharing → Download STIX 2.1 Bundle**.)

---

## 7. TAXII 2.1 configuration

A read-only TAXII 2.1 server is built in (`dark_tisp/standards/taxii.py`), so
partners and tools can **pull** indicators over a standard protocol.

| Endpoint | Purpose |
|---|---|
| `GET /taxii2/` | Discovery |
| `GET /taxii2/api/` | API root info |
| `GET /taxii2/api/collections/` | List collections |
| `GET /taxii2/api/collections/dark-tisp-shared/objects/` | STIX bundle of shareable IOCs |

Only TLP≠RED indicators are published, anonymized on egress. Point any TAXII
2.1 client (OpenCTI, a SIEM, `taxii2-client`) at the objects URL. To **pull**
from a remote TAXII feed into DARK-TISP, set `TAXII_URL`/`TAXII_USERNAME`/
`TAXII_PASSWORD` and use `standards.taxii.pull_remote()`.

---

## 8. Anonymization procedures

Implemented in `dark_tisp/security/anonymize.py`; applied automatically on
cross-community sharing and connector push.

| Step | Action |
|---|---|
| Source identity | `source_org` replaced with a deterministic pseudonym (`anon-<hash>`) that still allows correlation without revealing the owner |
| Sensitive context | Encrypted `sensitive_context` is **dropped** entirely from shared copies |
| Free-text PII | Emails, phone numbers and IPs embedded in descriptions are redacted |
| TLP gate | RED never shared; AMBER community-only; GREEN/WHITE cross-community |

Tune behaviour by editing the PII regexes and `allowed_to_share()` policy in
`anonymize.py`. Verify:
```powershell
python -c "from dark_tisp.security.anonymize import anonymize_indicator as a; print(a({'source_org':'ORG-A','description':'call a@b.com / 1.2.3.4','value':'x','type':'domain'}))"
```

---

## 9. Post-configuration verification

```powershell
python -m dark_tisp.cli status    # config + connector readiness
pytest -q                         # 13 tests should pass
```

See also: Deliverable 1 (deployment), Deliverable 5 (integrations),
Deliverable 7 (compliance).
