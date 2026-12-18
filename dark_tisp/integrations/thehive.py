"""TheHive / Cortex connector (create cases & observables via thehive4py)."""
from __future__ import annotations

import os


def _client():
    try:
        from thehive4py import TheHiveApi
    except ImportError as exc:  # noqa: BLE001
        raise RuntimeError("thehive4py not installed (requirements-integrations.txt)") from exc
    url, key = os.getenv("THEHIVE_URL"), os.getenv("THEHIVE_API_KEY")
    if not url or not key:
        raise RuntimeError("THEHIVE_URL / THEHIVE_API_KEY not configured")
    return TheHiveApi(url, apikey=key)


# DARK-TISP type -> TheHive observable dataType.
_DT = {
    "ip-addr": "ip", "domain": "domain", "url": "url",
    "email-addr": "mail", "md5": "hash", "sha1": "hash",
    "sha256": "hash", "filename": "filename",
}


def create_case(title: str, description: str, indicators: list[dict],
                severity: int = 2, tlp: int = 2) -> str:
    """Create an incident-response case in TheHive with observables.

    Returns the created case id. ``severity`` 1-4, ``tlp`` 0-3.
    """
    api = _client()
    case = api.case.create(
        case={"title": title, "description": description,
              "severity": severity, "tlp": tlp}
    )
    case_id = case["_id"]
    for ind in indicators:
        api.case.create_observable(
            case_id=case_id,
            observable={"dataType": _DT.get(ind["type"], "other"),
                        "data": ind["value"],
                        "message": ind.get("description", "")},
        )
    return case_id
