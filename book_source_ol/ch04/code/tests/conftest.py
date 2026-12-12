"""Run the returns server's tools directly, as a given signed-in customer, without a model."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # ch04/code


class _Token:
    def __init__(self, subject, scopes=()):
        self.subject, self.scopes = subject, list(scopes)


@pytest.fixture
def server(monkeypatch):
    """A fresh server and store for each test, so tests do not affect one another."""
    import cymbal.orders
    importlib.reload(cymbal.orders)
    import returns_server
    importlib.reload(returns_server)

    def as_customer(customer_id, scopes=()):
        monkeypatch.setattr(returns_server, "get_access_token",
                            lambda: _Token(customer_id, scopes))
        return returns_server

    return as_customer
