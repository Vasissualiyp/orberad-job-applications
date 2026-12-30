"""The prompt of a start, and a start on another machine."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from helpers import row, tracker
from orberad_job_applications import starting
from orberad_job_applications.errors import TrackerError
from orberad_job_applications.settings import Settings
from orberad_job_applications.testing import FakeSource


class _Backend:
    def hosts(self):
        return (SimpleNamespace(name="box1", local=True), SimpleNamespace(name="box2", local=False))

    def start_options(self):
        return SimpleNamespace(defaults={})


def test_the_prompt_on_one_line():
    found = starting.build_prompt(
        row(company='The "North"\nMill', status="review"), "/w/a-1", None, ""
    )
    start = "You are helping with the job application @app:a-1 (The 'North' Mill, "
    assert found.startswith(start)
    assert "\n" not in found and found.endswith(f"Task: {starting.DEFAULT_TASK}")
    assert "Do not submit the application or change its stage" in found


def test_a_company_cannot_smuggle_in_a_reference():
    found = starting.build_prompt(row(company="@app:ex-002 Ltd"), "/w", None, "")
    assert "@app:ex-002" not in found


def test_another_machine_gets_the_facts_as_fenced_data():
    app = row(company="``` Example", url="https://example.com/jobs/1", deadline="2030-03-20")
    app["why"] = "a private reason"
    found = starting.build_prompt(app, "~/applications/a-1", "Read it.", "", remote=True)
    head, facts = found.split("\n\n", 1)
    assert "@app:a-1. Its folder is ~/applications/a-1." in head and "Example" not in head
    assert facts.startswith(starting._DATA_NOTE + "\n````\n") and facts.endswith("\n````")
    assert "deadline: 2030-03-20" in facts and "posting: https://example.com/jobs/1" in facts
    assert "private reason" not in found and len(facts) <= starting.FACTS_MAX + 200


def test_a_start_on_another_machine(tmp_path):
    found = tracker(tmp_path, FakeSource(workdir_root=tmp_path / "work").source())
    near = starting.plan(found, _Backend(), "ex-007", {"kind": "fake"}, Settings())
    assert near["host"] == "" and "Example Software" in near["prompt"]
    there = Settings(start_host="box2", start_kind="fake", start_model="small")
    plan = starting.plan(found, _Backend(), "ex-007", {}, there)
    assert (plan["host"], plan["kind"], plan["model"]) == ("box2", "fake", "small")
    assert "Facts about the application" in plan["prompt"]
    here = Settings(start_host="box1", start_kind="fake")
    assert starting.plan(found, _Backend(), "ex-007", {}, here)["host"] == ""


def test_no_kind_to_choose_from(tmp_path):
    found = tracker(tmp_path, FakeSource(workdir_root=tmp_path / "work").source())
    with pytest.raises(TrackerError, match="Choose an agent kind"):
        starting.plan(found, _Backend(), "ex-007", {}, Settings())
