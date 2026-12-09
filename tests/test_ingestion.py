from datetime import date

from ask_prozorro.client import strip_personal
from ask_prozorro.feed import day_bounds, iter_day


class FakeClient:
    def __init__(self, pages):
        self.pages = iter(pages)

    def get_json(self, url):
        return {"data": next(self.pages), "next_page": {"uri": "next"}}


def test_strip_personal_is_recursive():
    source = {"a": [{"contactPoint": {"email": "x"}, "name": "n"}], "contactPoint": 1}
    assert strip_personal(source) == {"a": [{"name": "n"}]}


def test_day_bounds_follow_kyiv_dst():
    start, end = day_bounds(date(2025, 3, 30))
    assert end - start == 23 * 3600


def test_iter_day_stops_at_day_end():
    start, end = day_bounds(date(2025, 4, 15))
    pages = [
        [{"id": "a", "public_modified": start}],
        [{"id": "b", "public_modified": end - 1}, {"id": "c", "public_modified": end}],
    ]
    rows = list(iter_day(FakeClient(pages), date(2025, 4, 15)))
    assert [r["id"] for r in rows] == ["a", "b"]
