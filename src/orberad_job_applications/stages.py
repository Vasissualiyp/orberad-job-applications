"""The shared vocabulary of the plugin: application statuses, material stages, progress steps, tag
and id grammars and caps. One table for each, mirrored by the browser code, so a word means the
same thing everywhere."""

from __future__ import annotations

from typing import Any

# (status, label, glyph, tone)   tone in {"neutral", "active", "good", "bad"}
STATUSES = (
    ("new", "not started", "○", "neutral"),
    ("prep", "in progress", "◐", "active"),
    ("review", "awaiting your review", "◉", "active"),
    ("ready", "ready to send", "✓", "active"),
    ("applied", "applied", "➤", "good"),
    ("interview", "interviewing", "☎", "good"),
    ("offer", "offer", "★", "good"),
    ("rejected", "rejected", "✗", "bad"),
    ("withdrawn", "withdrawn", "–", "neutral"),
    ("cancelled", "cancelled: closed before you applied", "⊘", "neutral"),
)
ORDER = {status: index for index, (status, *_) in enumerate(STATUSES)}
APPLIED = ORDER["applied"]
MATERIAL_STAGES = (
    ("not_written", "not written", "□", "neutral"),
    ("written", "written", "✎", "active"),
    ("improved", "improved", "✦", "active"),
    ("verified", "verified by you", "✔", "good"),
)
PROGRESS = (
    ("obtained", "posting obtained", 0),
    ("verified", "posting read", 25),
    ("drafted", "materials drafted", 50),
    ("improved", "materials improved", 75),
    ("applied", "application sent", 100),
)
AUTO_TAGS = ("due-7d", "overdue", "flags", "later", "no-letter", "unseen", "check", "advice")
SCOPES = ("active", "review", "submitted", "queue", "closed", "all")
HIDDEN_IN_ACTIVE = ("applied", "interview", "offer")
FUNNEL = (
    ("Tracked", 0),
    ("Started", 1),
    ("Drafted", 2),
    ("Ready", 3),
    ("Applied", 4),
    ("Interview", 5),
    ("Offer", 6),
)
# Use these with fullmatch: `$` alone would let a trailing newline through.
ID_RE = r"^[A-Za-z0-9_.-]{1,64}$"  # and never "." or ".."
KEY_RE = r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$"  # and no ".." inside
TAG_RE = r"^[a-z0-9][a-z0-9+_-]{0,23}$"
ACTION_RE = r"^[a-z][a-z0-9_-]{0,23}$"
SCORE_KEY_RE = r"^[a-z][a-z0-9_]{0,15}$"
MAX_TAGS, MAX_ALL_TAGS, NOTES_KEEP_DAYS, PENDING_HOURS = 8, 100, 180, 6
FILE_GROUPS = ("materials", "final", "posting", "notes", "other")
FILE_ROLES = ("resume", "letter", "answers", "posting", "notes", "other")
# Meanings the plugin knows; every other action is opaque.
WELL_KNOWN_ACTIONS = ("submitted", "withdraw", "status")


def order(status: str) -> int:
    """The position of a status; ValueError for an unknown one."""
    try:
        return ORDER[status]
    except (KeyError, TypeError):
        raise ValueError(f"unknown status: {status!r}") from None


def label(status: str) -> str:
    return STATUSES[order(status)][1]


def effective_status(status: str, closed: dict[str, Any] | None) -> str:
    """ "cancelled" when the posting closed before the person applied, else the status."""
    return "cancelled" if closed and order(status) < APPLIED else status
