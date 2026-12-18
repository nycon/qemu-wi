"""Validate outbound URLs used for image/cluster fetches."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


_BLOCKED_HOSTS = {"localhost", "metadata.google.internal", "metadata"}


def assert_outbound_https_url(
    url: str,
    *,
    field: str = "url",
    allow_private: bool = False,
) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"{field} must use https://")
    if parsed.username or parsed.password:
        raise ValueError(f"{field} must not include credentials")
    host = parsed.hostname
    if not host:
        raise ValueError(f"{field} is missing a hostname")
    if host.lower() in _BLOCKED_HOSTS:
        raise ValueError(f"{field} host is not allowed")
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"{field} host could not be resolved") from exc
    if not infos:
        raise ValueError(f"{field} host could not be resolved")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (
            ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise ValueError(f"{field} resolves to a blocked address")
        if not allow_private and ip.is_private:
            raise ValueError(f"{field} resolves to a non-public address")
    return url


def assert_public_https_url(url: str, *, field: str = "url") -> str:
    return assert_outbound_https_url(url, field=field, allow_private=False)
