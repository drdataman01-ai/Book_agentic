"""Read-only access to the synthetic bank data, shared by the two MCP servers and the lab scripts."""
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"


def _need(name):
    path = DATA / name
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: run `python make_transactions.py` "
                                "and `python train_model.py` first")
    return path


@lru_cache(maxsize=1)
def transactions() -> dict:
    t = np.load(_need("transactions.npz"))
    out = {k: t[k] for k in t.files}
    out["index"] = {int(x): i for i, x in enumerate(out["txn_id"])}
    return out


@lru_cache(maxsize=1)
def decisions() -> dict:
    d = np.load(_need("decisions.npz"))
    out = {k: d[k] for k in d.files}
    out["score_of"] = dict(zip(out["txn_id"].tolist(), out["score"].tolist()))
    out["row_of"] = {int(x): i for i, x in enumerate(out["explained_txn_id"])}
    return out


@lru_cache(maxsize=1)
def library() -> dict:
    lib = np.load(_need("case_library.npz"))
    return {k: lib[k] for k in lib.files}


@lru_cache(maxsize=1)
def cards() -> dict:
    c = np.load(_need("cards.npz"))
    return {k: c[k] for k in c.files}


@lru_cache(maxsize=1)
def merchants() -> dict:
    m = np.load(_need("merchants.npz"))
    return {k: m[k] for k in m.files}


@lru_cache(maxsize=1)
def model_card() -> dict:
    return json.loads(_need("model_card.json").read_text())


def start_date() -> date:
    return date.fromisoformat(_need("START_DATE").read_text().strip())


def day_to_date(day: int) -> str:
    return (start_date() + timedelta(days=int(day))).isoformat()


def attributions(txn_id: int) -> dict | None:
    """The attributions recorded at authorization, or None if none were recorded."""
    d = decisions()
    row = d["row_of"].get(int(txn_id))
    if row is None:
        return None
    return {f: float(v) for f, v in zip(model_card()["features"], d["contrib"][row])}


def card_ref(card: int) -> str:
    return f"CARD-{int(card):06d}"


def parse_card_ref(ref: str) -> int:
    return int(str(ref).removeprefix("CARD-"))
