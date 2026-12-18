"""Unit tests for DARK-TISP core logic (no server/database required)."""
from dark_tisp.ingestion.normalize import detect_type, normalize_indicator, refang
from dark_tisp.security import anonymize
from dark_tisp.security.crypto import decrypt, encrypt, generate_key_b64
from dark_tisp.integrations import siem


def test_refang_and_detect():
    assert refang("1.1.1[.]1") == "1.1.1.1"
    assert detect_type("1.1.1.1") == "ip-addr"
    assert detect_type("hxxp://evil[.]com/x") == "url"
    assert detect_type("evil.com") == "domain"
    assert detect_type("d41d8cd98f00b204e9800998ecf8427e") == "md5"
    assert detect_type("a" * 64) == "sha256"
    assert detect_type("user@evil.com") == "email-addr"
    assert detect_type("CVE-2024-3400") == "cve"


def test_normalize_lowercases_hashes():
    t, v = normalize_indicator("ABCDEF0123456789ABCDEF0123456789")
    assert t == "md5"
    assert v == "abcdef0123456789abcdef0123456789"


def test_crypto_roundtrip():
    token = encrypt("top-secret-source")
    assert token is not None and token.startswith("gcm$")
    assert decrypt(token) == "top-secret-source"
    assert encrypt(None) is None
    assert len(generate_key_b64()) > 40


def test_anonymize_strips_sensitive():
    data = {"source_org": "DEMO-SOC", "description": "contact a@b.com at 1.2.3.4",
            "sensitive_context": "secret", "value": "evil.com", "type": "domain"}
    out = anonymize.anonymize_indicator(data)
    assert "sensitive_context" not in out
    assert out["source_org"].startswith("anon-")
    assert "a@b.com" not in out["description"]
    assert out["is_anonymized"] is True


def test_tlp_sharing_policy():
    from dark_tisp.models import TLP
    assert anonymize.allowed_to_share(TLP.RED, cross_community=False) is False
    assert anonymize.allowed_to_share(TLP.AMBER, cross_community=True) is False
    assert anonymize.allowed_to_share(TLP.AMBER, cross_community=False) is True
    assert anonymize.allowed_to_share(TLP.GREEN, cross_community=True) is True


def test_siem_exports():
    rows = [{"type": "ip-addr", "value": "1.2.3.4", "threat_score": 90,
             "tlp": "amber", "tags": ["c2"]}]
    assert "1.2.3.4" in siem.to_splunk_lookup(rows)
    assert "alert ip" in siem.to_suricata_rules(rows)
    assert "dark-tisp" in siem.to_soar_payload("evt", rows)
