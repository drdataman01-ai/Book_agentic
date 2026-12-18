import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))


@pytest.fixture
def wh():
    from larkspur import codeset
    from larkspur.warehouse import LocalWarehouse
    w = LocalWarehouse(":memory:")
    w.create_tables()
    w.load("ref_code_set", codeset.rows())
    return w
