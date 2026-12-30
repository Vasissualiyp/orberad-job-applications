"""Downloads over HTTP: headers, what may be shown in the browser, the packet and the preview."""

from __future__ import annotations

import io
import zipfile

import pytest

from orberad_job_applications import routes_files
from serving import serving


@pytest.fixture
def served():
    with serving() as found:
        yield found


def test_a_download(served):
    reply = served.get("apps/ex-007/files/resume.pdf")
    assert reply.status == 200 and reply.body.startswith(b"%PDF-")
    assert reply.headers["content-type"] == "application/octet-stream"
    assert reply.headers["content-disposition"] == (
        "attachment; filename=\"alice-resume.pdf\"; filename*=UTF-8''alice-resume.pdf"
    )
    assert reply.headers["content-length"] == str(len(reply.body))
    assert "no-store" in reply.headers["cache-control"]
    assert reply.headers["x-content-type-options"] == "nosniff"


def test_only_a_pdf_is_shown_inline(served):
    shown = served.get("apps/ex-007/files/resume.pdf?inline=1")
    assert shown.headers["content-type"] == "application/pdf"
    assert shown.headers["content-disposition"].startswith("inline; filename=")
    other = served.get("apps/ex-007/files/answers.md?inline=1")
    assert other.headers["content-type"] == "application/octet-stream"
    assert other.headers["content-disposition"].startswith("attachment; ")


@pytest.mark.parametrize("key", ["..%2Fpasswd", "%252e%252e", "a..b", "%2e"])
def test_a_bad_key_never_reaches_the_source(served, key):
    for tail in ("", "/text"):
        assert served.get(f"apps/ex-007/files/{key}{tail}").status in (400, 404)
    assert served.demo.calls == []


def test_text_preview_and_packet(served):
    text = served.get("apps/ex-007/files/answers.md/text").json()
    assert text["name"] == "application-answers.md" and "Motivation" in text["text"]
    assert served.get("apps/ex-007/files/resume.pdf/text").status == 400
    packet = served.get("apps/ex-007/packet")
    assert packet.headers["content-type"] == "application/zip"
    assert "Example-Software_data-steward_application.zip" in packet.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(packet.body)) as archive:
        assert archive.namelist() == ["alice-resume.pdf", "alice-letter.pdf", archive.namelist()[2]]
    assert served.get("apps/ex-007/files/nope").status == 404


def test_a_third_download_at_once_is_refused(served):
    taken = [routes_files._slots.acquire(blocking=False) for _ in range(routes_files.SLOTS)]
    try:
        assert all(taken)
        reply = served.get("apps/ex-007/files/resume.pdf")
        assert reply.status == 429 and reply.headers["retry-after"] == "1"
        assert reply.json()["code"] == "rate"
    finally:
        for _ in taken:
            routes_files._slots.release()


def test_every_download_gives_its_place_back(served):
    for _ in range(routes_files.SLOTS + 2):
        assert served.get("apps/ex-007/files/resume.pdf").status == 200
        assert served.get("apps/ex-007/files/nope").status == 404
        assert served.get("apps/ex-007/packet").status == 200


def test_an_unread_stream_gives_its_place_back(tmp_path):
    (tmp_path / "f").write_bytes(b"x")
    assert routes_files._slots.acquire(blocking=False)
    stream = routes_files._Stream((tmp_path / "f").open("rb"))
    del stream
    for _ in range(routes_files.SLOTS):
        assert routes_files._slots.acquire(blocking=False)
    for _ in range(routes_files.SLOTS):
        routes_files._slots.release()
