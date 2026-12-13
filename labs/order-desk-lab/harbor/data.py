"""Load Harbor's synthetic data."""
import json
from functools import lru_cache
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
DATA = LAB / "data"


@lru_cache(maxsize=None)
def get(name: str):
    return json.loads((DATA / name).read_text())


def orders(name: str) -> list[dict]:
    return [json.loads(l) for l in (DATA / name).open()]


def customer(customer_id: str) -> dict:
    return next(c for c in get("customers.json") if c["customer_id"] == customer_id)


def customer_names() -> list[str]:
    return [c["name"] for c in get("customers.json")]
