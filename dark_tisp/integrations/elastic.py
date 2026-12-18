"""Elastic Stack (ELK) connector — index indicators for search & Kibana viz."""
from __future__ import annotations

import os
from datetime import datetime, timezone


def _client():
    try:
        from elasticsearch import Elasticsearch
    except ImportError as exc:  # noqa: BLE001
        raise RuntimeError("elasticsearch not installed (requirements-integrations.txt)") from exc
    url = os.getenv("ELASTIC_URL")
    api_key = os.getenv("ELASTIC_API_KEY")
    if not url:
        raise RuntimeError("ELASTIC_URL not configured")
    kwargs = {"hosts": [url]}
    if api_key:
        kwargs["api_key"] = api_key
    return Elasticsearch(**kwargs)


def _index_name() -> str:
    return os.getenv("ELASTIC_INDEX", "dark-tisp-iocs")


def index_indicators(indicators: list[dict]) -> int:
    """Bulk-index indicator dicts into Elasticsearch. Returns count indexed."""
    from elasticsearch.helpers import bulk

    es = _client()
    idx = _index_name()
    now = datetime.now(timezone.utc).isoformat()
    actions = [
        {"_index": idx, "_source": {**ind, "@timestamp": now}}
        for ind in indicators
    ]
    ok, _ = bulk(es, actions)
    return ok


def search(query: str, size: int = 50) -> list[dict]:
    """Full-text search over indexed indicators."""
    es = _client()
    res = es.search(
        index=_index_name(),
        query={"query_string": {"query": query}},
        size=size,
    )
    return [hit["_source"] for hit in res["hits"]["hits"]]
