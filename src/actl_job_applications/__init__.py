"""The Job applications plugin of agentctl-core."""

from __future__ import annotations

from typing import Any

__version__ = "0.1.0"


class _Contributor:
    id = "job-applications"
    owner = "job-applications"
    requires: tuple[str, ...] = ()
    optional = ("command-bridge",)

    def register(self, api: Any) -> None:
        from actl_job_applications import assets, service, surfaces

        surfaces.register(api, service.register(api))
        assets.register(api)


contributor = _Contributor()
