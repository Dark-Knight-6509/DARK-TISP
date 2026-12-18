"""Normalize incoming indicators for consistency across sources.

Responsibilities:
  * Auto-detect the IOC type when not supplied.
  * Refang defanged indicators (hxxp://, 1.1.1[.]1, user[at]x.com).
  * Canonicalize case / trailing dots / scheme.
"""
from __future__ import annotations

import re

# Canonical DARK-TISP indicator types (aligned with MISP attribute + STIX SCO).
IP = "ip-addr"
DOMAIN = "domain"
URL = "url"
EMAIL = "email-addr"
MD5 = "md5"
SHA1 = "sha1"
SHA256 = "sha256"
CVE = "cve"
FILENAME = "filename"
REGKEY = "regkey"
OTHER = "other"

_RE = {
    MD5: re.compile(r"^[a-f0-9]{32}$", re.I),
    SHA1: re.compile(r"^[a-f0-9]{40}$", re.I),
    SHA256: re.compile(r"^[a-f0-9]{64}$", re.I),
    IP: re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}$"),
    CVE: re.compile(r"^CVE-\d{4}-\d{4,}$", re.I),
    EMAIL: re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
    URL: re.compile(r"^https?://", re.I),
    DOMAIN: re.compile(r"^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(\.[a-z0-9-]{1,63})+$", re.I),
    REGKEY: re.compile(r"^HK(LM|CU|CR|U|CC)\\", re.I),
}


def refang(value: str) -> str:
    """Convert a defanged indicator back to its canonical form."""
    v = value.strip()
    v = v.replace("hxxps", "https").replace("hxxp", "http")
    v = v.replace("[.]", ".").replace("(.)", ".").replace("{.}", ".")
    v = v.replace("[:]", ":").replace("[://]", "://")
    v = v.replace("[at]", "@").replace("(at)", "@").replace("[@]", "@")
    v = v.replace("[dot]", ".").replace("(dot)", ".")
    return v.strip()


def detect_type(value: str) -> str:
    """Best-effort detection of the normalized IOC type."""
    v = refang(value).strip()
    for t in (CVE, EMAIL, URL, SHA256, SHA1, MD5, IP, REGKEY, DOMAIN):
        if _RE[t].match(v):
            return t
    if "\\" in v or "/" in v:
        return FILENAME
    return OTHER


def normalize_value(value: str, ioc_type: str) -> str:
    """Canonicalize a value given its type."""
    v = refang(value)
    if ioc_type in (MD5, SHA1, SHA256):
        return v.lower()
    if ioc_type == CVE:
        return v.upper()
    if ioc_type in (DOMAIN, EMAIL):
        return v.lower().rstrip(".")
    if ioc_type == IP:
        return v
    if ioc_type == URL:
        return v  # keep path/query case-sensitive
    return v


def normalize_indicator(value: str, ioc_type: str | None = None) -> tuple[str, str]:
    """Return a ``(type, canonical_value)`` tuple for a raw indicator."""
    t = (ioc_type or detect_type(value)).lower()
    return t, normalize_value(value, t)
