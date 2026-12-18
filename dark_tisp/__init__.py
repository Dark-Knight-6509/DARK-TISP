"""DARK-TISP — a secure, modular Threat Intelligence Sharing Platform.

DARK-TISP provides a standalone, runnable core (ingestion, normalization,
automated analysis, RBAC, MFA, AES-256 encryption at rest, STIX/TAXII,
anonymization, reporting dashboard and audit monitoring) and a set of
connectors that bridge to the recommended open-source CTI ecosystem:
MISP, OpenCTI, TheHive/Cortex, Elastic Stack and remote TAXII feeds.
"""

__version__ = "1.1.0"
__all__ = ["__version__"]
