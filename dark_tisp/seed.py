"""Seed demo users and threat data for a multi-organisation simulation.

Creates four role-based accounts and a realistic set of indicators across
several simulated organisations so the dashboard, analysis engine and
sharing flows can be demonstrated immediately.

Demo credentials (CHANGE in any real deployment):
    admin       / Admin!Passw0rd!   (admin)
    analyst     / Analyst!Passw0rd!  (analyst)
    contributor / Contrib!Passw0rd!  (contributor)
    viewer      / Viewer!Passw0rd!   (viewer)
"""
from __future__ import annotations

from .analysis.engine import score_indicator
from .database import SessionLocal, init_db
from .models import Event, Indicator, Role, SharingGroup, TLP, User
from .security import auth

DEMO_USERS = [
    ("admin", "admin@example.org", "Admin!Passw0rd!", Role.ADMIN, "DEMO-SOC"),
    ("analyst", "analyst@example.org", "Analyst!Passw0rd!", Role.ANALYST, "DEMO-SOC"),
    ("contributor", "contrib@partner.org", "Contrib!Passw0rd!", Role.CONTRIBUTOR, "PARTNER-A"),
    ("viewer", "viewer@partner.org", "Viewer!Passw0rd!", Role.VIEWER, "PARTNER-B"),
]

# (type, value, tags, tlp, confidence, source_org, description)
DEMO_IOCS = [
    ("ip-addr", "185.220.101.45", ["apt", "c2"], TLP.AMBER, 85, "DEMO-SOC", "APT29 C2 node"),
    ("ip-addr", "185.220.101.77", ["apt", "c2"], TLP.AMBER, 80, "DEMO-SOC", "APT29 C2 node (same subnet)"),
    ("domain", "malicious-update.example", ["malware", "trojan"], TLP.GREEN, 70, "PARTNER-A", "Fake update domain"),
    ("domain", "login.malicious-update.example", ["phishing"], TLP.GREEN, 65, "PARTNER-A", "Phishing subdomain"),
    ("sha256", "9f2c" + "a" * 60, ["ransomware", "critical"], TLP.RED, 95, "DEMO-SOC", "LockBit sample"),
    ("md5", "d41d8cd98f00b204e9800998ecf8427e", ["malware"], TLP.AMBER, 60, "PARTNER-A", "Dropper"),
    ("url", "http://malicious-update.example/payload.bin", ["malware", "c2"], TLP.AMBER, 75, "DEMO-SOC", "Payload URL"),
    ("email-addr", "ceo-fraud@scam.example", ["phishing", "bec"], TLP.GREEN, 55, "PARTNER-B", "BEC sender"),
    ("ip-addr", "45.133.1.10", ["botnet"], TLP.WHITE, 50, "PARTNER-B", "Mirai bot"),
    ("cve", "CVE-2024-3400", ["exploit", "critical"], TLP.WHITE, 90, "DEMO-SOC", "PAN-OS RCE exploited in the wild"),
]


def run() -> None:
    init_db()
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            for username, email, pw, role, org in DEMO_USERS:
                db.add(User(username=username, email=email,
                            hashed_password=auth.hash_password(pw),
                            role=role, org_id=org))
            db.commit()
            print(f"Created {len(DEMO_USERS)} demo users.")

        if db.query(SharingGroup).count() == 0:
            db.add(SharingGroup(name="Trusted Partners",
                                description="Core financial-sector sharing community",
                                trust_score=80,
                                member_orgs=["DEMO-SOC", "PARTNER-A", "PARTNER-B"]))
            db.commit()

        if db.query(Indicator).count() == 0:
            event = Event(title="Simulated APT29 campaign", source_org="DEMO-SOC",
                          tlp=TLP.AMBER, threat_level=1,
                          description="Multi-org simulated intrusion set")
            db.add(event)
            db.flush()
            for t, v, tags, tlp, conf, org, desc in DEMO_IOCS:
                ind = Indicator(type=t, value=v, tags=tags, tlp=tlp, confidence=conf,
                                source_org=org, description=desc, trust_score=75,
                                event_id=event.id if "apt" in tags or "c2" in tags else None)
                ind.threat_score = score_indicator(ind)
                db.add(ind)
            db.commit()
            print(f"Created 1 event and {len(DEMO_IOCS)} demo indicators.")
        print("Seed complete.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
