r"""Manual local MCP client smoke test.

Run with the same environment variables used to start the server, for example:

    $env:CODEFORGE_MCP_ENABLED="true"
    $env:CODEFORGE_MCP_TRANSPORT="stdio"
    $env:CODEFORGE_MCP_REPOSITORIES="<repository-id>"
    .\.venv\Scripts\python.exe -m mcp_server.client_test --repository <id> --path README.md
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

REPO_ROOT = Path(__file__).resolve().parents[1]


async def _main(args: argparse.Namespace) -> int:
    env = os.environ.copy()
    env.setdefault("CODEFORGE_MCP_TRANSPORT", "stdio")
    if env.get("CODEFORGE_MCP_ENABLED", "").lower() not in {"1", "true", "yes", "on"}:
        print("Set CODEFORGE_MCP_ENABLED=true before using the MCP client.", file=sys.stderr)
        return 2

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server"],
        env=env,
        cwd=str(REPO_ROOT),
    )
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()

            def text(result) -> str:
                return result.content[0].text if result.content else ""

            repositories = await session.call_tool("list_repositories", {})
            print(json.dumps(json.loads(text(repositories)), indent=2))

            if args.repository and args.path:
                content = await session.call_tool(
                    "get_file_content",
                    {
                        "repository": args.repository,
                        "path": args.path,
                        "max_chars": args.max_chars,
                    },
                )
                print(json.dumps(json.loads(text(content)), indent=2))
                return 0 if not content.is_error else 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a local read-only CodeForge MCP client smoke test.")
    parser.add_argument("--repository", help="Authorized repository ID or name")
    parser.add_argument("--path", help="Repository-relative file path to read")
    parser.add_argument("--max-chars", type=int, default=20_000)
    args = parser.parse_args()
    if bool(args.repository) != bool(args.path):
        parser.error("--repository and --path must be provided together")
    return asyncio.run(_main(args))


if __name__ == "__main__":
    raise SystemExit(main())