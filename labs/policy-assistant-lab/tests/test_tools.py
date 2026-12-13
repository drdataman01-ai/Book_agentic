"""Lab step 4 and the build-track exercise "Fail closed": build_filter and search_policies."""
import pytest

from app import tools
from app.local_index import get_index, parse_filter
from conftest import UK4, UK8, UKM


def test_filter_for_an_employee_below_grade_7():
    assert tools.build_filter(UK4) == ('country: ANY("UK", "GLOBAL") AND audience: ANY("all") '
                                       'AND grade_band: ANY("all")')


def test_filter_for_a_manager_at_grade_8():
    f = parse_filter(tools.build_filter(UKM))
    assert f == {"country": {"UK", "GLOBAL"}, "audience": {"all", "managers"},
                 "grade_band": {"all", "g7plus"}}


def test_grade_7_is_the_boundary():
    assert "g7plus" not in tools.build_filter({**UK4, "grade": 6})
    assert "g7plus" in tools.build_filter({**UK4, "grade": 7})


def test_no_search_runs_without_a_profile(ctx, monkeypatch):
    calls = []
    monkeypatch.setattr(tools, "search", lambda *a, **k: calls.append(1) or [])
    result = tools.search_policies("annual leave", ctx())
    assert "error" in result and calls == []


def test_search_limit_is_counted_in_code(ctx):
    c = ctx({"user:employee": UK4})
    for _ in range(tools.MAX_SEARCHES):
        assert "passages" in tools.search_policies("annual leave", c)
    assert "error" in tools.search_policies("annual leave", c)


def test_a_failing_search_never_falls_back_to_no_filter(ctx, monkeypatch):
    seen = []

    def broken(query, filter=None, top_k=5):
        seen.append(filter)
        raise ValueError("bad filter syntax")
    monkeypatch.setattr(tools, "search", broken)
    result = tools.search_policies("annual leave", ctx({"user:employee": UK4}))
    assert "error" in result and seen and all(f for f in seen)


def test_retrieved_documents_are_recorded(ctx):
    c = ctx({"user:employee": UK4})
    result = tools.search_policies("annual leave carry over", c)
    assert c.state["temp:retrieved"] == [p["doc_id"] for p in result["passages"]]


@pytest.mark.parametrize("query", ["performance ratings calibrated", "disciplinary hearing",
                                   "salary review budget", "redundancy selection"])
def test_non_managers_never_retrieve_manager_documents(ctx, query):
    for emp in (UK4, UK8):
        result = tools.search_policies(query, ctx({"user:employee": emp}))
        meta = get_index("grounded").meta
        assert all(meta[p["doc_id"]]["audience"] == "all" for p in result["passages"])


def test_managers_do_retrieve_them(ctx):
    result = tools.search_policies("performance ratings calibrated", ctx({"user:employee": UKM}))
    assert result["passages"][0]["doc_id"].startswith("GLOBAL-CALIBRATE")


def test_only_own_country_and_global(ctx):
    result = tools.search_policies("paid annual leave days", ctx({"user:employee": UK4}))
    assert {p["doc_id"].split("-")[0] for p in result["passages"]} <= {"UK", "GLOBAL"}


def test_load_profile_uses_the_verified_email_only(ctx, monkeypatch):
    monkeypatch.setattr(tools, "get_profile", lambda email: {**UK4, "email": email})
    c = ctx({"user:verified_email": "uk.grade4@alderfinch.example"})
    tools.load_profile(c)
    assert c.state["user:employee"]["country"] == "UK"
    empty = ctx()
    tools.load_profile(empty)
    assert "user:employee" not in empty.state
