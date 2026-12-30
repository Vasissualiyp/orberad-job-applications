"""A server in this process over core's fixture backend, with the stand-in bridge and the demo
source."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from agentctl_core.testing.web import InProcessServer
from agentctl_core.web.fixture.backend import FixtureBackend

from actl_job_applications.testing import DEMO
from helpers import plugin_contributors

BASE = "/api/x/job-applications/"


class Served:
    def __init__(self, server: InProcessServer, backend: FixtureBackend) -> None:
        self.server, self.backend = server, backend
        self.http = server.session()
        self.client = server.booted.services.require("job-applications.client")

    def get(self, path: str) -> Any:
        return self.http.get(BASE + path)

    def post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        return self.http.post(BASE + path, body or {})

    def act(self, path: str, **body: Any) -> Any:
        """A person's click that was confirmed."""
        return self.post(path, {"confirm": True, "via": "click", **body})

    def source_calls(self) -> list[tuple[str, dict[str, Any]]]:
        return self.demo.calls

    @property
    def demo(self) -> Any:
        source = next(s for s in self.client.tracker.sources() if s.id == "demo")
        return source.list.__self__


@contextmanager
def serving(*, demo: bool = True, **section: Any) -> Iterator[Served]:
    section = {"source": "demo" if demo else "assistant", **section}
    backend = FixtureBackend(seed=0)
    server = InProcessServer(
        [*plugin_contributors(), *([fresh_demo()] if demo else [])],
        backend=backend,
        settings={"plugins": {"job-applications": section}},
    )
    try:
        yield Served(server, backend)
    finally:
        server.stop()


def fresh_demo() -> Any:
    """The contributor DEMO, anew: its source records the calls of one test."""
    return type(DEMO)()
