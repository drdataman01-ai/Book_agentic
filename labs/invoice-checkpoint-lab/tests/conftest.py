"""Tests run from the lab folder; none needs a model, an API key or a cloud account."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
os.environ.setdefault("AUDIT_FILE", str(LAB / "logs" / "test-audit.jsonl"))
os.environ.setdefault("PAYMENTS_LEDGER", str(LAB / "logs" / "test-payments.jsonl"))
os.environ["SHADOW_MODE"] = "true"
if not (LAB / "meridian/data/erp.json").exists():
    subprocess.run([sys.executable, str(LAB / "make_data.py")], check=True)


@pytest.fixture(scope="session")
def truth():
    return {t["message_id"]: t for t in map(json.loads, (LAB / "meridian/data/truth.jsonl").open())}


@pytest.fixture(scope="session")
def month():
    return [json.loads(l) for l in (LAB / "meridian/data/month.jsonl").open()]
