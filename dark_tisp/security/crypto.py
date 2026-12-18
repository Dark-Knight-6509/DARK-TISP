"""AES-256-GCM encryption for sensitive data at rest.

DARK-TISP encrypts sensitive indicator context and MFA secrets in the
database using authenticated AES-256-GCM. The data-encryption key is a
32-byte key supplied via ``DARKTISP_DATA_ENCRYPTION_KEY`` (base64). In
development, a deterministic key is derived so the app still runs, but a
loud warning is emitted — never rely on it in production.
"""
from __future__ import annotations

import base64
import hashlib
import os
import warnings

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..config import settings

_PREFIX = "gcm$"  # marks an encrypted blob


def _load_key() -> bytes:
    raw = settings.data_encryption_key.strip()
    if raw:
        try:
            key = base64.b64decode(raw)
        except Exception as exc:  # noqa: BLE001
            raise ValueError("DARKTISP_DATA_ENCRYPTION_KEY is not valid base64") from exc
        if len(key) != 32:
            raise ValueError("DARKTISP_DATA_ENCRYPTION_KEY must decode to 32 bytes (AES-256)")
        return key
    # Development fallback — derive a stable 32-byte key from the JWT secret.
    if settings.is_production:
        raise ValueError(
            "DARKTISP_DATA_ENCRYPTION_KEY must be set in production. "
            "Run: python -m dark_tisp.cli keygen"
        )
    warnings.warn(
        "DARKTISP_DATA_ENCRYPTION_KEY not set — using an insecure dev key. "
        "Do NOT use in production.",
        stacklevel=2,
    )
    return hashlib.sha256(b"dark-tisp-dev::" + settings.jwt_secret.encode()).digest()


_KEY = _load_key()
_AESGCM = AESGCM(_KEY)


def encrypt(plaintext: str | None) -> str | None:
    """Encrypt a string, returning a ``gcm$<b64(nonce|ct)>`` token."""
    if plaintext is None:
        return None
    nonce = os.urandom(12)
    ct = _AESGCM.encrypt(nonce, plaintext.encode("utf-8"), None)
    return _PREFIX + base64.b64encode(nonce + ct).decode("ascii")


def decrypt(token: str | None) -> str | None:
    """Decrypt a token produced by :func:`encrypt`."""
    if token is None:
        return None
    if not token.startswith(_PREFIX):
        return token  # tolerate legacy/plaintext values
    blob = base64.b64decode(token[len(_PREFIX):])
    nonce, ct = blob[:12], blob[12:]
    return _AESGCM.decrypt(nonce, ct, None).decode("utf-8")


def generate_key_b64() -> str:
    """Generate a fresh base64-encoded 256-bit key for configuration."""
    return base64.b64encode(os.urandom(32)).decode("ascii")
