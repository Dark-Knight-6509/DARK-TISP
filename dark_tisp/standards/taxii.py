"""Minimal TAXII 2.1 server (collections of STIX bundles) and a thin
remote-feed client.

The server exposes a read-only TAXII 2.1 API root so partner organisations and
SIEM/SOAR tools can pull DARK-TISP indicators over a standard protocol. Only
shareable indicators (TLP != RED) are published, and they are anonymized on
egress.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import TLP, Indicator
from .stix import to_bundle

TAXII_MEDIA = "application/taxii+json;version=2.1"
STIX_MEDIA = "application/stix+json;version=2.1"

_DEFAULT_COLLECTION = "dark-tisp-shared"

router = APIRouter(prefix="/taxii2", tags=["taxii"])


def _taxii(data: dict) -> JSONResponse:
    return JSONResponse(content=data, media_type=TAXII_MEDIA)


@router.get("/")
def discovery():
    return _taxii({
        "title": "DARK-TISP TAXII Server",
        "description": "Standards-based threat-intel distribution",
        "default": "/taxii2/api/",
        "api_roots": ["/taxii2/api/"],
    })


@router.get("/api/")
def api_root():
    return _taxii({
        "title": "DARK-TISP Default API Root",
        "versions": ["application/taxii+json;version=2.1"],
        "max_content_length": 10485760,
    })


@router.get("/api/collections/")
def collections():
    return _taxii({"collections": [_collection_info()]})


def _collection_info() -> dict:
    return {
        "id": _DEFAULT_COLLECTION,
        "title": "DARK-TISP Shared Indicators",
        "description": "Community-shareable indicators (TLP:WHITE/GREEN/AMBER)",
        "can_read": True,
        "can_write": False,
        "media_types": [STIX_MEDIA],
    }


@router.get("/api/collections/{collection_id}/")
def collection(collection_id: str):
    if collection_id != _DEFAULT_COLLECTION:
        raise HTTPException(status_code=404, detail="Unknown collection")
    return _taxii(_collection_info())


@router.get("/api/collections/{collection_id}/objects/")
def objects(collection_id: str, db: Session = Depends(get_db)):
    if collection_id != _DEFAULT_COLLECTION:
        raise HTTPException(status_code=404, detail="Unknown collection")
    shareable = db.query(Indicator).filter(Indicator.tlp != TLP.RED).all()
    bundle = to_bundle(shareable)
    return JSONResponse(content=bundle, media_type=STIX_MEDIA)


# --------------------------------------------------------------------------
# Remote TAXII client (optional; requires taxii2-client)
# --------------------------------------------------------------------------
def pull_remote(url: str, username: str = "", password: str = "") -> list[dict]:
    """Pull STIX objects from a remote TAXII 2.1 collection URL.

    Returns a list of STIX object dicts. Requires ``taxii2-client``.
    """
    try:
        from taxii2client.v21 import Collection
    except ImportError as exc:  # noqa: BLE001
        raise RuntimeError(
            "taxii2-client not installed. Run: pip install -r requirements-integrations.txt"
        ) from exc
    kwargs = {}
    if username:
        kwargs = {"user": username, "password": password}
    coll = Collection(url, **kwargs)
    envelope = coll.get_objects()
    return envelope.get("objects", [])
