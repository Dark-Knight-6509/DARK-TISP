"""Multi-organisation simulation that produces the evidence used in the report.

Runs a separate DARK-TISP server (port 8091, throwaway database and secrets), plays
out a scenario between three simulated organisations through the public API, records
the real results in report/evidence/results.json, then runs capture.mjs to take the
screenshots. The normal DARK-TISP server and its database are not touched.

    .venv\\Scripts\\python.exe report\\simulate.py
"""
from __future__ import annotations

import base64
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pyotp
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "evidence"
BASE = "http://127.0.0.1:8091"
DEMO = {"admin": "Admin!Passw0rd!", "analyst": "Analyst!Passw0rd!",
        "contributor": "Contrib!Passw0rd!", "viewer": "Viewer!Passw0rd!"}

# PARTNER-B feed. Addresses are from the RFC 5737 documentation ranges.
FEED = """value,type,description,tlp,confidence,tags
203.0.113[.]14,,Scanner seen by partner,green,20,scan
203.0.113[.]77,,Scanner seen by partner,green,25,scan
198.51.100[.]23,,SSH brute force source,green,35,bruteforce
cdn.invoice-portal[.]example,,Phishing kit host,green,45,phishing
mail.invoice-portal[.]example,,Phishing mail relay,amber,40,phishing
BILLING@INVOICE-PORTAL[.]EXAMPLE,,Phishing sender,amber,30,phishing
cve-2023-34362,,MOVEit SQL injection,white,60,exploit
0CC175B9C0F1B6A831C399E269772661,,Unconfirmed dropper,amber,10,
"""


def login(user: str, pw: str, code: str | None = None) -> requests.Response:
    return requests.post(f"{BASE}/auth/login", timeout=20,
                         json={"username": user, "password": pw, "mfa_code": code})


def auth(token: str) -> dict:
    return {"Authorization": "Bearer " + token}


