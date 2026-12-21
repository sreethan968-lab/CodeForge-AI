"""Regression tests for the separate, default-disabled CodeForge MCP server."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time

import httpx
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from app.core import database
from app.models.repository import RepositoryMetadata
from app.services.file_indexer import index_repository
from app.services.file_storage import save_files
from app.services.repository_storage import save_repository
from app.services.symbol_indexer import index_repository_structure

REPO_ROOT = Path(__file__).resolve().parents[1]
# Synthetic key used only to exercise redaction; not a real credential.
FAKE_OPENAI_KEY = "sk-abcdefghijklmnopqrstuvwxyz1234"


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _head(cwd: Path) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=cwd, text=True
    ).strip()


def _index_fixture_repo(
    tmp_path: Path,
    repository_id: str,
    name: str,
    files: dict[str, str],
) -> Path:
    worktree = tmp_path / "worktrees" / repository_id
    worktree.mkdir(parents=True)
    _git(worktree, "init", "-b", "main")
    _git(worktree, "config", "user.name", "CodeForge MCP Test")
    _git(worktree, "config", "user.email", "mcp-test@example.com")
    for relative, content in files.items():
        destination = worktree / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")
    _git(worktree, "add", ".")
    _git(worktree, "commit", "-m", "fixture")

    workspace = tmp_path / "repositories"
    workspace.mkdir(exist_ok=True)
    bare = workspace / repository_id
    shutil.copytree(worktree / ".git", bare)
    save_repository(
        RepositoryMetadata(
            id=repository_id,
            name=name,
            owner="test-owner",
            url=f"https://github.com/test-owner/{name}",
            branch="main",
            total_files=len(files),
            languages={"Python": sum(1 for path in files if path.endswith(".py"))},
            head_commit=_head(bare),
        )
    )
    indexed = index_repository(repository_id, bare)
    save_files(repository_id, indexed)
    index_repository_structure(repository_id, bare, indexed)
    return bare


@pytest.fixture
def mcp_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "codeforge.db")
    database.initialize_database()

    repo_a = "a" * 32
    repo_b = "b" * 32
    _index_fixture_repo(
        tmp_path,
        repo_a,
        "mcp-public",
        {
            "README.md": "# MCP fixture\n\nThis is a local test repository.\n",
            "app/main.py": "def main():\n    return 42\n\ndef helper():\n    return main()\n",
            "utils.py": "def helper():\n    return 42\n",
            ".env": "SECRET_TOKEN=supersecretvalue\n",
            "config_with_secret.py": f'API_KEY = "{FAKE_OPENAI_KEY}"\n',
            "notes.txt": "ordinary notes\n",
        },
    )
    _index_fixture_repo(
        tmp_path,
        repo_b,
        "mcp-private",
        {"private.py": "def secret():\n    return 'private'\n"},
    )

    env = os.environ.copy()
    env.update(
        {
            "CODEFORGE_DATA_DIR": str(tmp_path),
            "CODEFORGE_MCP_ENABLED": "true",
            "CODEFORGE_MCP_TRANSPORT": "stdio",
            "CODEFORGE_MCP_REPOSITORIES": repo_a,
            "CODEFORGE_MCP_MAX_FILE_CHARS": "5000",
        }
    )
    return tmp_path, repo_a, repo_b, env


@asynccontextmanager
async def _stdio_session(env: dict[str, str]):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server"],
        env=env,
        cwd=str(REPO_ROOT),
    )
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            yield session


async def _call(session: ClientSession, name: str, arguments: dict):
    result = await session.call_tool(name, arguments)
    text = result.content[0].text if result.content else ""
    return result, text


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = int(sock.getsockname()[1])
    sock.close()
    return port


def _wait_for_port(port: int, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"MCP HTTP server did not listen on port {port}")


def test_mcp_is_disabled_by_default() -> None:
    env = os.environ.copy()
    env["CODEFORGE_MCP_ENABLED"] = "false"
    env.pop("CODEFORGE_MCP_REPOSITORIES", None)
    result = subprocess.run(
        [sys.executable, "-m", "mcp_server"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 2
    assert "disabled by default" in result.stderr.lower()


def test_mcp_http_requires_token_before_start(mcp_workspace) -> None:
    _, repo_a, _, _ = mcp_workspace
    env = os.environ.copy()
    env.update(
        {
            "CODEFORGE_DATA_DIR": str(mcp_workspace[0]),
            "CODEFORGE_MCP_ENABLED": "true",
            "CODEFORGE_MCP_TRANSPORT": "streamable-http",
            "CODEFORGE_MCP_HOST": "127.0.0.1",
            "CODEFORGE_MCP_PORT": str(_free_port()),
            "CODEFORGE_MCP_REPOSITORIES": repo_a,
        }
    )
    env.pop("CODEFORGE_MCP_API_TOKEN", None)
    result = subprocess.run(
        [sys.executable, "-m", "mcp_server"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 2
    assert "API_TOKEN" in result.stderr


def test_mcp_remote_binding_requires_explicit_allow_remote(mcp_workspace) -> None:
    _, repo_a, _, _ = mcp_workspace
    env = os.environ.copy()
    env.update(
        {
            "CODEFORGE_DATA_DIR": str(mcp_workspace[0]),
            "CODEFORGE_MCP_ENABLED": "true",
            "CODEFORGE_MCP_TRANSPORT": "streamable-http",
            "CODEFORGE_MCP_HOST": "0.0.0.0",
            "CODEFORGE_MCP_PORT": str(_free_port()),
            "CODEFORGE_MCP_API_TOKEN": "remote-test-token-0123456789abcdef",
            "CODEFORGE_MCP_REPOSITORIES": repo_a,
        }
    )
    env.pop("CODEFORGE_MCP_ALLOW_REMOTE", None)
    result = subprocess.run(
        [sys.executable, "-m", "mcp_server"],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 2
    assert "ALLOW_REMOTE" in result.stderr


def test_mcp_stdio_tools_boundaries_and_redaction(mcp_workspace) -> None:
    _, repo_a, repo_b, env = mcp_workspace

    async def scenario() -> None:
        async with _stdio_session(env) as session:
            tools = await session.list_tools()
            assert {tool.name for tool in tools.tools} == {
                "list_repositories",
                "search_repository",
                "get_file_content",
                "find_symbol",
                "get_dependencies",
                "explain_code",
                "verify_claim",
                "get_research_metrics",
            }

            result, text = await _call(session, "list_repositories", {})
            assert not result.is_error
            listed = json.loads(text)
            assert [item["id"] for item in listed["repositories"]] == [repo_a]

            result, text = await _call(
                session,
                "get_file_content",
                {"repository": repo_a, "path": "README.md", "max_chars": 2000},
            )
            assert not result.is_error
            readme = json.loads(text)
            assert "MCP fixture" in readme["content"]

            result, text = await _call(
                session,
                "get_file_content",
                {"repository": repo_a, "path": ".env"},
            )
            assert result.is_error
            assert "FILE_EXCLUDED" in text

            for path in ("../README.md", "/etc/passwd"):
                result, text = await _call(
                    session,
                    "get_file_content",
                    {"repository": repo_a, "path": path},
                )
                assert result.is_error
                assert "PATH_OUTSIDE_REPOSITORY" in text or "INVALID_PATH" in text

            result, text = await _call(
                session,
                "get_file_content",
                {
                    "repository": repo_a,
                    "path": "config_with_secret.py",
                    "max_chars": 5000,
                },
            )
            assert not result.is_error
            secret_file = json.loads(text)
            assert secret_file["redacted"] is True
            assert FAKE_OPENAI_KEY not in secret_file["content"]
            assert "REDACTED" in secret_file["content"]

            result, text = await _call(
                session,
                "find_symbol",
                {"repository": repo_a, "query": "main", "kind": "function", "limit": 10},
            )
            assert not result.is_error
            symbols = json.loads(text)["symbols"]
            assert symbols and all(symbol["kind"] == "function" for symbol in symbols)
            assert any(symbol["name"] == "main" for symbol in symbols)

            result, text = await _call(
                session,
                "get_dependencies",
                {
                    "repository": repo_a,
                    "target": "app/main.py",
                    "direction": "outgoing",
                    "limit": 50,
                },
            )
            assert not result.is_error
            dependencies = json.loads(text)
            assert dependencies["root_nodes"]
            assert dependencies["edge_count"] > 0
            assert {edge["type"] for edge in dependencies["edges"]}

            result, text = await _call(
                session,
                "verify_claim",
                {
                    "repository": repo_a,
                    "claim_text": "README.md",
                    "claim_type": "file_path",
                },
            )
            assert not result.is_error
            verification = json.loads(text)
            assert verification["summary"]["supported"] == 1
            assert verification["has_unsupported_claims"] is False

            result, text = await _call(
                session,
                "search_repository",
                {"repository": repo_b, "query": "private", "limit": 3},
            )
            assert result.is_error
            assert "REPOSITORY_NOT_AUTHORIZED" in text

            result, text = await _call(session, "get_research_metrics", {})
            assert not result.is_error
            metrics = json.loads(text)
            assert "phase6_2" in metrics
            assert "phase6_3" in metrics
            assert "human_evaluation" in metrics
            assert "Not measured" in metrics["human_evaluation"]

    asyncio.run(scenario())


def test_mcp_explain_code_uses_ollama(mcp_workspace) -> None:
    _, repo_a, _, env = mcp_workspace
    try:
        available = httpx.get("http://127.0.0.1:11434/api/tags", timeout=2).status_code == 200
    except Exception:
        available = False
    if not available:
        pytest.skip("Ollama is unavailable for the live explain_code test")

    async def scenario() -> None:
        async with _stdio_session(env) as session:
            result, text = await _call(
                session,
                "explain_code",
                {
                    "repository": repo_a,
                    "question": "What does the main function return?",
                },
            )
            assert not result.is_error, text
            answer = json.loads(text)
            assert answer["provider"] == "ollama"
            assert answer["answer"]
            assert "No LLM is available" not in answer["answer"]

    asyncio.run(scenario())


def test_mcp_streamable_http_auth_and_tools(mcp_workspace) -> None:
    _, repo_a, _, _ = mcp_workspace
    port = _free_port()
    # Synthetic bearer token for the loopback HTTP test.
    token = "http-test-token-0123456789abcdef"
    env = os.environ.copy()
    env.update(
        {
            "CODEFORGE_DATA_DIR": str(mcp_workspace[0]),
            "CODEFORGE_MCP_ENABLED": "true",
            "CODEFORGE_MCP_TRANSPORT": "streamable-http",
            "CODEFORGE_MCP_HOST": "127.0.0.1",
            "CODEFORGE_MCP_PORT": str(port),
            "CODEFORGE_MCP_API_TOKEN": token,
            "CODEFORGE_MCP_REPOSITORIES": repo_a,
        }
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "mcp_server"],
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    url = f"http://127.0.0.1:{port}/mcp"
    try:
        _wait_for_port(port)

        async def scenario() -> None:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    url,
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {},
                    },
                )
                assert response.status_code == 401

                response = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {'wrong' * 20}"},
                    json={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {},
                    },
                )
                assert response.status_code == 401

            async with streamable_http_client(
                url,
                http_client=httpx.AsyncClient(
                    headers={"Authorization": f"Bearer {token}"}
                ),
            ) as streams:
                read, write = streams
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    assert "get_file_content" in {tool.name for tool in tools.tools}
                    result, text = await _call(
                        session,
                        "list_repositories",
                        {},
                    )
                    assert not result.is_error
                    assert [
                        item["id"] for item in json.loads(text)["repositories"]
                    ] == [repo_a]

        asyncio.run(scenario())
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()