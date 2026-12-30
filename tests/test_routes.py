"""The routes of the list, one application and the notes, over HTTP."""

from __future__ import annotations

import pytest

from serving import BASE, serving


@pytest.fixture
def served():
    with serving() as found:
        yield found


def _code(reply):
    return reply.status, reply.json()["code"]


def _rows(payload):
    return {r["id"]: r for r in (*payload["apps"], *payload["queue"])}


def test_list_status_and_refresh(served):
    status = served.get("status").json()
    assert status["available"] and status["source"] == {"id": "demo", "label": "Demo data"}
    assert served.demo.calls == []  # the status asks nobody
    listed = served.get("list")
    assert listed.status == 200 and len(listed.json()["apps"]) == 14
    assert served.get("status").json()["features"] == ["ask", "batches", "files", "steps"]
    assert served.post("refresh").status == 200
    assert served.demo.calls[-1] == ("list", {"queue": 20, "fresh": True})
    assert _code(served.post("refresh", {"extra": 1})) == (400, "bad_request")


def test_the_seventh_refresh_of_a_minute_is_refused(served):
    for _ in range(6):
        assert served.post("refresh").status == 200
    assert served.post("refresh").status == 429


def test_one_application_without_its_folder_path(served):
    reply = served.get("apps/ex-007")
    app = reply.json()["app"]
    assert reply.status == 200 and len(app["answers"]) == 2
    assert app["has_workdir"] is True and "workdir" not in app
    assert str(served.server.booted.paths.state_dir) not in reply.body.decode()
    assert _code(served.get("apps/nope")) == (404, "not_found")


@pytest.mark.parametrize("bad", ["a%20b", "..", "x" * 65])
def test_a_bad_id_never_reaches_the_source(served, bad):
    assert served.get(f"apps/{bad}").status in (400, 404)
    assert served.post(f"apps/{bad}/notes", {"star": 1}).status in (400, 404)
    assert served.demo.calls == []


def test_notes(served):
    first = served.post("apps/ex-007/notes", {"tags": ["remote-ok"], "star": 2, "expect_rev": 0})
    assert first.status == 200 and _rows(first.json())["ex-007"]["tags"] == ["remote-ok"]
    again = served.post("apps/ex-007/notes", {"star": 1, "expect_rev": 0})
    assert _code(again) == (409, "conflict")
    assert _code(served.post("apps/ex-007/notes", {"stars": 1})) == (400, "bad_request")
    assert _code(served.post("apps/ex-007/notes", {"tags": "x"})) == (400, "bad_request")
    assert _code(served.post("apps/nope/notes", {"star": 1})) == (404, "not_found")


def test_hide_and_restore_cancelled(served):
    assert _code(served.post("hide-cancelled", {"via": "click"})) == (400, "confirm_required")
    hidden = served.act("hide-cancelled")
    assert hidden.status == 200 and hidden.json()["changed"] == 1
    assert "ex-003" not in _rows(hidden.json())
    back = served.act("restore-hidden")
    assert back.json()["changed"] == 1 and "ex-003" in _rows(back.json())


EVERY_ROUTE = [
    ("GET", "list"),
    ("POST", "refresh"),
    ("GET", "status"),
    ("GET", "apps/ex-007"),
    ("GET", "apps/ex-007/files/resume.pdf"),
    ("GET", "apps/ex-007/files/answers.md/text"),
    ("GET", "apps/ex-007/packet"),
    ("POST", "apps/ex-007/notes"),
    ("POST", "apps/ex-007/step/preview"),
    ("POST", "apps/ex-007/step"),
    ("POST", "batch/preview"),
    ("POST", "batch"),
    ("POST", "apps/ex-007/ask"),
    ("POST", "apps/ex-007/start/preview"),
    ("POST", "apps/ex-007/start"),
    ("POST", "hide-cancelled"),
    ("POST", "restore-hidden"),
]


def test_a_viewer_gets_nothing(served):
    viewer = served.server.session(role="viewer")
    for method, path in EVERY_ROUTE:
        reply = viewer.get(BASE + path) if method == "GET" else viewer.post(BASE + path, {})
        assert reply.status == 403, path
    assert served.demo.calls == []


def test_a_post_needs_the_csrf_header_and_a_human_act_a_click(served):
    for method, path in EVERY_ROUTE:
        if method != "POST":
            continue
        headers = served.http.headers()
        del headers["x-orberad-csrf"]
        reply = served.http.raw("POST", BASE + path, b"{}", headers)
        assert reply.status == 403, path
    for path in ("apps/ex-007/step", "batch", "apps/ex-007/ask", "apps/ex-007/start"):
        assert served.post(path, {"confirm": True}).status == 403, path
    assert served.post("hide-cancelled", {"confirm": True}).status == 403
    assert served.demo.calls == []
