"""Run the separate CodeForge MCP server.

The server is disabled unless CODEFORGE_MCP_ENABLED=true. stdio is the default
local transport; Streamable HTTP requires a 32+ character bearer token and
loopback binding unless remote access is explicitly authorized.
"""

from __future__ import annotations

import sys

import uvicorn

from .config import MCPStartupError, load_config
from .security import BearerTokenMiddleware, build_transport_security
from .server import create_server


def main() -> int:
    try:
        config = load_config()
    except MCPStartupError as exc:
        print(f"CodeForge MCP startup error: {exc}", file=sys.stderr)
        return 2

    if not config.enabled:
        print(
            "CodeForge MCP is disabled by default. "
            "Set CODEFORGE_MCP_ENABLED=true and explicitly authorize repositories "
            "with CODEFORGE_MCP_REPOSITORIES before starting it.",
            file=sys.stderr,
        )
        return 2

    mcp = create_server(config)

    if config.transport == "stdio":
        print(
            "CodeForge MCP stdio server starting (local client only; no HTTP listener).",
            file=sys.stderr,
        )
        mcp.run(transport="stdio")
        return 0

    assert config.api_token is not None
    app = mcp.streamable_http_app(
        host=config.host,
        transport_security=build_transport_security(config),
    )
    app.add_middleware(BearerTokenMiddleware, token=config.api_token)
    print(
        f"CodeForge MCP Streamable HTTP listening on http://{config.host}:{config.port}/mcp "
        f"(bearer token required; remote={config.allow_remote}).",
        file=sys.stderr,
    )
    uvicorn.run(
        app,
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
        workers=1,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())