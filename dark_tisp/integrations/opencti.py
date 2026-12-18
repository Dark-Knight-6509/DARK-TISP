"""OpenCTI connector (push indicators via pycti)."""
from __future__ import annotations

import os

from ..standards.stix import stix_pattern


def _client():
    try:
        from pycti import OpenCTIApiClient
    except ImportError as exc:  # noqa: BLE001
        raise RuntimeError("pycti not installed (requirements-integrations.txt)") from exc
    url, token = os.getenv("OPENCTI_URL"), os.getenv("OPENCTI_TOKEN")
    if not url or not token:
        raise RuntimeError("OPENCTI_URL / OPENCTI_TOKEN not configured")
    return OpenCTIApiClient(url, token)

# Map DARK-TISP types to OpenCTI observable main types.
_OBS = {
    "ip-addr": "IPv4-Addr", "domain": "Domain-Name", "url": "Url",
    "email-addr": "Email-Addr", "md5": "StixFile", "sha1": "StixFile",
    "sha256": "StixFile", "filename": "StixFile",
}


def push_indicator(ind: dict) -> str:
    """Create an OpenCTI Indicator. Returns the created indicator id."""
    client = _client()
    result = client.indicator.create(
        name=ind.get("description") or f"{ind['type']}:{ind['value']}",
        pattern_type="stix",
        pattern=stix_pattern(ind["type"], ind["value"]),
        x_opencti_main_observable_type=_OBS.get(ind["type"], "X-OpenCTI-Hostname"),
        confidence=int(ind.get("confidence", 50)),
    )
    return str(result.get("id", ""))


def push_bulk(indicators: list[dict]) -> int:
    """Push many indicators. Returns count successfully created."""
    ok = 0
    for ind in indicators:
        try:
            push_indicator(ind)
            ok += 1
        except Exception:  # noqa: BLE001
            continue
    return ok
