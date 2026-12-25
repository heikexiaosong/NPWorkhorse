"""Load MCP server configs from a standard ``.mcp.json`` file.

The google-antigravity SDK has no built-in ``.mcp.json`` loader, so this module
parses the de-facto standard format (used by Claude Code / Cursor / VS Code)
and converts each entry into ``McpStdioServer`` / ``McpStreamableHttpServer``
objects that can be passed via ``AgentConfig.mcp_servers``.

Supported entry fields (all optional unless noted):
- ``command`` (stdio, mutually exclusive with ``url``): command to spawn.
- ``args``: list of arguments for the stdio command.
- ``env``: extra environment variables for the stdio subprocess.
- ``url`` (http, mutually exclusive with ``command``): Streamable HTTP endpoint.
- ``headers``: extra HTTP headers for the http connection.
- ``timeout``: http connection timeout in seconds (default 30.0).
- ``timeout_seconds``: connect/list-tools timeout for either type.
- ``enabled_tools`` / ``disabled_tools``: tool allow/denylist (mutually exclusive).
- ``disabled``: set true to skip this server without deleting it.
"""

from collections.abc import Collection
import json
from pathlib import Path

from google.antigravity.types import (
    McpServerConfig,
    McpStdioServer,
    McpStreamableHttpServer,
)

DEFAULT_MCP_CONFIG_FILE = ".mcp.json"


def load_mcp_servers(
    config_path: str | Path = DEFAULT_MCP_CONFIG_FILE,
    *,
    include_names: Collection[str] | None = None,
) -> list[McpServerConfig]:
    """Load MCP server configs from a .mcp.json file.

    Args:
        config_path: Path to the config file. Relative paths resolve against
            the current working directory (i.e. the workspace root).
        include_names: Optional collection of server names to include. When
            provided, only enabled servers whose name is in this collection
            are loaded.

    Returns:
        A list of MCP server config objects; empty when the file is missing.
    """
    path = Path(config_path)
    if not path.exists():
        return []

    raw = json.loads(path.read_text(encoding="utf-8"))
    servers_raw = raw.get("mcpServers", {})
    if not isinstance(servers_raw, dict):
        raise ValueError(f"{path}: 'mcpServers' 必须是对象")

    allowed = set(include_names) if include_names is not None else None
    servers: list[McpServerConfig] = []
    for name, spec in servers_raw.items():
        if not isinstance(spec, dict):
            raise ValueError(f"{path}: mcpServers.{name} 必须是对象")
        if spec.get("disabled"):
            continue
        if allowed is not None and name not in allowed:
            continue

        common: dict = {
            "name": name,  # SDK 会校验 ^[a-zA-Z0-9_-]+$
            "timeout_seconds": spec.get("timeout_seconds"),
            "enabled_tools": spec.get("enabled_tools"),
            "disabled_tools": spec.get("disabled_tools"),
        }

        if "command" in spec:
            servers.append(
                McpStdioServer(
                    command=spec["command"],
                    args=spec.get("args", []),
                    env=spec.get("env"),
                    **common,
                )
            )
        elif "url" in spec:
            servers.append(
                McpStreamableHttpServer(
                    url=spec["url"],
                    headers=spec.get("headers"),
                    timeout=spec.get("timeout", 30.0),
                    **common,
                )
            )
        else:
            raise ValueError(
                f"{path}: mcpServers.{name} 缺少 'command'(stdio) 或 'url'(http) 字段"
            )
    return servers
