"""A stand-in for the plugin command-bridge: its service in process, answering the area `apps` from
the invented data set, with the caching and stale answers of the contract."""

from __future__ import annotations

import io
import json
from typing import Any

from orberad.kernel.clock import Clock, SystemClock, iso

from orberad_job_applications.testing import area

_EXIT_KINDS = ("forbidden", "not_found", "usage", "unsupported")  # never answered from the cache


class Error(Exception):
    def __init__(self, kind: str, message: str = "", *, current_rev: str | None = None) -> None:
        super().__init__(message or kind)
        self.kind, self.message, self.current_rev = kind, message, current_rev
        self.stale = None


class StandinClient:
    Error = Error

    def __init__(self, clock: Clock | None = None) -> None:
        self.clock = clock or SystemClock()
        self.configured = True
        self.areas = {"apps": "1.0"}
        self.fail: dict[str, str] = {}  # verb -> kind
        self.calls: list[tuple[str, dict[str, Any]]] = []  # (verb, request)
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def _verbs(self) -> set[str]:
        found = {f"apps.{verb}" for verb in area.VERBS} if "apps" in self.areas else set()
        return found | {"ask"}

    def _run(self, verb: str, request: dict[str, Any]) -> Any:
        if not self.configured:
            raise Error("not_configured", "no command is set")
        if verb not in self._verbs():
            raise Error("unsupported", f"{verb} is not offered")
        self.calls.append((verb, request))
        if verb in self.fail:
            raise Error(self.fail[verb], f"{verb} failed")
        if verb == "ask":
            return {"ok": True, "accepted": True, "conversation": "c-1"}
        answer = area.handle(verb.removeprefix("apps."), request, None)
        env = answer[0] if isinstance(answer, tuple) else answer
        if not env["ok"]:
            raise Error(env["kind"], env["error"], current_rev=env.get("current_rev"))
        return answer

    def call(
        self,
        verb: str,
        params: dict[str, Any] | None = None,
        *,
        ttl: float | None = None,
        key: str | None = None,
        write: bool = False,
        invalidate: tuple[str, ...] = (),
        timeout: float | None = None,
        dry_run: bool = False,
        if_rev: str | None = None,
        context_source: str = "",
    ) -> dict[str, Any]:
        params = params or {}
        key = key or f"{verb} {json.dumps(params, sort_keys=True, separators=(',', ':'))}"
        held = self._cache.get(key)
        if ttl and held and self.clock.now() - held[0] < ttl:
            return held[1]
        request = {"params": params, "write": write, "dry_run": dry_run, "if_rev": if_rev}
        request |= {"context_source": context_source, "timeout": timeout}
        try:
            env = self._run(verb, request)
        except Error as error:
            if ttl and held and error.kind not in _EXIT_KINDS:
                return {**held[1], "stale": {"since": iso(held[0]), "error": error.kind}}
            raise
        finally:
            if write and not dry_run:
                self.invalidate(verb.partition(".")[0])
        if ttl:
            self._cache[key] = (self.clock.now(), env)
        return env

    def fetch(
        self,
        verb: str,
        params: dict[str, Any] | None,
        *,
        out: io.IOBase,
        max_bytes: int,
        timeout: float | None = None,
        context_source: str = "",
    ) -> dict[str, Any]:
        env, data = self._run(verb, {"params": params or {}, "context_source": context_source})
        if len(data) > max_bytes:
            raise Error("upstream", "file too large")
        out.write(data)
        return {**env, "bytes": len(data)}

    def invalidate(self, area_name: str | None = None) -> None:
        for key in list(self._cache):
            if area_name is None or key.startswith(f"{area_name}."):
                del self._cache[key]

    def cached(self, prefix: str) -> list[tuple[str, dict[str, Any]]]:
        found = [(k, v) for k, v in self._cache.items() if k.startswith(prefix)]
        found.sort(key=lambda item: item[1][0], reverse=True)
        answers = []
        for key, (at, env) in found:
            expired = {"since": env.get("as_of") or "", "error": "expired"}
            old = self.clock.now() - at >= 60
            answers.append((key, {**env, "stale": expired} if old else env))
        return answers

    def available(self, area_name: str | None = None) -> bool:
        return self.configured and (area_name is None or area_name in self.areas)

    def supports(self, verb: str) -> bool:
        return self.available() and verb in self._verbs()

    def status(self) -> dict[str, Any]:
        return {"configured": self.configured, "ok": self.configured, "areas": dict(self.areas)}


class Contributor:
    id = "command-bridge"
    owner = "command-bridge"
    requires = ()
    optional = ()

    def register(self, api: Any) -> None:
        api.services.provide("command-bridge.client", StandinClient(api.clock), version="1.1")


CONTRIBUTOR = Contributor()
