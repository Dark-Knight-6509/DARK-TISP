"""TOTP-based multi-factor authentication (RFC 6238)."""
from __future__ import annotations

import io

import pyotp
import qrcode

from ..config import settings
from . import crypto


def new_secret() -> str:
    """Generate a fresh base32 TOTP secret."""
    return pyotp.random_base32()


def provisioning_uri(username: str, secret: str) -> str:
    """otpauth:// URI for authenticator apps (Aegis, or any other TOTP app)."""
    return pyotp.TOTP(secret).provisioning_uri(
        name=username, issuer_name=f"DARK-TISP ({settings.org_name})"
    )


def qr_png(uri: str) -> bytes:
    """Render the provisioning URI as a PNG QR code (bytes)."""
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def verify(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code (±1 step tolerance)."""
    if not secret or not code:
        return False
    return pyotp.TOTP(secret).verify(code.strip(), valid_window=1)


def reset(user) -> None:
    """Forget the user's authenticator; they enrol again at the next sign-in."""
    user.mfa_enabled = False
    user.mfa_secret_enc = None


# --- helpers for storing the secret encrypted at rest ---
def encrypt_secret(secret: str) -> str:
    return crypto.encrypt(secret)  # type: ignore[return-value]


def decrypt_secret(enc: str | None) -> str | None:
    return crypto.decrypt(enc)
