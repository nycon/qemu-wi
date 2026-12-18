"""Refuse insecure default secrets in production."""

from __future__ import annotations

from app.core.config import settings

_INSECURE = {
    "",
    "CHANGE-ME-IN-PRODUCTION-USE-OPENSSL-RAND-HEX-64",
    "CHANGE-ME-JWT-SECRET",
    "CHANGE-ME-AGENT-TOKEN",
    "change-me-in-production",
    "change-me-jwt-secret",
    "change-me-agent-token",
}


def _is_weak(value: str) -> bool:
    return value in _INSECURE or len(value) < 24


def assert_production_secrets() -> None:
    if settings.DEBUG:
        return
    problems: list[str] = []
    if _is_weak(settings.SECRET_KEY):
        problems.append("SECRET_KEY")
    if _is_weak(settings.JWT_SECRET_KEY):
        problems.append("JWT_SECRET_KEY")
    if _is_weak(settings.HOST_AGENT_TOKEN):
        problems.append("HOST_AGENT_TOKEN")
    if problems:
        raise RuntimeError(
            "Refusing to start with insecure default secrets: " + ", ".join(problems)
        )
