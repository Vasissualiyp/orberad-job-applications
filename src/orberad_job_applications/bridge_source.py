"""The built-in source: the person's assistant, reached through the service `command-bridge.client`
(area `apps`). The only module that knows the shape of that service."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from typing import Any, BinaryIO

from orberad_job_applications.sources import Source, SourceError

_SHOW_TTL = 30
_ASK_TIMEOUT = 20
_EXPIRED = 1e-9
# Recorded in the bridge's audit line.
_CALLER = "job-applications"
OUTDATED = (
    "The command-bridge plugin is too old: version 0.2 or newer is needed "
    "(orberad plugin update command-bridge)."
)
_FEATURES = (
    ("files", "apps.file"),
    ("steps", "apps.step"),
    ("batches", "apps.batch"),
    ("ask", "ask"),
)


def outdated() -> Source:
    """The source "assistant" when the bridge is too old: it only says so."""

    def refuse(*_args: Any) -> dict[str, Any]:
        raise SourceError("not_configured", OUTDATED)

    return Source(
        id="assistant",
        label="Your assistant",
        list=refuse,
        show=refuse,
        available=lambda: False,
        features=frozenset,
        why=OUTDATED,
    )


def make(client: Any, *, ttl: Callable[[], int] = lambda: 60) -> Source:
    """The source "assistant" over a bridge client; `ttl` is how long a list answer is fresh."""

    def call(verb: str, params: dict[str, Any], **options: Any) -> dict[str, Any]:
        with translated():
            return client.call(verb, params, context_source=_CALLER, **options)

    @contextmanager
    def translated():
        try:
            yield
        except client.Error as error:
            raise SourceError(
                error.kind, error.message, current_rev=getattr(error, "current_rev", None)
            ) from None

    def list_(queue: int, fresh: bool) -> dict[str, Any]:
        # A fresh read uses a ttl that has always run out, not invalidate(): that would drop
        # the answer we still want to show as stale when the program fails.
        return call("apps.list", {"queue": queue}, ttl=_EXPIRED if fresh else ttl())

    def show(app_id: str) -> dict[str, Any]:
        return call("apps.show", {"id": app_id}, ttl=_SHOW_TTL)

    def fetch(app_id: str, key: str, out: BinaryIO, max_bytes: int) -> dict[str, Any]:
        with translated():
            env = client.fetch(
                "apps.file",
                {"id": app_id, "key": key},
                out=out,
                max_bytes=max_bytes,
                context_source=_CALLER,
            )
        return {name: env.get(name) for name in ("name", "mime", "bytes")}

    def step(params: dict[str, Any], dry_run: bool, if_rev: str | None) -> dict[str, Any]:
        return call("apps.step", params, write=True, dry_run=dry_run, if_rev=if_rev)

    def batch(params: dict[str, Any], dry_run: bool) -> dict[str, Any]:
        return call("apps.batch", params, write=True, dry_run=dry_run)

    def ask(params: dict[str, Any]) -> dict[str, Any]:
        return call("ask", params, timeout=_ASK_TIMEOUT)

    def available() -> bool:
        try:
            return bool(client.available("apps"))
        except client.Error:
            return False

    def features() -> frozenset[str]:
        try:
            return frozenset(name for name, verb in _FEATURES if client.supports(verb))
        except client.Error:
            return frozenset()

    def cached_list() -> dict[str, Any] | None:
        found = client.cached("apps.list ")
        return found[0][1] if found else None

    return Source(
        id="assistant",
        label="Your assistant",
        list=list_,
        show=show,
        available=available,
        features=features,
        fetch=fetch,
        step=step,
        batch=batch,
        ask=ask,
        cached_list=cached_list,
    )
