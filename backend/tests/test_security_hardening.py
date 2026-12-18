"""Unit tests for security helpers (no DB required)."""

import pytest

from app.core.field_crypto import decrypt_secret, encrypt_secret
from app.core.secret_guard import _is_weak
from app.core.url_safety import assert_outbound_https_url, assert_public_https_url
from app.services.cloud_init_sanitize import seal_cloud_init_secrets, unseal_cloud_init_secrets


def test_weak_secrets_detected():
    assert _is_weak("change-me-in-production")
    assert _is_weak("short")
    assert not _is_weak("a" * 32)


def test_public_url_rejects_http_and_loopback():
    with pytest.raises(ValueError):
        assert_public_https_url("http://example.com/image.qcow2")
    with pytest.raises(ValueError):
        assert_public_https_url("https://127.0.0.1/image.qcow2")
    with pytest.raises(ValueError):
        assert_public_https_url("https://localhost/image.qcow2")


def test_cluster_url_allows_private_https_but_not_loopback():
    with pytest.raises(ValueError):
        assert_outbound_https_url("https://127.0.0.1", allow_private=True)


def test_totp_secret_roundtrip():
    sealed = encrypt_secret("JBSWY3DPEHPK3PXP")
    assert sealed.startswith("qienc:")
    assert decrypt_secret(sealed) == "JBSWY3DPEHPK3PXP"
    assert decrypt_secret("LEGACYSECRET") == "LEGACYSECRET"


def test_cloud_init_seal_unseal_roundtrip():
    userdata = {
        "users": [{"name": "cloud", "plain_text_passwd": "Secret!234"}],
        "chpasswd": {"list": ["cloud:Secret!234"]},
    }
    sealed = seal_cloud_init_secrets(userdata)
    assert sealed is not None
    assert sealed["users"][0]["plain_text_passwd"].startswith("qienc:")
    opened = unseal_cloud_init_secrets(sealed)
    assert opened is not None
    assert opened["users"][0]["plain_text_passwd"] == "Secret!234"
    assert opened["chpasswd"]["list"] == ["cloud:Secret!234"]
