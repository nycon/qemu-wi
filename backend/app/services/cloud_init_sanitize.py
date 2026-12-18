"""
Strip guest credentials from Cloud-Init userdata before persisting to the DB.

Passwords are still sent to the host-agent for seed generation / live reset,
but must not remain in virtual_machines.cloud_init_userdata JSONB.
"""

from __future__ import annotations

import copy
from typing import Any


_PASSWORD_USER_KEYS = (
    "plain_text_passwd",
    "passwd",
    "password",
    "hashed_passwd",
)


def sanitize_cloud_init_userdata(userdata: dict | None) -> dict | None:
    """Return a deep copy of userdata with guest password material removed."""
    if not isinstance(userdata, dict):
        return userdata

    data: dict[str, Any] = copy.deepcopy(userdata)

    users = data.get("users")
    if isinstance(users, list):
        for entry in users:
            if not isinstance(entry, dict):
                continue
            for key in _PASSWORD_USER_KEYS:
                entry.pop(key, None)

    chpasswd = data.get("chpasswd")
    if isinstance(chpasswd, dict):
        chpasswd.pop("list", None)
        chpasswd.pop("users", None)

    return data


_SEAL_PREFIX = "qienc:"


def seal_cloud_init_secrets(userdata: dict | None) -> dict | None:
    """Encrypt guest password material before persisting userdata to the DB."""
    if not isinstance(userdata, dict):
        return userdata

    from app.core.field_crypto import encrypt_json

    data: dict[str, Any] = copy.deepcopy(userdata)
    users = data.get("users")
    if isinstance(users, list):
        for entry in users:
            if not isinstance(entry, dict):
                continue
            for key in _PASSWORD_USER_KEYS:
                value = entry.get(key)
                if isinstance(value, str) and value and not value.startswith(_SEAL_PREFIX):
                    entry[key] = _SEAL_PREFIX + encrypt_json(value)

    chpasswd = data.get("chpasswd")
    if isinstance(chpasswd, dict):
        listing = chpasswd.get("list")
        if isinstance(listing, list):
            sealed: list[Any] = []
            for item in listing:
                if isinstance(item, str) and item and not item.startswith(_SEAL_PREFIX):
                    sealed.append(_SEAL_PREFIX + encrypt_json(item))
                else:
                    sealed.append(item)
            chpasswd["list"] = sealed
    return data


def unseal_cloud_init_secrets(userdata: dict | None) -> dict | None:
    """Decrypt guest password material for host-agent seed generation."""
    if not isinstance(userdata, dict):
        return userdata

    from app.core.field_crypto import decrypt_json

    data: dict[str, Any] = copy.deepcopy(userdata)

    def _unseal(value: Any) -> Any:
        if isinstance(value, str) and value.startswith(_SEAL_PREFIX):
            decoded = decrypt_json(value[len(_SEAL_PREFIX) :])
            return decoded if isinstance(decoded, str) else value
        return value

    users = data.get("users")
    if isinstance(users, list):
        for entry in users:
            if not isinstance(entry, dict):
                continue
            for key in _PASSWORD_USER_KEYS:
                if key in entry:
                    entry[key] = _unseal(entry[key])

    chpasswd = data.get("chpasswd")
    if isinstance(chpasswd, dict) and isinstance(chpasswd.get("list"), list):
        chpasswd["list"] = [_unseal(item) for item in chpasswd["list"]]
    return data


def cloud_init_userdata_needs_sanitize(userdata: dict | None) -> bool:
    """True if userdata still contains plaintext / hashed guest passwords."""
    if not isinstance(userdata, dict):
        return False

    users = userdata.get("users")
    if isinstance(users, list):
        for entry in users:
            if isinstance(entry, dict) and any(k in entry for k in _PASSWORD_USER_KEYS):
                return True

    chpasswd = userdata.get("chpasswd")
    if isinstance(chpasswd, dict) and (chpasswd.get("list") or chpasswd.get("users")):
        return True

    return False
