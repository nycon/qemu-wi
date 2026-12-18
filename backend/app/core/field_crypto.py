"""
Symmetric encryption for sensitive fields at rest (Fernet).

Used for user SSH public keys (and similar blobs). Key material is derived
from SECRET_KEY so existing deployments do not need a new env var.
"""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _fernet() -> Fernet:
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_json(payload: Any) -> str:
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return _fernet().encrypt(raw).decode("ascii")


_SECRET_PREFIX = "qienc:"


def encrypt_secret(value: str) -> str:
    """Encrypt a short secret (e.g. TOTP) for storage."""
    if not value:
        return value
    if value.startswith(_SECRET_PREFIX):
        return value
    return _SECRET_PREFIX + encrypt_json(value)


def decrypt_secret(value: str | None) -> str | None:
    """Decrypt a stored secret; plaintext legacy values pass through."""
    if not value:
        return None
    if not value.startswith(_SECRET_PREFIX):
        return value
    decoded = decrypt_json(value[len(_SECRET_PREFIX) :])
    return decoded if isinstance(decoded, str) else None


def decrypt_json(token: str | None) -> Any:
    if not token:
        return None
    try:
        raw = _fernet().decrypt(token.encode("ascii"))
    except (InvalidToken, ValueError):
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        return None
