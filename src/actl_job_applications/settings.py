"""The plugin's settings: their schema for the Settings page and a reader that falls back to the
default for every value that is not valid.

Two classes. What names a source or a machine, or says how agents are started, is read from the
config file only (`x-file-only`: shown on the page, refused from the web). The rest are limits of
the list and of downloads, which the page may change; they count from the next start."""

from __future__ import annotations

import re
from dataclasses import dataclass, fields
from typing import Any

from agentctl_core.kernel import log

_reported: set[str] = set()


def _number(title: str, description: str, default: int, low: int, high: int) -> dict[str, Any]:
    return {
        "type": "integer",
        "title": title,
        "description": description,
        "default": default,
        "minimum": low,
        "maximum": high,
        "x-restart": True,
    }


def _text(title: str, description: str, pattern: str, most: int, default: str = "") -> dict:
    return {
        "type": "string",
        "title": title,
        "description": description,
        "default": default,
        "pattern": pattern,
        "maxLength": most,
        "x-file-only": True,
    }


SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "source": _text(
            "Source",
            "Where applications come from; auto takes the first one available.",
            "^[a-z][a-z0-9-]{0,39}$",
            40,
            "auto",
        ),
        "queue": _number("Queue length", "How many suggestions to ask for.", 20, 0, 50),
        "refresh_s": _number("Refresh every (s)", "How long a list stays fresh.", 60, 10, 3600),
        "file_max_mb": _number("Largest file (MB)", "Largest file to download.", 25, 1, 200),
        "packet_max_mb": _number("Largest packet (MB)", "Largest zip of materials.", 40, 1, 500),
        "start_host": _text(
            "Start on machine", "Where agents start; empty is this machine.", "^[^\\s]*$", 64
        ),
        "start_kind": _text(
            "Agent kind", "Empty takes the default kind.", "^([a-z][a-z0-9_]{0,15})?$", 16
        ),
        "start_model": _text(
            "Agent model", "Empty takes the default model.", "^([^-\\s][^\\s]*)?$", 80
        ),
        "prompt_preamble": _text(
            "Prompt preamble", "Added to every start prompt.", "^[\\s\\S]*$", 1000
        ),
    },
}


@dataclass(frozen=True)
class Settings:
    source: str = "auto"
    queue: int = 20
    refresh_s: int = 60
    file_max_mb: int = 25
    packet_max_mb: int = 40
    start_host: str = ""
    start_kind: str = ""
    start_model: str = ""
    prompt_preamble: str = ""
    agent_tools: bool = False  # lets agents read every application; never in SCHEMA


def _valid(value: Any, schema: dict[str, Any]) -> bool:
    if schema["type"] == "integer":
        return type(value) is int and schema["minimum"] <= value <= schema["maximum"]
    return (
        isinstance(value, str)
        and len(value) <= schema["maxLength"]
        and re.fullmatch(schema["pattern"].strip("^$"), value) is not None
    )


def file_only(name: str) -> bool:
    return SCHEMA["properties"][name].get("x-file-only") is True


def read(view: Any, file: Any = None) -> Settings:
    """Settings from `view` (`api.settings`) and `file`, this plugin's section of the config file;
    an invalid value is replaced by its default.

    A file-only value is taken from `file` alone, so that nothing written through the web
    settings can change it. The same holds for `agent_tools`."""
    values, bad = {}, []
    for field in fields(Settings):
        if field.name == "agent_tools":
            values[field.name] = file is not None and file.get(field.name) is True
            continue
        where = file if file_only(field.name) else view
        value = None if where is None else where.get(field.name)
        if value is None:
            continue
        if _valid(value, SCHEMA["properties"][field.name]):
            values[field.name] = value
        else:
            bad.append(field.name)
    names = ", ".join(bad)
    if names and names not in _reported:
        _reported.add(names)
        log.get("job-applications").warning("invalid settings, using the default: %s", names)
    return Settings(**values)
