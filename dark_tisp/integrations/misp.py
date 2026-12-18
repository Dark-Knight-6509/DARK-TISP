"""MISP connector (push/pull indicators via PyMISP)."""
from __future__ import annotations

import os


def _client():
    try:
        from pymisp import PyMISP
    except ImportError as exc:  # noqa: BLE001
        raise RuntimeError("pymisp not installed (requirements-integrations.txt)") from exc
    url, key = os.getenv("MISP_URL"), os.getenv("MISP_KEY")
    if not url or not key:
        raise RuntimeError("MISP_URL / MISP_KEY not configured")
    verify = os.getenv("MISP_VERIFY_TLS", "true").lower() != "false"
    return PyMISP(url, key, ssl=verify)


# MISP attribute type mapping from DARK-TISP normalized types.
_TYPE_MAP = {
    "ip-addr": "ip-dst", "domain": "domain", "url": "url",
    "email-addr": "email-src", "md5": "md5", "sha1": "sha1",
    "sha256": "sha256", "filename": "filename",
}


def push_event(title: str, indicators: list[dict], tlp: str = "amber") -> str:
    """Create a MISP event from DARK-TISP indicators. Returns the MISP event id."""
    from pymisp import MISPEvent

    misp = _client()
    event = MISPEvent()
    event.info = title
    event.add_tag(f"tlp:{tlp}")
    for ind in indicators:
        event.add_attribute(
            _TYPE_MAP.get(ind["type"], "other"),
            ind["value"],
            comment=ind.get("description", ""),
        )
    created = misp.add_event(event, pythonify=True)
    return str(getattr(created, "id", created))


def pull_recent(limit: int = 100) -> list[dict]:
    """Pull recent attributes from MISP as DARK-TISP indicator dicts."""
    misp = _client()
    res = misp.search(controller="attributes", limit=limit, pythonify=True)
    inverse = {v: k for k, v in _TYPE_MAP.items()}
    out = []
    for attr in res:
        out.append({
            "type": inverse.get(attr.type, "other"),
            "value": attr.value,
            "description": getattr(attr, "comment", "") or "from MISP",
        })
    return out
