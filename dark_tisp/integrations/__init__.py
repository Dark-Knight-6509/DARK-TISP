"""Connectors to the open-source CTI ecosystem.

Each connector is optional and import-guarded: the DARK-TISP core runs without
any of them installed. Install connector dependencies with:
    pip install -r requirements-integrations.txt

Connectors read their endpoints/credentials from environment variables
(see .env.example) so no secrets live in code.
"""
from .registry import available_connectors, connector_status

__all__ = ["available_connectors", "connector_status"]
