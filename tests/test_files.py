"""Downloads, text previews and the zip packet."""

from __future__ import annotations

import io
import os
import zipfile

import pytest

from orberad_job_applications import files
from orberad_job_applications.sources import Source, SourceError
from orberad_job_applications.testing import FakeSource, dataset


def _source(content: dict[str, tuple[str, bytes]], calls: list | None = None) -> Source:
    def fetch(app_id, key, out, max_bytes):
        if calls is not None:
            calls.append(key)
        name, data = content[key]
        out.write(data)
        return {"name": name, "mime": "text/plain"}

    base = FakeSource().source()
    return Source(**{**base.__dict__, "fetch": fetch})


def _fails(status, code, fn):
    with pytest.raises(files.FileError) as caught:
        fn()
    assert (caught.value.status, caught.value.code) == (status, code)


def _detail(*entries, company="Example Software", title="Data Steward"):
    listed = [{"key": k, "role": r, "packet": p, "size": 1} for k, r, p in entries]
    return {"id": "a-1", "company": company, "title": title, "files": listed}


def test_fetch_returns_an_unnamed_file_at_the_start():
    fh, size, name, mime = files.fetch_file(FakeSource().source(), "ex-007", "answers.md", 1000)
    with fh:
        assert isinstance(fh.name, int) or not os.path.exists(fh.name)
        assert fh.tell() == 0 and len(fh.read()) == size
    assert (name, mime) == ("application-answers.md", "text/markdown")


@pytest.mark.parametrize(("app_id", "key"), [("a b", "k"), ("..", "k"), ("a", "../x"), ("a", ".")])
def test_bad_ids_and_keys_never_reach_the_source(app_id, key):
    fake = FakeSource()
    _fails(400, "bad_request", lambda: files.fetch_file(fake.source(), app_id, key, 10))
    assert fake.calls == []


def test_size_cap_and_errors():
    source = FakeSource().source()
    _fails(413, "too_large", lambda: files.fetch_file(source, "ex-007", "resume.pdf", 5))
    _fails(404, "not_found", lambda: files.fetch_file(source, "ex-007", "nope", 5000))
    over = _source({"k": ("k", b"x" * 20)})
    _fails(413, "too_large", lambda: files.fetch_file(over, "a", "k", 10))
    none = Source(**{**source.__dict__, "fetch": None})
    _fails(501, "unsupported", lambda: files.fetch_file(none, "a", "k", 10))

    def down(*_):
        raise SourceError("unavailable", "gone")

    broken = Source(**{**source.__dict__, "fetch": down})
    _fails(502, "upstream", lambda: files.fetch_file(broken, "a", "k", 10))


def test_names_are_made_safe():
    source = _source({"k": ("../../.bashrc\u202e", b"x")})
    fh, _, name, _ = files.fetch_file(source, "a", "k", 10)
    fh.close()
    assert name == "bashrc"


def test_text_preview():
    data = "héllo token=Zq7Xv2Zq7Xv2Zq7Xv2".encode()
    found = files.text_preview(io.BytesIO(data), len(data), "a.MD", "application/octet-stream")
    assert found["text"].startswith("héllo ") and "Zq7Xv2" not in found["text"]
    assert not found["truncated"]
    cut = files.text_preview(io.BytesIO(b"abcdef"), 6, "x", "text/plain", limit=4)
    assert cut == {"name": "x", "text": "abcd", "truncated": True}
    _fails(400, "not_text", lambda: files.text_preview(io.BytesIO(b"%PDF"), 4, "a.pdf", "x/y"))


def test_is_pdf():
    assert files.is_pdf("a.PDF", "") and files.is_pdf("a", "application/pdf")
    assert not files.is_pdf("a.md", "text/markdown")


def _names(data: bytes) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return archive.namelist()


def test_packet_takes_marked_files_else_roles_in_order():
    content = {k: (f"{k}.txt", k.encode()) for k in ("ans", "let", "res", "post", "final")}
    detail = _detail(
        ("post", "posting", False),
        ("ans", "answers", False),
        ("let", "letter", False),
        ("res", "resume", False),
    )
    calls: list = []
    data, name = files.packet(_source(content, calls), detail, 100, 100)
    assert calls == ["res", "let", "ans"]
    assert _names(data) == ["res.txt", "let.txt", "ans.txt"]
    assert name == "Example-Software_data-steward_application.zip"
    marked = _detail(("res", "resume", False), ("final", "resume", True))
    assert _names(files.packet(_source(content), marked, 100, 100)[0]) == ["final.txt"]


def test_packet_renames_duplicates_and_cleans_its_own_name():
    content = {k: ("sheet.pdf", b"x") for k in "abc"}
    detail = _detail(*[(k, "resume", True) for k in "abc"], company="Ünï ../ Co", title="<b>")
    data, name = files.packet(_source(content), detail, 100, 100)
    assert _names(data) == ["sheet.pdf", "sheet-2.pdf", "sheet-3.pdf"]
    assert name == "Uni-Co_b_application.zip"


def test_packet_limits():
    content = {k: (k, b"x" * 30) for k in "ab"}
    detail = _detail(("a", "resume", True), ("b", "letter", True))
    calls: list = []
    # The listed sizes are already too much: nothing is fetched.
    listed = {**detail, "files": [{**f, "size": 40} for f in detail["files"]]}
    _fails(413, "too_large", lambda: files.packet(_source(content, calls), listed, 100, 50))
    assert calls == []
    # The listed sizes lie: the real total is checked too.
    _fails(413, "too_large", lambda: files.packet(_source(content), detail, 100, 50))
    _fails(404, "not_found", lambda: files.packet(_source({}), _detail(), 100, 100))


def test_packet_of_the_demo_data():
    detail = dataset.show_answer("ex-002")["app"]
    data, _ = files.packet(FakeSource().source(), detail, 10_000, 100_000)
    assert _names(data) == ["alice-resume.pdf", "alice-letter.pdf"]
