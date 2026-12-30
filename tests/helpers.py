"""Boot core with the plugin for tests, and small builders of rows."""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from agentctl_core.builtin import contributors, disabled_owners
from agentctl_core.kernel.boot import Booted
from agentctl_core.kernel.boot import boot as core_boot
from agentctl_core.kernel.clock import FakeClock
from agentctl_core.kernel.config import load
from agentctl_core.kernel.paths import Paths
from agentctl_core.kernel.store import JsonStore

import standin_bridge
from actl_job_applications import contributor, rows
from actl_job_applications.notes import Notes
from actl_job_applications.settings import Settings
from actl_job_applications.tracker import Tracker

TODAY = "2030-03-15"
ACTIONS = ("advance", "improve", "submitted", "withdraw", "status")


def plugin_contributors(*, bridge: str = "standin") -> list[Any]:
    found = [standin_bridge.CONTRIBUTOR] if bridge == "standin" else []
    return [*found, contributor]


def boot(
    tmp_path: Path, *, extra: Sequence[Any] = (), config: str = "", backend: str = "fixture"
) -> Booted:
    paths = Paths.from_env()
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    paths.config_file.write_text(config)
    loaded = load(paths)
    found = contributors(config=loaded, env=os.environ, backend=backend, extra=extra)
    return core_boot(found, paths=paths, config=loaded, disabled=disabled_owners(loaded))


def row(**fields: Any) -> dict[str, Any]:
    """A normalized row from a small source row."""
    queue = fields.pop("queue", False)
    raw = {"id": "a-1", "company": "Example Software", "title": "Data Steward", **fields}
    return rows.normalize_row(
        raw, today=TODAY, score_keys=("fit",), action_ids=ACTIONS, queue=queue
    )


def tracker(
    tmp_path: Path,
    *sources: Any,
    clock: FakeClock | None = None,
    settings: Settings | None = None,
    fields: Sequence[Any] = (),
) -> Tracker:
    """A tracker over the given sources, without booting core."""
    clock = clock or FakeClock()
    return Tracker(
        sources=lambda: sources,
        row_fields=lambda: tuple(fields),
        notes=Notes(JsonStore(tmp_path / "notes.json", clock=clock), clock),
        settings=lambda: settings or Settings(),
        clock=clock,
        log=logging.getLogger("actl.job-applications"),
    )
