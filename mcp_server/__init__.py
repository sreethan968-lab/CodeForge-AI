"""Separate, default-disabled CodeForge MCP server package."""

from .config import MCPServerConfig, MCPStartupError, load_config

__all__ = ["MCPServerConfig", "MCPStartupError", "load_config"]
__version__ = "1.0.0"