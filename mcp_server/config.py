"""Configuration and startup guards for the separate CodeForge MCP server."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Transport = Literal["stdio", "streamable-http"]


class MCPStartupError(RuntimeError):
    """Raised when the MCP server would violate its security defaults."""


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise MCPStartupError(f"{name} must be an integer.") from exc
    if not minimum <= value <= maximum:
        raise MCPStartupError(f"{name} must be between {minimum} and {maximum}.")
    return value


def _env_csv(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "")
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class MCPServerConfig:
    enabled: bool
    transport: Transport
    host: str
    port: int
    api_token: str | None
    allow_remote: bool
    allowed_hosts: tuple[str, ...]
    allowed_origins: tuple[str, ...]
    repositories: tuple[str, ...]
    max_file_chars: int
    require_ollama: bool
    log_level: str

    @property
    def is_local_http(self) -> bool:
        return self.transport == "streamable-http" and self.host in {
            "127.0.0.1",
            "localhost",
            "::1",
        }


def load_config() -> MCPServerConfig:
    transport_raw = os.getenv("CODEFORGE_MCP_TRANSPORT", "stdio").strip().lower()
    if transport_raw not in {"stdio", "streamable-http"}:
        raise MCPStartupError(
            "CODEFORGE_MCP_TRANSPORT must be 'stdio' or 'streamable-http'."
        )
    transport = transport_raw  # type: ignore[assignment]

    host = os.getenv("CODEFORGE_MCP_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port = _env_int("CODEFORGE_MCP_PORT", 8765, 1, 65535)
    token = os.getenv("CODEFORGE_MCP_API_TOKEN") or None
    allow_remote = _env_bool("CODEFORGE_MCP_ALLOW_REMOTE", False)
    require_ollama = _env_bool("CODEFORGE_MCP_REQUIRE_OLLAMA", True)
    enabled = _env_bool("CODEFORGE_MCP_ENABLED", False)
    log_level = os.getenv("CODEFORGE_MCP_LOG_LEVEL", "INFO").strip().upper()

    if transport == "streamable-http":
        if token is None or len(token) < 32:
            raise MCPStartupError(
                "Streamable HTTP requires CODEFORGE_MCP_API_TOKEN with at least "
                "32 characters. Keep the server disabled unless this is set."
            )
        if not allow_remote and not _is_loopback(host):
            raise MCPStartupError(
                "Non-loopback MCP binding requires "
                "CODEFORGE_MCP_ALLOW_REMOTE=true and explicit host/origin settings."
            )
        if allow_remote:
            allowed_hosts = _env_csv("CODEFORGE_MCP_ALLOWED_HOSTS")
            allowed_origins = _env_csv("CODEFORGE_MCP_ALLOWED_ORIGINS")
            if not allowed_hosts or not allowed_origins:
                raise MCPStartupError(
                    "Remote MCP binding requires CODEFORGE_MCP_ALLOWED_HOSTS and "
                    "CODEFORGE_MCP_ALLOWED_ORIGINS to be explicit."
                )
        else:
            allowed_hosts = _env_csv("CODEFORGE_MCP_ALLOWED_HOSTS")
            allowed_origins = _env_csv("CODEFORGE_MCP_ALLOWED_ORIGINS")
    else:
        allowed_hosts = ()
        allowed_origins = ()

    return MCPServerConfig(
        enabled=enabled,
        transport=transport,
        host=host,
        port=port,
        api_token=token,
        allow_remote=allow_remote,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
        repositories=_env_csv("CODEFORGE_MCP_REPOSITORIES"),
        max_file_chars=_env_int("CODEFORGE_MCP_MAX_FILE_CHARS", 20_000, 1, 200_000),
        require_ollama=require_ollama,
        log_level=log_level,
    )


def _is_loopback(host: str) -> bool:
    return host in {"127.0.0.1", "localhost", "::1"} or host.startswith("127.")