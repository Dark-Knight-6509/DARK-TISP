"""STIX 2.1 serialization of DARK-TISP indicators.

Uses the OASIS ``stix2`` library to emit standards-compliant Indicator SDOs
and Bundles that any STIX-aware tool (OpenCTI, MISP, SIEMs) can consume.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from stix2 import Bundle, Indicator as StixIndicator

# Map DARK-TISP normalized types to STIX observable patterns.
_PATTERN = {
    "ip-addr": "[ipv4-addr:value = '{v}']",
    "domain": "[domain-name:value = '{v}']",
    "url": "[url:value = '{v}']",
    "email-addr": "[email-addr:value = '{v}']",
    "md5": "[file:hashes.'MD5' = '{v}']",
    "sha1": "[file:hashes.'SHA-1' = '{v}']",
    "sha256": "[file:hashes.'SHA-256' = '{v}']",
    "filename": "[file:name = '{v}']",
}

# TLP marking definition IDs (STIX 2.1 standard markings).
_TLP_MARKING = {
    "white": "marking-definition--613f2e26-407d-48c7-9eca-b8e91df99dc9",
    "green": "marking-definition--34098fce-860f-48ae-8e50-ebd3cc5e41da",
    "amber": "marking-definition--f88d31f6-486f-44da-b317-01333bde0b82",
    "red": "marking-definition--5e57c739-391a-4eb3-b6be-7d15ca92d5ed",
}


def stix_pattern(ioc_type: str, value: str) -> str:
    """Build a STIX observation pattern for an indicator."""
    tmpl = _PATTERN.get(ioc_type, "[x-dark-tisp:value = '{v}']")
    return tmpl.format(v=value.replace("'", "\\'"))


def indicator_to_stix(ind) -> StixIndicator:
    """Convert a DARK-TISP Indicator ORM object to a STIX 2.1 Indicator."""
    tlp = getattr(ind.tlp, "value", str(ind.tlp)).lower()
    valid_from = ind.first_seen or datetime.now(timezone.utc)
    if valid_from.tzinfo is None:
        valid_from = valid_from.replace(tzinfo=timezone.utc)
    kwargs = dict(
        name=ind.description or f"{ind.type}:{ind.value}",
        description=ind.description or "",
        pattern=stix_pattern(ind.type, ind.value),
        pattern_type="stix",
        valid_from=valid_from,
        confidence=int(ind.confidence),
        labels=[str(t) for t in (ind.tags or [])] or ["malicious-activity"],
    )
    marking = _TLP_MARKING.get(tlp)
    if marking:
        kwargs["object_marking_refs"] = [marking]
    return StixIndicator(**kwargs, allow_custom=True)


def to_bundle(indicators: list) -> dict:
    """Serialize a list of DARK-TISP indicators to a STIX 2.1 Bundle (dict)."""
    objects = [indicator_to_stix(i) for i in indicators]
    bundle = Bundle(objects=objects, allow_custom=True)
    return json.loads(bundle.serialize())
