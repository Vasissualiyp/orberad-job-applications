"""The files of the page: one entry module and one style sheet."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agentctl_core.kernel.contrib import AssetBundle


def register(api: Any) -> None:
    static = str(Path(__file__).parent / "static")
    bundle = AssetBundle("job-applications", static, entries=("entry.js",), css=("apps.css",))
    api.points.contribute("core.assets", bundle)
