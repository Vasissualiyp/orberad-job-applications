"""The server of the browser tests. (Not in conftest.py: a test must be able to import it by a name
of its own.)"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from orberad.testing import plugins, web

ROOT = Path(__file__).resolve().parents[2]
BASE = "/api/x/job-applications/"
DEMO = "orberad_job_applications.testing:DEMO"
CONTRIB = f"{DEMO},ext_sample:FLAKY"


class Server:
    def __init__(self, running: web.ServerProcess, faults: Path) -> None:
        self.running, self.url, self.faults = running, running.url, faults
        self.http = web.pair(running.url, running.pair_link)

    def link(self) -> str:
        return self.http.post("/api/pair", {"via": "click"}).json()["link"]

    def get(self, path: str) -> dict:
        reply = self.http.get(BASE + path)
        assert reply.status == 200, (path, reply.body, self.running.stderr)
        return reply.json()

    def post(self, path: str, body: dict) -> dict:
        reply = self.http.post(BASE + path, {"via": "click", **body})
        assert reply.status == 200, (path, reply.body, self.running.stderr)
        return reply.json()

    def row(self, app_id: str) -> dict:
        listed = self.get("list")
        return next(r for r in (*listed["apps"], *listed["queue"]) if r["id"] == app_id)

    def fail(self, what: str) -> None:
        """What the source `flaky` does wrong from now on, as `verb:kind`; "" is nothing."""
        self.faults.write_text(what)


@contextmanager
def serving(
    tmp_path: Path,
    monkeypatch,
    *,
    source: str = "demo",
    contrib: str = CONTRIB,
) -> Iterator[Server]:
    monkeypatch.setenv("ORBERAD_HOME", str(tmp_path / "server"))
    home = plugins.home_with(ROOT, tmp_path / "server")
    (home / "config" / "config.toml").write_text(
        f'[plugins.job-applications]\nsource = "{source}"\n'
    )
    faults = tmp_path / "faults"
    faults.write_text("")
    env = {
        "ORBERAD_HOME": str(home),
        "ORBERAD_CONTRIB": contrib,
        "ORBERAD_JA_FAULTS": str(faults),
        "PYTHONPATH": str(Path(__file__).parent),  # for ext_sample
    }
    with web.ServerProcess("--fixture", "--seed", "0", env=env) as running:
        yield Server(running, faults)
