"""SIEM / SOAR / IDS export helpers.

Generates detection content consumable by common SOC tooling without any
vendor SDK:
  * Splunk / generic SIEM  -> CSV lookup table
  * Suricata / Snort IDS   -> signature rules for network IOCs
  * SOAR                   -> JSON payload for webhook playbooks
"""
from __future__ import annotations

import csv
import io
import json


def to_splunk_lookup(indicators: list[dict]) -> str:
    """CSV lookup table (value,type,threat_score,tlp,tags) for SIEM correlation."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["value", "type", "threat_score", "tlp", "tags"])
    for ind in indicators:
        writer.writerow([
            ind.get("value", ""),
            ind.get("type", ""),
            ind.get("threat_score", ""),
            ind.get("tlp", ""),
            "|".join(ind.get("tags", []) or []),
        ])
    return buf.getvalue()


def to_suricata_rules(indicators: list[dict], start_sid: int = 9000000) -> str:
    """Generate Suricata/Snort rules for IP / domain / URL indicators."""
    lines: list[str] = []
    sid = start_sid
    for ind in indicators:
        t, v = ind.get("type"), ind.get("value", "")
        msg = f"DARK-TISP {t} {v}"
        if t == "ip-addr":
            lines.append(
                f'alert ip any any -> {v} any (msg:"{msg}"; '
                f'sid:{sid}; rev:1; classtype:trojan-activity;)'
            )
        elif t == "domain":
            lines.append(
                f'alert dns any any -> any any (msg:"{msg}"; '
                f'dns.query; content:"{v}"; nocase; sid:{sid}; rev:1;)'
            )
        elif t == "url":
            host = v.split("://", 1)[-1].split("/", 1)[0]
            path = "/" + v.split("://", 1)[-1].split("/", 1)[-1] if "/" in v.split("://", 1)[-1] else "/"
            lines.append(
                f'alert http any any -> any any (msg:"{msg}"; '
                f'http.host; content:"{host}"; http.uri; content:"{path}"; '
                f'sid:{sid}; rev:1;)'
            )
        else:
            continue
        sid += 1
    return "\n".join(lines) + ("\n" if lines else "")


def to_soar_payload(event_title: str, indicators: list[dict]) -> str:
    """JSON payload for a SOAR webhook / playbook trigger."""
    return json.dumps({
        "source": "dark-tisp",
        "event": event_title,
        "indicator_count": len(indicators),
        "indicators": indicators,
    }, indent=2)
