"""The CRM server's two tools, called as a given signed-in customer."""
import importlib

from conftest import _Token


def crm(monkeypatch, customer):
    import cymbal.cases
    importlib.reload(cymbal.cases)
    import crm_server
    importlib.reload(crm_server)
    monkeypatch.setattr(crm_server, "get_access_token", lambda: _Token(customer))
    return crm_server


def test_open_cases_are_only_the_customers_own(monkeypatch):
    assert crm(monkeypatch, "C-1042").get_open_cases()["open_cases"] == []
    assert crm(monkeypatch, "C-2210").get_open_cases()["open_cases"][0]["order_number"] == "A21003"


def test_a_case_for_a_person_stays_open(monkeypatch):
    server = crm(monkeypatch, "C-1042")
    server.record_case("A20417", "to_person", "Complaint about delivery.", "Thanks...")
    assert server.get_open_cases()["open_cases"][0]["outcome"] == "to_person"
