"""Automated analysis: threat scoring, correlation and trend detection."""
from .engine import score_indicator, correlate, build_report

__all__ = ["score_indicator", "correlate", "build_report"]
