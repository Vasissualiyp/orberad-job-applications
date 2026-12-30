"""What the tracker raises, and the texts for a source that gives no list."""

from __future__ import annotations

from typing import Any

from orberad_job_applications import rows
from orberad_job_applications.sources import HTTP_BY_KIND, SourceError

TEXT = {
    "not_configured": "Connect a source: in config.toml, set command under "
    "[plugins.command-bridge] for your assistant, or source under [plugins.job-applications].",
    "unsupported": "Your assistant does not offer job applications (area apps).",
    "upstream": "Applications are unavailable right now.",
}


class TrackerError(Exception):
    """Maps one to one to a web HttpError."""

    def __init__(
        self, status: int, code: str, message: str, *, current_rev: str | None = None
    ) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.current_rev = current_rev


def bad(message: str) -> TrackerError:
    return TrackerError(400, "bad_request", message)


def not_found() -> TrackerError:
    return TrackerError(404, "not_found", "No such application.")


def unsupported(what: str) -> TrackerError:
    return TrackerError(501, "unsupported", f"This source has no {what}")


def from_source(error: SourceError) -> TrackerError:
    status, code = HTTP_BY_KIND[error.kind]
    message = error.message or TEXT.get(error.kind) or code
    if error.kind == "lock":
        message = "Changed elsewhere: reload"
    return TrackerError(status, code, message, current_rev=error.current_rev)


def check_id(app_id: Any) -> None:
    if not rows.valid_id(app_id):
        raise bad("Bad application id")
