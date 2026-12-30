"""A source over the invented data set that records its calls and can be told to fail, and the
contributor `DEMO` that adds it to a running program."""

from __future__ import annotations

from pathlib import Path
from typing import Any, BinaryIO

from orberad.kernel.clock import Clock, SystemClock

from orberad_job_applications.sources import SOURCES_POINT, Source, SourceError
from orberad_job_applications.testing import dataset

_ALL = frozenset({"files", "steps", "batches", "ask"})


class FakeSource:
    def __init__(
        self,
        *,
        fail: dict[str, str] | None = None,
        workdir_root: Path | None = None,
        features: frozenset[str] = _ALL,
        clock: Clock | None = None,
    ) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail = dict(fail or {})  # verb -> SourceError kind, or "hang"
        self._workdir_root = workdir_root
        self._features = features
        self._clock = clock or SystemClock()
        self._last: dict[str, Any] | None = None

    def _call(self, verb: str, params: dict[str, Any]) -> None:
        self.calls.append((verb, params))
        mode = self.fail.get(verb)
        if mode == "hang":
            self._clock.sleep(30)
            raise SourceError("upstream", "timed out after 30 s")
        if mode:
            raise SourceError(mode, f"the demo source fails: {mode}")

    def _list(self, queue: int, fresh: bool) -> dict[str, Any]:
        self._call("list", {"queue": queue, "fresh": fresh})
        self._last = dataset.list_answer(queue)
        return dataset.list_answer(queue)

    def _show(self, app_id: str) -> dict[str, Any]:
        self._call("show", {"id": app_id})
        try:
            answer = dataset.show_answer(app_id, workdir_root=self._workdir_root)
        except KeyError:
            raise SourceError("not_found", "No such application") from None
        if self._workdir_root is not None:
            (self._workdir_root / app_id).mkdir(parents=True, exist_ok=True)
        return answer

    def _fetch(self, app_id: str, key: str, out: BinaryIO, max_bytes: int) -> dict[str, Any]:
        self._call("fetch", {"id": app_id, "key": key})
        try:
            data, name, mime = dataset.file_bytes(app_id, key)
        except KeyError:
            raise SourceError("not_found", "No such file") from None
        if len(data) > max_bytes:
            raise SourceError("upstream", "file too large")
        out.write(data)
        return {"name": name, "mime": mime, "bytes": len(data)}

    def _step(self, params: dict[str, Any], dry_run: bool, if_rev: str | None) -> dict[str, Any]:
        self._call("step", {**params, "dry_run": dry_run, "if_rev": if_rev})
        return dataset.step_answer(params, dry_run)

    def _batch(self, params: dict[str, Any], dry_run: bool) -> dict[str, Any]:
        self._call("batch", {**params, "dry_run": dry_run})
        return dataset.batch_answer(params, dry_run)

    def _ask(self, params: dict[str, Any]) -> dict[str, Any]:
        self._call("ask", params)
        return {"ok": True, "accepted": True}

    def source(self) -> Source:
        return Source(
            id="demo",
            label="Demo data",
            list=self._list,
            show=self._show,
            available=lambda: True,
            features=lambda: self._features,
            fetch=self._fetch,
            step=self._step,
            batch=self._batch,
            ask=self._ask,
            cached_list=lambda: self._last,
        )


class Demo:
    """Contributor that adds the demo source, for browser tests and screenshots."""

    id = "job-applications-demo"
    owner = "job-applications-demo"
    requires = ("job-applications",)
    optional = ()

    def register(self, api: Any) -> None:
        work = api.paths.plugin_state_dir / self.owner / "demo-work"
        # The folders are made on the first show, not here.
        api.points.contribute(SOURCES_POINT, FakeSource(workdir_root=work).source())


DEMO = Demo()
