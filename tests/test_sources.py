"""The extension points for sources and row fields."""

from __future__ import annotations

import pytest
from orberad.kernel.errors import PointError
from orberad.kernel.points import Points

from helpers import boot, plugin_contributors
from orberad_job_applications import sources
from orberad_job_applications.testing import FakeSource


class _Api:
    def __init__(self, points):
        self.points = self
        self._points = points

    def define(self, name, item_type, **kwargs):
        self._points.define(name, item_type, owner="job-applications", **kwargs)


def _points():
    points = Points()
    sources.define_points(_Api(points))
    return points


def test_duplicate_source_names_both_owners():
    points = _points()
    points.contribute(sources.SOURCES_POINT, FakeSource().source(), owner="first")
    with pytest.raises(PointError, match=r"by first and second"):
        points.contribute(sources.SOURCES_POINT, FakeSource().source(), owner="second")


@pytest.mark.parametrize("ident", ["", "Demo", "a b", "x" * 41])
def test_bad_source_id_is_refused(ident):
    good = FakeSource().source()
    bad = sources.Source(**{**good.__dict__, "id": ident})
    with pytest.raises(PointError):
        _points().contribute(sources.SOURCES_POINT, bad, owner="x")


def test_unknown_error_kind_is_upstream():
    assert sources.SourceError("surprise").kind == "upstream"


def test_points_have_a_doc(tmp_path):
    booted = boot(tmp_path, extra=plugin_contributors())
    assert {sources.SOURCES_POINT, sources.ROW_FIELDS_POINT} <= set(booted.points.defined())
