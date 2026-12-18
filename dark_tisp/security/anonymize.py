"""Data anonymization and TLP-aware sanitization.

When indicators are shared outside their originating trust group, DARK-TISP
can strip or pseudonymize attributes that could reveal the source's identity
or embedded personal data (GDPR Art. 4/25 data minimisation & pseudonymisation).
"""
from __future__ import annotations

import hashlib
import re

from ..models import TLP

# Simple PII detectors used to scrub free-text descriptions before sharing.
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_PHONE_RE = re.compile(r"\b\+?\d[\d\s().-]{7,}\d\b")


def pseudonymize(value: str, salt: str = "dark-tisp") -> str:
    """Deterministic, non-reversible pseudonym (keeps correlation possible)."""
    digest = hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:16]
    return f"anon-{digest}"


def scrub_text(text: str) -> str:
    """Redact emails, phone numbers and IPs embedded in free text."""
    if not text:
        return text
    text = _EMAIL_RE.sub("[redacted-email]", text)
    text = _PHONE_RE.sub("[redacted-phone]", text)
    text = _IPV4_RE.sub("[redacted-ip]", text)
    return text


def anonymize_indicator(data: dict) -> dict:
    """Return a sharing-safe copy of an indicator dict.

    - Drops the encrypted sensitive context and originating org identity.
    - Pseudonymizes the source organisation.
    - Scrubs PII from the free-text description.
    """
    safe = dict(data)
    safe.pop("sensitive_context", None)
    safe.pop("sensitive_context_enc", None)
    if "source_org" in safe:
        safe["source_org"] = pseudonymize(str(safe["source_org"]))
    if "description" in safe and safe["description"]:
        safe["description"] = scrub_text(safe["description"])
    safe["is_anonymized"] = True
    return safe


def allowed_to_share(tlp: TLP, cross_community: bool) -> bool:
    """TLP policy gate.

    - TLP:RED never leaves its originating community.
    - TLP:AMBER may be shared within the trust community only.
    - TLP:GREEN / WHITE may be shared across communities.
    """
    if tlp == TLP.RED:
        return False
    if tlp == TLP.AMBER and cross_community:
        return False
    return True
