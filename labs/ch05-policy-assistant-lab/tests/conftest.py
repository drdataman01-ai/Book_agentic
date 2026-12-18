"""Tests run from the lab folder; none needs a model, an API key or a cloud account."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))


class FakeContext:
    """Stands in for ADK's ToolContext and CallbackContext: only .state is used."""
    def __init__(self, state=None):
        self.state = dict(state or {})


@pytest.fixture
def ctx():
    return FakeContext


UK4 = {"email": "uk.grade4@alderfinch.example", "country": "UK", "grade": 4, "is_manager": False}
UK8 = {"email": "uk.grade8@alderfinch.example", "country": "UK", "grade": 8, "is_manager": False}
UKM = {"email": "uk.manager@alderfinch.example", "country": "UK", "grade": 8, "is_manager": True}
