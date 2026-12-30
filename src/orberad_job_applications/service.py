"""Puts the data core together at boot and offers it to other plugins as the service
`job-applications.client`."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, BinaryIO

from orberad.kernel.contrib import SettingsSchema

from orberad_job_applications import bridge_source, derive, settings, sources, stages
from orberad_job_applications.links import Links
from orberad_job_applications.notes import Notes
from orberad_job_applications.tracker import Tracker, TrackerError

CLIENT_SERVICE = "job-applications.client"
CLIENT_VERSION = "1.0"
_BRIDGE_SERVICE = "command-bridge.client"


class Client:
    """The public service. Every method raises `Error` (status, code, message) when it cannot
    answer."""

    Error = TrackerError
    STATUSES = tuple(s for s, *_ in stages.STATUSES)
    APPLIED = stages.APPLIED

    def __init__(
        self,
        tracker: Tracker,
        settings: Callable[[], settings.Settings],
        links: Links,
        log: logging.Logger,
    ) -> None:
        self.tracker = tracker  # this, `links` and `log` are for this plugin's own surfaces
        self.links, self.log = links, log
        self.settings = settings

    def available(self) -> bool:
        return self.tracker.source() is not None

    def order(self, status: str) -> int:
        return stages.order(status)

    def rows(self, *, cached_only: bool = True) -> list[dict[str, Any]]:
        return self.tracker.rows(cached_only=cached_only)

    def get(self, app_id: str) -> dict[str, Any]:
        return self.tracker.show(app_id)["app"]

    def is_live(self, row: dict[str, Any]) -> bool:
        return derive.is_live(row)

    def files(self, app_id: str, *, roles: tuple[str, ...] = ()) -> list[dict[str, Any]]:
        found = self.get(app_id)["files"]
        return [f for f in found if f["role"] in roles] if roles else found

    def open_file(self, app_id: str, key: str) -> tuple[BinaryIO, int, str]:
        """(file at position 0, size, safe name); the caller closes the file."""
        fh, size, name, _ = self.tracker.open_file(app_id, key)
        return fh, size, name

    def workdir(self, app_id: str) -> Path | None:
        """The application's folder when it is an existing directory on this machine."""
        value = self.tracker.workdir(app_id)
        if value is None:
            return None
        path = Path(value).expanduser()
        return path if path.is_dir() else None

    def step(
        self,
        app_id: str,
        action: str,
        *,
        to: str | None = None,
        note: str | None = None,
        option: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        return self.tracker.step(app_id, action, to=to, note=note, option=option, dry_run=dry_run)

    def ask(self, app_id: str, text: str) -> dict[str, Any]:
        return self.tracker.ask(app_id, text)


class _Late:
    """What is known only after boot."""

    def __init__(self) -> None:
        self.booted: Any = None
        self.builtin: tuple[sources.Source, ...] = ()
        self.file: Any = None  # this plugin's section of the config file

    def sources(self) -> tuple[sources.Source, ...]:
        if self.booted is None:
            return ()
        return self.builtin + self.booted.points.items(sources.SOURCES_POINT)

    def row_fields(self) -> tuple[sources.RowField, ...]:
        if self.booted is None:
            return ()
        return self.booted.points.items(sources.ROW_FIELDS_POINT)


def register(api: Any) -> Client:
    sources.define_points(api)
    api.points.contribute(
        "core.settings", SettingsSchema("job-applications", "server", settings.SCHEMA)
    )
    late = _Late()

    def current() -> settings.Settings:
        return settings.read(api.settings, late.file)

    tracker = Tracker(
        sources=late.sources,
        row_fields=late.row_fields,
        notes=Notes(api.store("notes"), api.clock),
        settings=current,
        clock=api.clock,
        log=api.log,
    )
    client = Client(tracker, current, Links(api.store("links"), api.clock), api.log)
    api.services.provide(CLIENT_SERVICE, client, version=CLIENT_VERSION)

    def ready(booted: Any) -> None:
        late.file = booted.config.section("plugins.job-applications")
        bridge = booted.services.get(_BRIDGE_SERVICE, ">=1.1,<2")  # 1.1: fetch names us
        if bridge is not None:
            late.builtin = (bridge_source.make(bridge, ttl=lambda: current().refresh_s),)
        elif booted.services.get(_BRIDGE_SERVICE, "<1.1") is not None:
            late.builtin = (bridge_source.outdated(),)
        late.booted = booted

    api.on_ready(ready)
    return client
