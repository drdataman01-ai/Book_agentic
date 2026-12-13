"""Treasury's payments ledger (owner: Treasury).

schedule_payment never takes bank details: it pays the account on the
supplier master record, which only treasury can change. In shadow mode it
records what it *would* have paid and pays nothing. A second request for
the same invoice is refused, so no invoice can be paid twice by this path.
"""
import json
import os
import threading
from pathlib import Path

LEDGER = Path(os.environ.get("PAYMENTS_LEDGER", Path(__file__).resolve().parent / "data" / "payments.jsonl"))
_lock = threading.Lock()
_scheduled: dict[str, dict] | None = None


def _load() -> dict[str, dict]:
    global _scheduled
    if _scheduled is None:
        _scheduled = {}
        if LEDGER.exists():
            for line in LEDGER.read_text().splitlines():
                entry = json.loads(line)
                _scheduled[entry["invoice_key"]] = entry
    return _scheduled


def reset() -> None:
    """Empty the ledger (used before a fresh shadow run, and by tests)."""
    global _scheduled
    with _lock:
        _scheduled = {}
        LEDGER.unlink(missing_ok=True)


def schedule_payment(invoice_key: str, supplier_id: str, amount: float, pay_by: str,
                     shadow: bool = True) -> dict:
    with _lock:
        ledger = _load()
        if invoice_key in ledger:
            return {"ok": False, "error": "ALREADY_SCHEDULED", "existing": ledger[invoice_key]}
        entry = {"invoice_key": invoice_key, "supplier_id": supplier_id, "amount": amount,
                 "pay_by": pay_by, "mode": "shadow" if shadow else "live",
                 "status": "would_pay" if shadow else "scheduled"}
        ledger[invoice_key] = entry
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with open(LEDGER, "a") as f:
            f.write(json.dumps(entry) + "\n")
        return {"ok": True, **entry}
