"""Which applications a person gave to which agent (`links.json` of the
plugin's state).

An application is given by a person's own act: starting the agent from it, or typing its
`@app:<id>` into a message to the agent. These links are all an agent's access rests on. The
`refs` of an agent's record are not: `actl new --ref` sets them, and an agent can run it."""

from __future__ import annotations

from agentctl_core.kernel.clock import Clock, iso
from agentctl_core.kernel.store import JsonStore

from actl_job_applications import rows

REF_KEY = "job-applications"  # in the record of an agent: the application its card belongs to
MAX_PER_AGENT = 50
BY = ("start", "message")


def _agents(data: dict) -> dict[str, list[dict[str, str]]]:
    """The stored map, without anything that is not shaped like a link."""
    agents = data.get("agents")
    if not isinstance(agents, dict):
        return {}
    return {
        ref: [e for e in entries if isinstance(e, dict) and rows.valid_id(e.get("id"))]
        for ref, entries in agents.items()
        if isinstance(entries, list)
    }


class Links:
    def __init__(self, store: JsonStore, clock: Clock) -> None:
        self._store, self._clock = store, clock

    def add(self, ref: str, app_id: str, *, by: str) -> None:
        """Note that the application was given to the agent; a second time moves it to the end."""
        if not ref or by not in BY or not rows.valid_id(app_id):
            return

        def change(data: dict) -> dict:
            agents = _agents(data)
            entries = [e for e in agents.get(ref, []) if e["id"] != app_id]
            entries.append({"id": app_id, "at": iso(clock=self._clock), "by": by})
            agents[ref] = entries[-MAX_PER_AGENT:]
            return {**data, "agents": agents}

        self._store.update(change)

    def of(self, ref: str) -> list[str]:
        """The application ids linked to the agent, newest first."""
        return [e["id"] for e in reversed(_agents(self._store.read()).get(ref, []))]
