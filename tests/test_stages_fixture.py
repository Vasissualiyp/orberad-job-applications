"""The parity file of the shared constants.

`tests/fixtures/stages.json` must equal what the Python side defines; the JavaScript tests read the
same file. Run with `JOBAPPS_WRITE_FIXTURES=1` to rewrite it after a change of `stages.py`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "stages.json"

NAMES = (
    "STATUSES",
    "ORDER",
    "APPLIED",
    "MATERIAL_STAGES",
    "PROGRESS",
    "AUTO_TAGS",
    "SCOPES",
    "HIDDEN_IN_ACTIVE",
    "FUNNEL",
    "ID_RE",
    "KEY_RE",
    "TAG_RE",
    "ACTION_RE",
    "SCORE_KEY_RE",
    "MAX_TAGS",
    "MAX_ALL_TAGS",
    "NOTES_KEEP_DAYS",
    "PENDING_HOURS",
    "FILE_GROUPS",
    "FILE_ROLES",
    "WELL_KNOWN_ACTIONS",
)

# (typed, stored): "" means the tag is refused. Both sides must agree on every pair.
TAG_SAMPLES = (
    ("remote-ok", "remote-ok"),
    ("  Remote-OK  ", "remote-ok"),
    ("c++", "c++"),
    ("a_b", "a_b"),
    ("7days", "7days"),
    ("x" * 24, "x" * 24),
    ("x" * 25, ""),
    ("-lead", ""),
    ("+lead", ""),
    ("two words", ""),
    ("dot.ted", ""),
    ("émigré", ""),
    ("<b>", ""),
    ("", ""),
    ("unseen", ""),
    ("Due-7d", ""),
    ("no-letter", ""),
    ("advice", ""),
)


def _built() -> dict:
    from orberad_job_applications import stages

    data = {name: getattr(stages, name) for name in NAMES}
    data["TAG_SAMPLES"] = TAG_SAMPLES
    return json.loads(json.dumps(data))


def test_fixture_equals_stages():
    built = _built()
    if os.environ.get("JOBAPPS_WRITE_FIXTURES") == "1":
        FIXTURE.write_text(json.dumps(built, indent=2, ensure_ascii=False) + "\n", "utf-8")
    assert json.loads(FIXTURE.read_text("utf-8")) == built


def test_clean_tags_agrees_with_the_samples():
    from orberad_job_applications import notes

    for typed, stored in TAG_SAMPLES:
        try:
            cleaned = notes.clean_tags([typed])
        except notes.NotesError as error:
            assert not stored and error.status == 400, typed
            continue
        # an empty tag may be dropped instead of refused
        assert cleaned == ([stored] if stored else []), typed
        assert stored or not typed, typed
