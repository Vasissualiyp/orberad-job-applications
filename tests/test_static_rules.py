"""Rules of the browser code that a linter does not know."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "orberad_job_applications"
STATIC = PACKAGE / "static"
SCRIPTS = sorted(STATIC.rglob("*.js"))
CSS = (STATIC / "apps.css").read_text()


def test_no_markup_is_parsed_or_code_built():
    wrong = re.compile(
        r"\.(inner|outer)HTML\b|insertAdjacentHTML\s*\(|\beval\s*\(|\bnew Function\b"
    )
    assert [p.name for p in SCRIPTS if wrong.search(p.read_text())] == []


def test_the_page_logic_is_pure():
    used = re.compile(
        r"\b(document|window|localStorage)\s*[.\[]|\bfetch\s*\(|\bDate\.now\b|\bMath\.random\b"
    )
    assert [p.name for p in (STATIC / "logic").glob("*.js") if used.search(p.read_text())] == []


def test_every_selector_is_the_plugins_own():
    plain = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    heads = [h.strip() for h in re.findall(r"([^{}]+)\{", plain)]
    selectors = [s.strip() for h in heads if not h.startswith("@") for s in h.split(",")]
    own = re.compile(r"(body\[data-dragging='app'\] |button)?\.ja-")
    assert [s for s in selectors if not own.match(s)] == []


def test_colours_come_from_core():
    assert re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsl\(", CSS) == []


def test_files_stay_small():
    big = [
        p.name for p in (*PACKAGE.rglob("*.py"), *SCRIPTS) if len(p.read_text().splitlines()) > 600
    ]
    assert big == []