def enrol(user: str, pw: str) -> tuple[dict, pyotp.TOTP]:
    """First sign-in: set up MFA the way Aegis does, return the session and the code generator."""
    setup = auth(login(user, pw).json()["setup_token"])
    uri = requests.post(f"{BASE}/auth/mfa/setup", headers=setup, timeout=20).json()["provisioning_uri"]
    totp = pyotp.parse_uri(uri)
    done = requests.post(f"{BASE}/auth/mfa/enable", headers=setup, timeout=20, json={"code": totp.now()})
    done.raise_for_status()
    return auth(done.json()["access_token"]), totp


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="sim-", dir=ROOT / "run"))
    db = tmp / "sim.db"
    env = dict(os.environ,
               DARKTISP_DATABASE_URL=f"sqlite:///{db.as_posix()}",
               DARKTISP_JWT_SECRET=secrets.token_urlsafe(48),
               DARKTISP_DATA_ENCRYPTION_KEY=base64.b64encode(secrets.token_bytes(32)).decode(),
               DARKTISP_REQUIRE_MFA="true",
               DARKTISP_ORG_NAME="Multi-Org Simulation")
    cli = [sys.executable, "-m", "dark_tisp.cli"]
    subprocess.run(cli + ["seed"], cwd=ROOT, env=env, check=True)
    server = subprocess.Popen(cli + ["run", "--host", "127.0.0.1", "--port", "8091"], cwd=ROOT,
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                requests.get(f"{BASE}/healthz", timeout=1)
                break
            except requests.RequestException:
                time.sleep(0.5)
        r: dict = {}
        # Every account has to set up MFA before it can do anything.
        first = login("admin", DEMO["admin"]).json()
        r["first_login_forces_mfa"] = first["mfa_setup_required"] and not first["access_token"]
        r["skip_mfa_setup"] = requests.get(f"{BASE}/indicators", headers=auth(first["setup_token"]), timeout=20).status_code
        sessions, codes = {}, {}
        for u, pw in DEMO.items():
            sessions[u], codes[u] = enrol(u, pw)
        admin, analyst, contrib, viewer = (sessions[u] for u in ("admin", "analyst", "contributor", "viewer"))

        # 1. Admin onboards an analyst for PARTNER-B, who then enrols MFA.
        pb_pw = secrets.token_urlsafe(18)
        r["create_user"] = requests.post(f"{BASE}/admin/users", headers=admin, timeout=20, json={
            "username": "partnerb_analyst", "email": "analyst@partner-b.org", "password": pb_pw,
            "role": "analyst", "org_id": "PARTNER-B"}).status_code
        pb, totp = enrol("partnerb_analyst", pb_pw)
        r["mfa_replace_refused"] = requests.post(f"{BASE}/auth/mfa/setup", headers=pb, timeout=20).status_code
        r["mfa_login_without_code"] = login("partnerb_analyst", pb_pw).json()["mfa_required"]
        r["mfa_login_wrong_code"] = login("partnerb_analyst", pb_pw, "000000").status_code
        r["mfa_login_with_code"] = login("partnerb_analyst", pb_pw, totp.now()).status_code

        # 2. PARTNER-B bulk-ingests a defanged CSV feed.
        r["bulk"] = requests.post(f"{BASE}/indicators/bulk", headers=pb, timeout=60,
                                  json={"format": "csv", "data": FEED}).json()

        # 3. DEMO-SOC submits an indicator with sensitive context; check what is stored.
        secret_text = "Reported by victim helpdesk, ticket 4471"
        r["sensitive_submit"] = requests.post(f"{BASE}/indicators", headers=analyst, timeout=20, json={
            "value": "185.220.101[.]90", "description": "C2 node, contact soc@demo-soc.org",
            "tags": ["apt", "c2"], "tlp": "amber", "confidence": 90,
            "sensitive_context": secret_text}).status_code
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        raw = con.execute("select sensitive_context_enc from indicators where value='185.220.101.90'").fetchone()[0]
        mfa_raw = con.execute("select mfa_secret_enc from users where username='partnerb_analyst'").fetchone()[0]
        con.close()
        r["at_rest"] = {"sensitive_context": raw[:44] + "...", "mfa_secret": mfa_raw[:44] + "...",
                        "plaintext_found": secret_text in raw or totp.secret in mfa_raw}

        # 4. RBAC matrix, measured.
        calls = [("Read indicators", "GET", "/indicators", None),
                 ("Submit indicator", "POST", "/indicators", {"value": "rbac-check.example", "tags": [], "confidence": 5, "tlp": "green"}),
                 ("Run analysis", "GET", "/analysis/report", None),
                 ("Export STIX", "GET", "/share/stix", None),
                 ("Manage users", "GET", "/admin/users", None),
                 ("Read audit log", "GET", "/admin/audit", None)]
        r["rbac"] = {}
        for name, method, path, body in calls:
            row = {}
            for role, h in (("viewer", viewer), ("contributor", contrib), ("analyst", analyst), ("admin", admin)):
                resp = requests.request(method, BASE + path, headers=h, json=body, timeout=30)
                row[role] = resp.status_code
                if method == "POST" and resp.status_code == 201:
                    requests.delete(f"{BASE}/indicators/{resp.json()['id']}", headers=admin, timeout=20)
            r["rbac"][name] = row

        # 5. Screenshots. capture.mjs also submits one indicator as PARTNER-A and
        #    triggers the brute-force lockout for a made-up user name.
        #    new_member exists only to show the first sign-in page with its QR code.
        new_pw = secrets.token_urlsafe(18)
        requests.post(f"{BASE}/admin/users", headers=admin, timeout=20, json={
            "username": "new_member", "email": "new@partner-a.org", "password": new_pw,
            "role": "viewer", "org_id": "PARTNER-A"}).raise_for_status()
        creds = {"demo": DEMO, "mfaUser": "partnerb_analyst", "mfaPass": pb_pw, "base": BASE,
                 "newUser": "new_member", "newPass": new_pw, "totp": {u: t.secret for u, t in codes.items()}}
        subprocess.run(["node", str(ROOT / "report" / "capture.mjs")], cwd=ROOT, check=True,
                       env=dict(os.environ, SIM_CREDS=json.dumps(creds)))

        # 6. Final state after the scenario.
        rows = requests.get(f"{BASE}/indicators?limit=1000", headers=viewer, timeout=20).json()
        r["stats"] = requests.get(f"{BASE}/analysis/stats", headers=analyst, timeout=20).json()
        rep = requests.get(f"{BASE}/analysis/report", headers=analyst, timeout=20).json()
        r["correlations"] = len(rep["correlations"])
        reasons: dict[str, int] = {}
        for c in rep["correlations"]:
            k = c["reason"].split(":")[0].split(" (")[0]
            reasons[k] = reasons.get(k, 0) + 1
        r["correlation_reasons"] = reasons
        users = requests.get(f"{BASE}/admin/users", headers=admin, timeout=20).json()
        r["accounts"] = {"total": len(users), "with_mfa": sum(u["mfa_enabled"] for u in users)}
        r["by_org"] = {o: sum(x["source_org"] == o for x in rows) for o in sorted({x["source_org"] for x in rows})}
        r["viewer_sees_red_from_other_org"] = sum(x["tlp"] == "red" and x["source_org"] != "PARTNER-B" for x in rows)
        stix = requests.get(f"{BASE}/share/stix", headers=analyst, timeout=20).json()
        r["stix_objects"] = len(stix.get("objects", []))
        r["stix_sample"] = next(o for o in stix["objects"] if "invoice-portal" in o["pattern"])
        taxii = requests.get(f"{BASE}/taxii2/api/collections/dark-tisp-shared/objects/", timeout=20)
        r["taxii"] = {"status": taxii.status_code, "content_type": taxii.headers["content-type"],
                      "objects": len(taxii.json()["objects"]), "login_needed": False,
                      "email_redacted": "soc@demo-soc.org" not in taxii.text}
        rules = requests.get(f"{BASE}/share/siem/suricata", headers=analyst, timeout=20).text.strip().splitlines()
        r["suricata"] = {"rules": len(rules), "sample": rules[:3]}
        splunk = requests.get(f"{BASE}/share/siem/splunk", headers=analyst, timeout=20).text.strip().splitlines()
        r["splunk"] = {"rows": len(splunk) - 1, "sample": splunk[:4]}
        soar = requests.post(f"{BASE}/share/siem/soar", headers=analyst, json={"event": "Simulation"}, timeout=20).json()
        r["soar"] = {"indicator_count": soar["indicator_count"], "sample_source": soar["indicators"][0]["source_org"]}
        r["push_misp"] = requests.post(f"{BASE}/share/push/misp", headers=analyst, timeout=20).status_code
        r["monitoring"] = {k: v for k, v in requests.get(f"{BASE}/admin/monitoring", headers=admin, timeout=20).json().items()
                           if k != "recent_alerts"}

        # 7. Volume check: 2,000 more indicators in one bulk call, after the screenshots.
        blob = "\n".join(f"10.{i // 250}.{i % 250}.7" for i in range(2000))
        t = time.perf_counter()
        n = requests.post(f"{BASE}/indicators/bulk", headers=analyst, timeout=600, json={"format": "text", "data": blob}).json()["ingested"]
        ingest = time.perf_counter() - t
        t = time.perf_counter()
        requests.get(f"{BASE}/indicators?q=10.5.&limit=100", headers=analyst, timeout=60)
        search = time.perf_counter() - t
        t = time.perf_counter()
        requests.get(f"{BASE}/analysis/report", headers=analyst, timeout=600)
        r["volume"] = {"ingested": n, "ingest_s": round(ingest, 1), "search_ms": round(search * 1000),
                       "analysis_s": round(time.perf_counter() - t, 1)}
        (OUT / "results.json").write_text(json.dumps(r, indent=2), encoding="utf-8")
        print(json.dumps(r, indent=2))
        return 0
    finally:
        server.terminate()
        server.wait(20)
        time.sleep(1)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
