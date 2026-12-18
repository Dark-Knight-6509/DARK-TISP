"""Data ingestion: normalization of heterogeneous IOCs into a common model."""
from .normalize import detect_type, normalize_value, normalize_indicator

__all__ = ["detect_type", "normalize_value", "normalize_indicator"]
