"""Two test contributors: SAMPLE extends the page the way another plugin does (a button, a section
and a chip), and FLAKY is the demo source that fails as a file says."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from orberad.kernel.contrib import AssetBundle

from orberad_job_applications.sources import SOURCES_POINT, Source
from orberad_job_applications.testing import FakeSource


class _Sample:
    id = "ja-sample"
    owner = "ja-sample"
    requires = ("job-applications",)
    optional = ()

    def register(self, api: Any) -> None:
        static = str(Path(__file__).parent / "web")
        bundle = AssetBundle("ja-sample", static, entries=("sample.js",))
        api.points.contribute("core.assets", bundle)


class _Faulty(FakeSource):
    def _call(self, verb: str, params: dict[str, Any]) -> None:
        wrong = Path(os.environ["ORBERAD_JA_FAULTS"]).read_text().strip()
        name, _, kind = wrong.partition(":")
        self.fail = {name: kind} if kind else {}
        super()._call(verb, params)


class _Flaky:
    id = "ja-flaky"
    owner = "ja-flaky"
    requires = ("job-applications",)
    optional = ()

    def register(self, api: Any) -> None:
        if not os.environ.get("ORBERAD_JA_FAULTS"):
            return
        found = _Faulty(workdir_root=api.paths.plugin_state_dir / self.owner).source()
        fields = {**found.__dict__, "id": "flaky", "label": "Flaky data"}
        api.points.contribute(SOURCES_POINT, Source(**fields))


SAMPLE = _Sample()
FLAKY = _Flaky()
