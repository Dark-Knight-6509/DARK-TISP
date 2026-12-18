# Deliverable 5 — Integration Manuals

**Platform:** DARK-TISP
**Module:** `dark_tisp/integrations/` + `dark_tisp/standards/`
**Audience:** SOC engineers, integrators

How to connect DARK-TISP to the recommended open-source CTI ecosystem and to
SIEM / SOAR / IDS tooling. The DARK-TISP core runs **without** any of these;
connectors are optional and import-guarded.

---

## 0. Install connector dependencies

```powershell
pip install -r requirements-integrations.txt
python -m dark_tisp.cli status      # shows installed + configured connectors
```

Each connector reads its endpoint/credentials from environment variables
(see `.env.example`) — **no secrets in code**. From the dashboard, the
**Sharing** tab lists connector status and offers a **Push** button per target.

---

## 1. MISP

**Purpose:** two-way exchange with the most widely used CTI sharing platform.

1. Bring up MISP (reference: `docker-compose.integrations.yml --profile misp`,
   or the official [MISP docker stack](https://github.com/MISP/misp-docker)).
2. In MISP: *Administration → Add Auth Key* → copy the API key.
3. Configure `.env`:
   ```ini
   MISP_URL=https://misp.example.org
   MISP_KEY=<api-key>
   MISP_VERIFY_TLS=true
   ```
4. Push shareable indicators (creates a MISP event):
   ```
   POST /share/push/misp        # analyst role
   ```
5. Pull recent MISP attributes into DARK-TISP (programmatic):
   ```python
   from dark_tisp.integrations.misp import pull_recent
   iocs = pull_recent(limit=100)
   ```

Type mapping: `ip-addr↔ip-dst`, `domain↔domain`, `url↔url`, `md5/sha1/sha256`,
`email-addr↔email-src`, `filename`.

---

## 2. OpenCTI

**Purpose:** push indicators into OpenCTI's graph for advanced correlation.

1. Deploy OpenCTI (official
   [docker stack](https://github.com/OpenCTI-Platform/docker)).
2. Copy the admin **token** (the `APP__ADMIN__TOKEN`).
3. Configure `.env`:
   ```ini
   OPENCTI_URL=http://opencti.example.org:8080
   OPENCTI_TOKEN=<uuid-token>
   ```
4. Push:
   ```
   POST /share/push/opencti     # analyst role
   ```
   Indicators are created with a proper STIX pattern and
   `x_opencti_main_observable_type` (IPv4-Addr, Domain-Name, Url, StixFile…).

---

## 3. TheHive / Cortex

**Purpose:** turn shared intel into **incident-response cases** with
observables; enrich via Cortex analyzers.

1. Deploy TheHive 5 + Cortex
   ([docs](https://docs.strangebee.com/thehive/)).
2. In TheHive: create an API key for a service account.
3. Configure `.env`:
   ```ini
   THEHIVE_URL=http://thehive.example.org:9000
   THEHIVE_API_KEY=<api-key>
   ```
4. Create a case from shareable indicators:
   ```
   POST /share/push/thehive     # analyst role
   ```
   A case is created and each indicator added as an observable
   (`ip`, `domain`, `url`, `hash`, `mail`, `filename`).

---

## 4. Elastic Stack (ELK)

**Purpose:** index indicators for fast search and **Kibana** visualization.

1. Deploy Elasticsearch + Kibana
   (`docker-compose.integrations.yml --profile elk`).
2. Create an API key in Kibana (*Stack Management → API keys*).
3. Configure `.env`:
   ```ini
   ELASTIC_URL=https://es.example.org:9200
   ELASTIC_API_KEY=<base64-api-key>
   ELASTIC_INDEX=dark-tisp-iocs
   ```
4. Index shareable indicators:
   ```
   POST /share/push/elastic     # analyst role
   ```
5. In Kibana, create a data view on `dark-tisp-iocs` and build dashboards
   (type distribution, threat score over time, top tags).

---

## 5. SIEM / SOAR / IDS (no SDK required)

DARK-TISP generates detection content directly (`integrations/siem.py`):

| Target | Endpoint | Output |
|---|---|---|
| **Splunk / generic SIEM** | `GET /share/siem/splunk` | CSV lookup (`value,type,threat_score,tlp,tags`) |
| **Suricata / Snort IDS** | `GET /share/siem/suricata` | `.rules` signatures for IP/domain/URL IOCs |
| **SOAR** | `POST /share/siem/soar` | JSON payload for webhook/playbook triggers |

### 5.1 Splunk
1. `GET /share/siem/splunk` → save as `dark_tisp_iocs.csv`.
2. Splunk *Settings → Lookups → Add new lookup table file*, then a
   *lookup definition*.
3. Correlate, e.g.:
   ```
   index=firewall [| inputlookup dark_tisp_iocs.csv | fields value | rename value as dest_ip]
   ```
   (Automate the refresh with a scheduled `curl` to the endpoint.)

### 5.2 Suricata / Snort
1. `GET /share/siem/suricata` → save to the rules directory (SIDs start at
   `9000000`).
2. Include the file in `suricata.yaml` and reload (`suricatasc -c reload-rules`).

### 5.3 SOAR (e.g. Shuffle, n8n, Splunk SOAR)
1. Create a webhook that accepts the SOAR JSON payload.
2. `POST /share/siem/soar` body `{"event":"DARK-TISP daily feed"}`.
3. Map the playbook to block/enrich/notify per indicator.

---

## 6. TAXII 2.1 (pull-based interoperability)

Any TAXII 2.1 client can pull from DARK-TISP — no connector install needed:
```
http://<host>:8080/taxii2/api/collections/dark-tisp-shared/objects/
```
OpenCTI, MISP and most SIEMs can subscribe to this collection directly. See
Deliverable 3 §7.

---

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `503 ... not installed` on push | `pip install -r requirements-integrations.txt` |
| `503 ... not configured` | set the connector's env vars; re-check `cli status` |
| TLS verify errors to MISP | fix the cert, or (lab only) `MISP_VERIFY_TLS=false` |
| Empty push | only TLP≠RED indicators are shareable; check TLP markings |

See also: Deliverable 3 (STIX/TAXII config), Deliverable 4 (what gets shared).
