"""What the plugin gives the web server and the command line: routes, rate limits, the command
`orberad job-applications`, `@app:` in messages and the fleet tool."""

from __future__ import annotations

from typing import Any

from orberad.kernel.contrib import CliCommand, Policy, RateCategory, Route
from orberad.kernel.lazy import lazy

from orberad_job_applications import mcp_tool, refs
from orberad_job_applications.service import Client

BASE = "/api/x/job-applications/"
_RATES = (
    ("job-applications-read", 120),
    ("job-applications-fresh", 6),
    ("job-applications-file", 30),
    ("job-applications-preview", 30),
    ("job-applications-act", 10),
)


def _get(rate: str = "read", audit: str | None = None) -> Policy:
    name = f"job-applications.{audit}" if audit else None
    return Policy(role="owner", rate=f"job-applications-{rate}", audit=name)


def _preview(rate: str = "preview") -> Policy:
    return Policy(role="owner", rate=f"job-applications-{rate}", own_rate=True, max_body=16384)


def _act(audit: str, rate: str | None = "job-applications-act") -> Policy:
    # audit_text off: the line keeps ids and lengths, never a note, a message or a task
    return Policy(
        role="owner",
        human=True,
        rate=rate,
        audit=f"job-applications.{audit}",
        audit_text=False,
        max_body=65536,
    )


ROUTES = (
    ("GET", "list", "routes:get_list", _get()),
    ("POST", "refresh", "routes:post_refresh", _preview("fresh")),
    ("GET", "status", "routes:get_status", _get()),
    ("GET", "apps/{id}", "routes:get_app", _get()),
    ("GET", "apps/{id}/files/{key}", "routes_files:get_file", _get("file", "file")),
    ("GET", "apps/{id}/files/{key}/text", "routes_files:get_text", _get("file", "file")),
    ("GET", "apps/{id}/packet", "routes_files:get_packet", _get("file", "packet")),
    ("POST", "apps/{id}/notes", "routes:post_notes", Policy(role="owner", max_body=16384)),
    ("POST", "apps/{id}/step/preview", "routes_actions:post_step_preview", _preview()),
    ("POST", "apps/{id}/step", "routes_actions:post_step", _act("step")),
    ("POST", "batch/preview", "routes_actions:post_batch_preview", _preview()),
    ("POST", "batch", "routes_actions:post_batch", _act("batch")),
    ("POST", "apps/{id}/ask", "routes_actions:post_ask", _act("ask")),
    ("POST", "apps/{id}/start/preview", "routes_actions:post_start_preview", _preview()),
    ("POST", "apps/{id}/start", "routes_actions:post_start", _act("start", "start")),
    ("POST", "hide-cancelled", "routes:post_hide_cancelled", _act("hide", None)),
    ("POST", "restore-hidden", "routes:post_restore_hidden", _act("hide", None)),
)


def register(api: Any, client: Client) -> None:
    for name, per_minute in _RATES:
        api.points.contribute("core.rate_limits", RateCategory(name, per_minute))
    for method, path, target, policy in ROUTES:
        handler = lazy(f"orberad_job_applications.{target}")
        api.points.contribute("core.routes", Route(method, BASE + path, handler, policy))
    api.points.contribute(
        "core.cli",
        CliCommand(
            name="job-applications",
            help="job applications: list, show, download",
            target="orberad_job_applications.cli:COMMAND",
            # an agent reads through the fleet tool, which gives it only what it was given
            inside_agent="refuse",
        ),
    )

    typed = refs.Typed()
    api.points.contribute("core.refs", refs.resolver(client.tracker, typed))
    api.bus.subscribe(
        "agent.sent", lambda event: refs.link_message(client.links, typed, api.log, event)
    )
    api.points.contribute("core.mcp_tools", mcp_tool.tool(client, client.links))
