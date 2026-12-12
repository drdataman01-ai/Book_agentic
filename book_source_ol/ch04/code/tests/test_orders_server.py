"""Tests for the orders MCP server. No model is involved."""
import importlib


def as_customer(monkeypatch, customer_id):
    import orders_server
    importlib.reload(orders_server)

    class Token:
        subject = customer_id

    monkeypatch.setattr(orders_server, "get_access_token", lambda: Token())
    return orders_server


def test_status_shows_delivered_and_on_its_way(monkeypatch):
    srv = as_customer(monkeypatch, "C-1042")
    items = srv.get_order_status("A18850")["items"]
    assert [i["status"] for i in items] == ["delivered", "delivered", "on_its_way"]


def test_another_customers_order_is_not_found(monkeypatch):
    srv = as_customer(monkeypatch, "C-2210")
    assert srv.get_order_status("A18850")["error"] == "ORDER_NOT_FOUND"
