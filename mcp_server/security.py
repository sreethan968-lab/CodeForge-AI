"""Security boundaries for the read-only CodeForge MCP server."""

from __future__ import annotations

import re
import secrets
from pathlib import Path, PurePosixPath
from typing import Any, Iterable
from urllib.parse import urlsplit, urlunsplit

from mcp.server.mcpserver.exceptions import ToolError
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.core.config import settings
from app.models.repository import RepositoryMetadata
from app.models.repository_file import RepositoryFile
from app.services.file_reader import read_file_content
from app.services.repository_service import WORKSPACE
from app.services.repository_storage import list_repositories


class MCPError(ToolError):
    """A tool error that does not expose secrets or unauthorized repository data."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


SECRET_BASENAMES = {
    ".env",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    "credentials",
    "credentials.json",
    "secrets",
    "secrets.yaml",
    "secrets.yml",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}

SECRET_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".jks",
    ".keystore",
    ".ppk",
    ".kdbx",
    ".tfvars",
    ".tfstate",
    ".tfstate.backup",
}

VCS_PARTS = {".git", ".hg", ".svn"}


def is_excluded_path(path: str) -> bool:
    """Return True for VCS metadata, credentials, keys, and environment files."""

    normalized = path.replace("\\", "/")
    pure = PurePosixPath(normalized)
    parts = pure.parts
    name = pure.name.lower()
    if any(part in VCS_PARTS for part in parts):
        return True
    if any(part == ".env" for part in parts):
        return True
    if name == ".env" or name.startswith(".env."):
        return True
    if name in SECRET_BASENAMES or name.startswith("service-account"):
        return True
    if name.endswith(tuple(SECRET_SUFFIXES)):
        return True
    if name in {"npmrc", "pypirc", "netrc", "git-credentials"}:
        return True
    return False


_PRIVATE_KEY = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----",
    re.DOTALL,
)
_GITHUB = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")
_OPENAI = re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}\b")
_AWS_ACCESS = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
_GOOGLE = re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")
_SLACK = re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")
_GENERIC_ASSIGNMENT = re.compile(
    r"(?i)\b(api[_-]?key|secret|token|password|passwd|client[_-]?secret)\b"
    r"\s*[:=]\s*['\"]([^'\"]{8,})['\"]"
)


def redact_secrets(text: str) -> tuple[str, int]:
    """Redact high-confidence secret assignments and key material."""

    count = 0

    def replace_private_key(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return "REDACTED_PRIVATE_KEY"

    text = _PRIVATE_KEY.sub(replace_private_key, text)

    def replace_pattern(pattern: re.Pattern[str], replacement: str) -> None:
        nonlocal text, count
        text, replacements = pattern.subn(replacement, text)
        count += replacements

    replace_pattern(_GITHUB, "REDACTED_GITHUB_TOKEN")
    replace_pattern(_OPENAI, "REDACTED_OPENAI_KEY")
    replace_pattern(_AWS_ACCESS, "REDACTED_AWS_ACCESS_KEY")
    replace_pattern(_GOOGLE, "REDACTED_GOOGLE_API_KEY")
    replace_pattern(_SLACK, "REDACTED_SLACK_TOKEN")

    def replace_assignment(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return f"{match.group(1)}: REDACTED"

    text = _GENERIC_ASSIGNMENT.sub(replace_assignment, text)
    return text, count


def safe_repository_url(url: str) -> str:
    """Return a repository URL without user credentials or query/fragment."""

    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    return urlunsplit((parts.scheme, host, parts.path, "", ""))


def _matches_identifier(
    repository: RepositoryMetadata, identifier: str
) -> bool:
    return (
        repository.id == identifier
        or repository.name == identifier
        or safe_repository_url(repository.url) == safe_repository_url(identifier)
    )


class RepositoryPolicy:
    """Allowlist enforcement for repositories exposed by MCP tools."""

    def __init__(self, allowed_identifiers: Iterable[str]) -> None:
        self.allowed_identifiers = tuple(
            item.strip() for item in allowed_identifiers if item.strip()
        )

    def authorized_repositories(self) -> list[RepositoryMetadata]:
        if not self.allowed_identifiers:
            return []
        repositories = list_repositories()
        authorized: list[RepositoryMetadata] = []
        for identifier in self.allowed_identifiers:
            matches = [
                repository
                for repository in repositories
                if _matches_identifier(repository, identifier)
            ]
            if len(matches) == 1:
                authorized.append(matches[0])
            elif not matches:
                raise MCPError(
                    "REPOSITORY_NOT_AUTHORIZED",
                    "One or more CODEFORGE_MCP_REPOSITORIES entries do not match a known repository.",
                )
            else:
                raise MCPError(
                    "AMBIGUOUS_REPOSITORY_AUTHORIZATION",
                    "A CODEFORGE_MCP_REPOSITORIES entry matches multiple repositories; use repository IDs.",
                )
        return authorized

    def get(self, identifier: str) -> RepositoryMetadata:
        authorized = self.authorized_repositories()
        matches = [
            repository for repository in authorized if _matches_identifier(repository, identifier)
        ]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise MCPError(
                "REPOSITORY_NOT_AUTHORIZED",
                "Repository is not authorized for this MCP server.",
            )
        raise MCPError(
            "AMBIGUOUS_REPOSITORY",
            "Repository identifier is ambiguous; use the repository ID.",
        )


def repository_path(repository_id: str) -> Path:
    return WORKSPACE / repository_id


def resolve_file(
    repository: RepositoryMetadata, path: str
) -> RepositoryFile:
    if not path or path != path.strip():
        raise MCPError("INVALID_PATH", "Path must be non-empty and have no surrounding whitespace.")
    if "\\" in path:
        raise MCPError("INVALID_PATH", "Use POSIX-style paths with '/' separators.")
    pure = PurePosixPath(path)
    if pure.is_absolute() or ".." in pure.parts:
        raise MCPError("PATH_OUTSIDE_REPOSITORY", "Path escapes the authorized repository.")
    normalized = str(pure)
    if is_excluded_path(normalized):
        raise MCPError("FILE_EXCLUDED", "File is excluded by the MCP secret policy.")
    from app.services.file_storage import list_files

    matches = [file for file in list_files(repository.id) if file.path == normalized]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise MCPError("FILE_NOT_FOUND", "File is not present in the authorized repository index.")
    raise MCPError("AMBIGUOUS_FILE", "Path matches multiple indexed files.")


def read_authorized_file(
    repository: RepositoryMetadata, path: str, max_chars: int
) -> dict[str, Any]:
    file = resolve_file(repository, path)
    try:
        content = read_file_content(repository_path(repository.id), file)
    except Exception as exc:
        raise MCPError("FILE_UNAVAILABLE", "File content is not readable through the MCP boundary.") from exc
    redacted, redaction_count = redact_secrets(content.content)
    truncated = len(redacted) > max_chars
    return {
        "repository_id": repository.id,
        "path": file.path,
        "language": file.language,
        "size_bytes": content.size_bytes,
        "line_count": content.line_count,
        "content": redacted[:max_chars],
        "truncated": truncated,
        "returned_chars": min(len(redacted), max_chars),
        "redacted": redaction_count > 0,
        "redaction_count": redaction_count,
    }


def ensure_provider(require_ollama: bool) -> None:
    llm_provider = settings.llm_provider.lower()
    embedding_provider = settings.embedding_provider.lower()
    if llm_provider == "openai" or embedding_provider == "openai":
        raise MCPError(
            "PAID_PROVIDER_BLOCKED",
            "The MCP server only permits local providers; OpenAI API access is disabled.",
        )
    if require_ollama and llm_provider != "ollama":
        raise MCPError(
            "PROVIDER_NOT_ALLOWED",
            "CODEFORGE_MCP_REQUIRE_OLLAMA is enabled; set LLM_PROVIDER=ollama for MCP explanations.",
        )


def build_transport_security(config: Any):
    from mcp.server.lowlevel.server import TransportSecuritySettings

    if config.is_local_http:
        allowed_hosts = list(config.allowed_hosts) or [
            "127.0.0.1:*",
            "localhost:*",
            "[::1]:*",
        ]
        allowed_origins = list(config.allowed_origins) or ["*"]
    else:
        allowed_hosts = list(config.allowed_hosts)
        allowed_origins = list(config.allowed_origins)
    return TransportSecuritySettings(
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )


class BearerTokenMiddleware:
    """Require a long-lived bearer token for Streamable HTTP transport."""

    def __init__(self, app: Any, token: str) -> None:
        self.app = app
        self.token = token

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        scheme, _, value = headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not secrets.compare_digest(value, self.token):
            response = JSONResponse({"error": "unauthorized"}, status_code=401)
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)