"""Connector registry — reports which integrations are installed & configured."""
from __future__ import annotations

import importlib
import os

# connector key -> (python module to import, required env vars)
_CONNECTORS = {
    "misp": ("pymisp", ["MISP_URL", "MISP_KEY"]),
    "opencti": ("pycti", ["OPENCTI_URL", "OPENCTI_TOKEN"]),
    "thehive": ("thehive4py", ["THEHIVE_URL", "THEHIVE_API_KEY"]),
    "elastic": ("elasticsearch", ["ELASTIC_URL"]),
    "taxii": ("taxii2client", ["TAXII_URL"]),
}


def _installed(module: str) -> bool:
    try:
        importlib.import_module(module)
        return True
    except ImportError:
        return False


def connector_status() -> dict[str, dict]:
    """Return install/config status for every known connector."""
    status: dict[str, dict] = {}
    for key, (module, env_vars) in _CONNECTORS.items():
        status[key] = {
            "installed": _installed(module),
            "configured": all(os.getenv(v) for v in env_vars),
            "required_env": env_vars,
        }
    # SIEM/SOAR/IDS export needs no SDK — always available.
    status["siem"] = {"installed": True, "configured": True, "required_env": []}
    return status


def available_connectors() -> list[str]:
    """List connectors that are both installed and configured (ready to use)."""
    return [k for k, v in connector_status().items()
            if v["installed"] and v["configured"]]
