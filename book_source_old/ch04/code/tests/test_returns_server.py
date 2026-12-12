"""Tests for the returns MCP server (Chapter 5). No model is involved."""
import pytest


def test_options_show_the_open_return_and_hide_its_line(server):
    rs = server("C-1042")
    result = rs.get_return_options("A20417")
    assert result["ok"]
    assert [l["line_id"] for l in result["returnable_lines"]] == ["L2"]
    assert result["open_returns"][0]["status"] == "in_transit"
    assert result["open_returns"][0]["refund"] == 389.00


def test_item_already_being_returned_is_refused(server):
    """The Chapter 1 mistake: refunding a patio set whose return is already in transit."""
    rs = server("C-1042")
    result = rs.start_return("A20417", "L1", 1, "not_needed", "key-patio-1")
    assert result == {**result, "ok": False, "error": "ALREADY_RETURNING"}


def test_small_refund_is_approved_automatically(server):
    rs = server("C-1042")
    result = rs.start_return("A20417", "L2", 1, "not_needed", "key-rose-1")
    assert result["ok"] and result["status"] == "approved" and result["refund"] == 24.00


def test_retry_with_same_key_returns_the_same_return(server):
    rs = server("C-1042")
    first = rs.start_return("A20417", "L2", 1, "not_needed", "key-rose-2")
    again = rs.start_return("A20417", "L2", 1, "not_needed", "key-rose-2")
    assert again["return_id"] == first["return_id"]
    assert len(rs.returns_store.open_returns("A20417", "L2")) == 1


def test_new_key_cannot_return_more_than_was_bought(server):
    rs = server("C-1042")
    rs.start_return("A20417", "L2", 2, "not_needed", "key-rose-3")
    result = rs.start_return("A20417", "L2", 1, "not_needed", "key-rose-4")
    assert result["error"] == "ALREADY_RETURNING"


def test_refund_above_limit_waits_for_a_person(server):
    rs = server("C-1042")
    result = rs.start_return("A18850", "L1", 1, "defective", "key-trimmer-1")
    assert result["refund"] == 289.00 and result["status"] == "pending_review"


def test_item_delivered_120_days_ago_is_outside_the_window(server):
    rs = server("C-1042")
    result = rs.start_return("A18850", "L2", 1, "not_needed", "key-hose-1")
    assert result["error"] == "OUTSIDE_WINDOW"


def test_item_not_yet_delivered_cannot_be_returned(server):
    rs = server("C-1042")
    result = rs.start_return("A18850", "L3", 1, "not_needed", "key-bed-1")
    assert result["error"] == "OUTSIDE_WINDOW"


def test_other_customer_cannot_see_the_order(server):
    rs = server("C-2210")
    assert rs.get_return_options("A20417")["error"] == "ORDER_NOT_FOUND"
    assert rs.start_return("A20417", "L2", 1, "not_needed", "key-x")["error"] == "ORDER_NOT_FOUND"


@pytest.mark.parametrize("quantity", [0, 3, -1])
def test_bad_quantity_is_refused(server, quantity):
    rs = server("C-1042")
    assert rs.start_return("A20417", "L2", quantity, "not_needed", f"key-q{quantity}")["error"] == "BAD_QUANTITY"


def test_no_signed_in_customer_is_an_error(server, monkeypatch):
    rs = server("C-1042")
    monkeypatch.setattr(rs, "get_access_token", lambda: None)
    with pytest.raises(PermissionError):
        rs.get_return_options("A20417")
