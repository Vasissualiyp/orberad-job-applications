"""The one place that puts a source, the person's notes and the settings together: the list every
surface shows, one application with its detail and its files. Steps are in steps.py."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, BinaryIO

from orberad.kernel.clock import Clock

from orberad_job_applications import derive, files, rows
from orberad_job_applications.errors import (
    TEXT,
    TrackerError,
    bad,
    check_id,
    from_source,
    not_found,
    unsupported,
)
from orberad_job_applications.listing import ListReader, stale_of
from orberad_job_applications.notes import Notes, NotesError
from orberad_job_applications.settings import Settings
from orberad_job_applications.sources import HTTP_BY_KIND, RowField, Source, SourceError
from orberad_job_applications.steps import Steps

_FIELD_BYTES = 2048


class Tracker(Steps):
    def __init__(
        self,
        *,
        sources: Callable[[], tuple[Source, ...]],
        row_fields: Callable[[], tuple[RowField, ...]],
        notes: Notes,
        settings: Callable[[], Settings],
        clock: Clock,
        log: logging.Logger,
    ) -> None:
        self._sources, self._row_fields = sources, row_fields
        self._notes, self._settings = notes, settings
        self._clock, self._log = clock, log
        self._reader = ListReader(settings, clock, log)
        self._reported: set[str] = set()  # row fields already logged

    # -- sources ---------------------------------------------------------------------------

    def sources(self) -> tuple[Source, ...]:
        return self._sources()

    def _ordered(self) -> list[Source]:
        chosen = self._settings().source
        found = self._sources()
        if chosen != "auto":
            return [s for s in found if s.id == chosen][:1]
        return sorted(found, key=lambda s: s.id != "assistant")

    def _available(self, source: Source) -> bool:
        try:
            return bool(source.available())
        except Exception:
            self._log.warning("source %s: available() failed", source.id, exc_info=True)
            return False

    def source(self) -> Source | None:
        """The chosen source; with "auto" the first available one, the assistant first."""
        ordered = self._ordered()
        if self._settings().source != "auto":
            return ordered[0] if ordered else None
        return next((s for s in ordered if self._available(s)), None)

    def _asked(self) -> Source | None:
        """The source to call. When none says it is available, the first one is still called:
        its error says why, and its cache may still answer."""
        return self.source() or next(iter(self._ordered()), None)

    def _features(self, source: Source) -> frozenset[str]:
        try:
            return frozenset(source.features())
        except Exception:
            self._log.warning("source %s: features() failed", source.id, exc_info=True)
            return frozenset()

    def _method(self, name: str, feature: str, what: str) -> tuple[Source, Callable[..., Any]]:
        """The source and its callable for an optional ability."""
        source = self._asked()
        if source is None:
            raise TrackerError(503, "not_configured", TEXT["not_configured"])
        method = getattr(source, name)
        # A source that is down cannot say what it offers: the call then tells what is wrong.
        offered = not self._available(source) or feature in self._features(source)
        if method is None or not offered:
            raise unsupported(what)
        return source, method

    # -- the list --------------------------------------------------------------------------

    def _read_notes(self) -> dict[str, Any]:
        try:
            return self._notes.read()
        except Exception:
            self._log.warning("could not read the notes", exc_info=True)
            return {"rev": 0, "apps": {}}

    def _collect(self, fresh: bool, cached_only: bool) -> tuple[dict[str, Any], set[str]]:
        """(the list payload, every id the source lists, hidden ones included)."""
        source = self._asked()
        if source is None:
            env, stale, error = None, None, "not_configured"
        else:
            env, stale, error = self._reader.ask(source, fresh, cached_only)
        env = env or {}
        meta = rows.normalize_envelope_meta(env)
        today = meta["today"] or datetime.fromtimestamp(self._clock.now(), UTC).date().isoformat()
        apps, queue, dropped = rows.collect(env, meta, today, self._settings().queue)
        notes = self._read_notes()
        now = self._clock.now()
        for row in (*apps, *queue):
            row["auto"] = derive.auto_tags(row)
            row["progress"] = derive.progress(row)
            derive.apply_notes(row, notes["apps"].get(row["id"]), now)
        known = {row["id"] for row in (*apps, *queue)}
        hidden = sum(1 for row in apps if row["hidden"])
        apps = [row for row in apps if not row["hidden"]]
        queue = [row for row in queue if not row["hidden"]]
        derive.rank([*apps, *queue])
        self._add_fields([*apps, *queue])
        shown = source if source is not None and error != "not_configured" else None
        offered = self._features(shown) if shown and error is None else frozenset()
        canonical = json.dumps([apps, queue, notes["rev"]], sort_keys=True, default=str)
        payload = {
            "as_of": meta["as_of"],
            "today": today,
            "generated": now,
            "rev": hashlib.sha1(canonical.encode(), usedforsecurity=False).hexdigest()[:12],
            "source": {"id": shown.id, "label": shown.label} if shown else None,
            "features": sorted(offered),
            "stale": stale,
            "error": {"code": error, "text": self._text(source, error)} if error else None,
            **derive.summary(apps),
            "scores": meta["scores"],
            "actions": meta["actions"],
            "batches": meta["batches"],
            "apps": apps,
            "queue": queue,
            "tags": sorted({t for e in notes["apps"].values() for t in e.get("tags", ())}),
            "dropped": dropped,
            "hidden": hidden,
            "notes_rev": notes["rev"],
        }
        return payload, known

    @staticmethod
    def _text(source: Source | None, error: str) -> str:
        own = source.why if source is not None and error == "not_configured" else ""
        return own or TEXT[error]

    def view(self, *, fresh: bool = False, cached_only: bool = False) -> dict[str, Any]:
        """The list payload. A failing source is a field of it, never an exception."""
        return self._collect(fresh, cached_only)[0]

    def _add_fields(self, found: list[dict[str, Any]]) -> None:
        try:
            fields = self._row_fields()
        except Exception:
            self._log.warning("could not list the row fields", exc_info=True)
            return
        for field in fields:
            start = self._clock.monotonic()
            try:
                values = field.fn(copy.deepcopy(found))
                if (self._clock.monotonic() - start) * 1000 > field.budget_ms:
                    raise TimeoutError(f"over its budget of {field.budget_ms} ms")
                for row in found:
                    self._set_field(row, field.id, values.get(row["id"]))
            except Exception as error:
                if field.id not in self._reported:
                    self._reported.add(field.id)
                    self._log.warning("row field %s skipped: %s", field.id, error)

    @staticmethod
    def _set_field(row: dict[str, Any], ident: str, value: Any) -> None:
        if not isinstance(value, dict):
            return
        try:
            size = len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode())
        except (TypeError, ValueError):
            return
        if size <= _FIELD_BYTES:
            row["x"][ident] = value

    def rows(self, *, cached_only: bool = False) -> list[dict[str, Any]]:
        payload = self.view(cached_only=cached_only)
        return [*payload["apps"], *payload["queue"]]

    def find(self, text: str) -> tuple[str, Any]:
        return derive.find(self.rows(), text)

    def _listed(self) -> tuple[dict[str, Any], set[str]]:
        """A list the person can act on: TrackerError when there is none."""
        payload, known = self._collect(False, False)
        if payload["error"]:
            code = payload["error"]["code"]
            status = HTTP_BY_KIND[code][0]
            raise TrackerError(status, code, payload["error"]["text"])
        return payload, known

    def _row(self, payload: dict[str, Any], app_id: str) -> dict[str, Any]:
        for row in (*payload["apps"], *payload["queue"]):
            if row["id"] == app_id:
                return row
        raise not_found()

    # -- one application -------------------------------------------------------------------

    def show(self, app_id: str) -> dict[str, Any]:
        """{"app": row + detail, "as_of", "stale"}."""
        check_id(app_id)
        source = self._asked()
        if source is None:
            raise TrackerError(503, "not_configured", TEXT["not_configured"])
        listed = self.view()
        if listed["error"] and listed["error"]["code"] != "upstream":
            code = listed["error"]["code"]
            raise TrackerError(HTTP_BY_KIND[code][0], code, listed["error"]["text"])
        try:
            env = source.show(app_id)
        except SourceError as error:
            if error.kind == "not_found":
                raise not_found() from None
            raise from_source(error) from None
        raw = env.get("app") if isinstance(env, dict) else None
        meta = {key: listed[key] for key in ("today", "scores", "actions")}
        try:
            app = rows.normalize_row(
                raw,
                today=meta["today"],
                score_keys=tuple(s["key"] for s in meta["scores"]),
                action_ids=tuple(a["id"] for a in meta["actions"]),
            )
        except rows.BadRow:
            app = None
        if app is None or app["id"] != app_id:
            raise TrackerError(502, "upstream", "The source sent an unreadable application.")
        app["auto"] = derive.auto_tags(app)
        app["progress"] = derive.progress(app)
        derive.apply_notes(app, self._read_notes()["apps"].get(app_id), self._clock.now())
        for row in (*listed["apps"], *listed["queue"]):
            if row["id"] == app_id:
                app.update({key: row[key] for key in ("rank", "queue", "x")})
        app.update(rows.normalize_detail(raw))
        return {
            "app": app,
            "as_of": str(env.get("as_of") or listed["as_of"]),
            "stale": stale_of(env.get("stale")),
        }

    def workdir(self, app_id: str) -> str | None:
        return self.show(app_id)["app"]["workdir"]

    # -- files -----------------------------------------------------------------------------

    def open_file(self, app_id: str, key: str) -> tuple[BinaryIO, int, str, str]:
        check_id(app_id)
        if not rows.valid_key(key):
            raise bad("Bad file key")
        source, _ = self._method("fetch", "files", "files")
        limit = self._settings().file_max_mb * 1024 * 1024
        try:
            return files.fetch_file(source, app_id, key, limit)
        except files.FileError as error:
            raise TrackerError(error.status, error.code, error.message) from None

    def preview_text(self, app_id: str, key: str) -> dict[str, Any]:
        fh, size, name, mime = self.open_file(app_id, key)
        with fh:
            try:
                return files.text_preview(fh, size, name, mime)
            except files.FileError as error:
                raise TrackerError(error.status, error.code, error.message) from None

    def packet(self, app_id: str) -> tuple[bytes, str]:
        detail = self.show(app_id)["app"]
        source, _ = self._method("fetch", "files", "files")
        settings = self._settings()
        try:
            return files.packet(
                source,
                detail,
                settings.file_max_mb * 1024 * 1024,
                settings.packet_max_mb * 1024 * 1024,
            )
        except files.FileError as error:
            raise TrackerError(error.status, error.code, error.message) from None

    # -- the person's notes ----------------------------------------------------------------

    def annotate(
        self, app_id: str, *, tags: Any = None, star: Any = None, expect_rev: Any = None
    ) -> dict[str, Any]:
        check_id(app_id)
        _, known = self._listed()
        try:
            self._notes.annotate(app_id, known=known, tags=tags, star=star, expect_rev=expect_rev)
        except NotesError as error:
            raise TrackerError(error.status, error.code, error.message) from None
        return self.view()

    def hide_cancelled(self, ids: list[str] | None) -> dict[str, Any]:
        """Hide cancelled applications (those in `ids`, else all); the source is not told."""
        listed = isinstance(ids, list) and len(ids) <= 500 and all(map(rows.valid_id, ids))
        if ids is not None and not listed:
            raise bad("ids must be a list of application ids")
        payload, _ = self._listed()
        todo = [
            row["id"]
            for row in payload["apps"]
            if row["status"] == "cancelled" and (ids is None or row["id"] in ids)
        ]
        changed = self._notes.set_hidden(todo, True)
        return {**self.view(), "changed": changed}

    def restore_hidden(self) -> dict[str, Any]:
        hidden = [i for i, entry in self._read_notes()["apps"].items() if entry.get("hidden")]
        changed = self._notes.set_hidden(hidden, False)
        return {**self.view(), "changed": changed}
