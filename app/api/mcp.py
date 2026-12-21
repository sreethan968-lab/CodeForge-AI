"""Read-only status/configuration endpoint for the separate MCP server."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/mcp", tags=["MCP"])


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _csv_count(name: str) -> int:
    return len([item for item in os.getenv(name, "").split(",") if item.strip()])


@router.get("/config")
def mcp_config() -> dict[str, Any]:
    transport = os.getenv("CODEFORGE_MCP_TRANSPORT", "stdio").strip().lower()
    enabled = _bool("CODEFORGE_MCP_ENABLED", False)
    remote_allowed = _bool("CODEFORGE_MCP_ALLOW_REMOTE", False)
    return {
        "enabled": enabled,
        "transport": transport if transport in {"stdio", "streamable-http"} else "stdio",
        "host": os.getenv("CODEFORGE_MCP_HOST", "127.0.0.1"),
        "port": int(os.getenv("CODEFORGE_MCP_PORT", "8765")),
        "auth_required": transport == "streamable-http",
        "remote_allowed": remote_allowed,
        "allowed_hosts_configured": _csv_count("CODEFORGE_MCP_ALLOWED_HOSTS") > 0,
        "allowed_origins_configured": _csv_count("CODEFORGE_MCP_ALLOWED_ORIGINS") > 0,
        "authorized_repository_count": _csv_count("CODEFORGE_MCP_REPOSITORIES"),
        "repository_allowlist_configured": _csv_count("CODEFORGE_MCP_REPOSITORIES") > 0,
        "require_ollama": _bool("CODEFORGE_MCP_REQUIRE_OLLAMA", True),
        "max_file_chars": int(os.getenv("CODEFORGE_MCP_MAX_FILE_CHARS", "20000")),
        "sdk_version": "2.4.0",
        "read_only": True,
        "managed_by_app": False,
        "tools": [
            "list_repositories",
            "search_repository",
            "get_file_content",
            "find_symbol",
            "get_dependencies",
            "explain_code",
            "verify_claim",
            "get_research_metrics",
        ],
        "security_notes": [
            "Disabled unless CODEFORGE_MCP_ENABLED=true.",
            "stdio is local-only; Streamable HTTP requires a bearer token and loopback by default.",
            "Remote binding requires CODEFORGE_MCP_ALLOW_REMOTE and explicit hosts/origins.",
            "Repository access is allowlist-backed; secret paths are excluded/redacted.",
            "No write, edit, shell, or code-execution tools.",
            "Ollama is local/private; paid OpenAI providers are blocked.",
        ],
        "start_command": ".venv\\Scripts\\python.exe -m mcp_server",
    }