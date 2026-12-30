"""Asking a source for its list: from the cache only, fresh, or the last good answer when the
source fails."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from orberad.kernel.clock import Clock

from orberad_job_applications.settings import Settings
from orberad_job_applications.sources import Source, SourceError

_NEGATIVE_S = 60


def stale_of(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    return {"since": str(value.get("since") or ""), "error": str(value.get("error") or "upstream")}


class ListReader:
    def __init__(self, settings: Callable[[], Settings], clock: Clock, log: logging.Logger) -> None:
        self._settings, self._clock, self._log = settings, clock, log
        self._unsupported: dict[str, float] = {}  # source id -> monotonic time it holds until

    def ask(
        self, source: Source, fresh: bool, cached_only: bool
    ) -> tuple[dict[str, Any] | None, dict[str, str] | None, str | None]:
        """(envelope, stale, error code)."""
        if not fresh and self._clock.monotonic() < self._unsupported.get(source.id, 0.0):
            return None, None, "unsupported"
        cached = source.cached_list or (lambda: None)
        try:
            if cached_only:
                env = cached()
                stale = stale_of(env.get("stale")) if env else None
                # An answer that is only past its ttl is not a failure to report.
                return env, None if stale and stale["error"] == "expired" else stale, None
            env = source.list(self._settings().queue, fresh)
            if not isinstance(env, dict) or env.get("ok") is False:
                raise SourceError("upstream", "bad answer")
        except SourceError as error:
            if error.kind == "unsupported":
                self._unsupported[source.id] = self._clock.monotonic() + _NEGATIVE_S
                return None, None, "unsupported"
            if error.kind == "not_configured":
                return None, None, "not_configured"
            return self._fallback(cached, error.kind)
        except Exception:
            self._log.warning("source %s: list failed", source.id, exc_info=True)
            return self._fallback(cached, "upstream")
        self._unsupported.pop(source.id, None)
        return env, stale_of(env.get("stale")), None

    def _fallback(
        self, cached: Callable[[], dict[str, Any] | None], kind: str
    ) -> tuple[dict[str, Any] | None, dict[str, str] | None, str | None]:
        try:
            env = cached()
        except Exception:
            env = None
        if not env:
            return None, None, "upstream"
        older = env.get("stale") if isinstance(env.get("stale"), dict) else {}
        return (
            env,
            {"since": str(older.get("since") or env.get("as_of") or ""), "error": kind},
            None,
        )
