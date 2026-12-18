"""Bulk ingestion helpers: parse CSV / plain-text / STIX bundles into the
DARK-TISP indicator model, applying normalization on the way in."""
from __future__ import annotations

import csv
import io

from .normalize import normalize_indicator


def from_plaintext(blob: str) -> list[dict]:
    """One indicator per line (type auto-detected)."""
    out: list[dict] = []
    for line in blob.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        t, v = normalize_indicator(line)
        out.append({"type": t, "value": v, "description": "bulk import"})
    return out


def from_csv(blob: str) -> list[dict]:
    """CSV with headers: value[,type][,description][,tlp][,confidence][,tags]."""
    out: list[dict] = []
    reader = csv.DictReader(io.StringIO(blob))
    for row in reader:
        raw = (row.get("value") or "").strip()
        if not raw:
            continue
        t, v = normalize_indicator(raw, row.get("type"))
        tags = [x.strip() for x in (row.get("tags") or "").split("|") if x.strip()]
        rec = {
            "type": t,
            "value": v,
            "description": row.get("description", ""),
            "tags": tags,
        }
        if row.get("tlp"):
            rec["tlp"] = row["tlp"].strip().lower()
        if row.get("confidence"):
            try:
                rec["confidence"] = int(row["confidence"])
            except ValueError:
                pass
        out.append(rec)
    return out
