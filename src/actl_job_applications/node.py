"""What `actl mcp` and `actl node call` load: the data core and the fleet tool. No web surfaces."""

from __future__ import annotations

from typing import Any


class _Node:
    id = "job-applications"
    owner = "job-applications"
    requires: tuple[str, ...] = ()
    optional = ("command-bridge",)

    def register(self, api: Any) -> None:
        from actl_job_applications import mcp_tool, service

        client = service.register(api)
        api.points.contribute("core.mcp_tools", mcp_tool.tool(client, client.links))


contributor = _Node()
