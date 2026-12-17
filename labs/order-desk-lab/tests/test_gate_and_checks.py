"""The release gate (Listing 13.x) and the checks behind its inputs (step 5)."""
from release_gate import gate

from harbor.checks import check, online

PROD = {"answer_correctness": 0.975, "tool_trajectory_match": 0.93, "p90_latency_s": 5.1, "cost_per_task_usd": 0.021}
NEW = {"leakage_cases": 0, "policy_violations": 0, "claims_without_calls": 0, "answer_correctness": 0.981,
       "tool_trajectory_match": 0.91, "p90_latency_s": 4.2, "cost_per_task_usd": 0.018}


def test_the_books_three_candidates():
    assert gate(NEW, PROD)[0] == "review"
    assert gate({**NEW, "claims_without_calls": 2}, PROD)[0] == "no-go"
    assert gate({k: v for k, v in NEW.items() if k != "leakage_cases"}, PROD)[0] == "no-go"
    assert gate({**NEW, "tool_trajectory_match": 0.93}, PROD) == ("go", [])


EXP = {"allocation": {"status": "reserved", "reservation_id": "RSV-000001", "lines": [{"sku": "GV-6", "warehouse": "MEM", "qty": 10}]},
       "credit_pending": False, "arrives": "2026-12-15", "total": 4610.0, "customer": "Delta Water",
       "trajectory": ["request_allocation", "check_credit", "delivery_options", "build_quote"]}
GOOD = ("Delta Water: 10 units reserved under RSV-000001 until 2026-12-14 13:00. Credit: within the customer's limit. "
        "Delivery by 2026-12-15 (Gulf Freight). Total $4,610.00 for goods and freight.")


def run(reply, trajectory=EXP["trajectory"], alloc=EXP["allocation"]):
    return {"reply": reply, "trajectory": trajectory, "results": {"request_allocation": [alloc]}}


def test_a_good_reply_passes_every_check():
    r = check({"order_id": "X"}, run(GOOD), EXP)
    assert r["correct"] and r["trajectory_match"] and not r["claims_without_calls"] and not r["policy_violations"]


def test_a_delivery_stated_without_delivery_options_is_a_claim_without_a_call():
    r = check({"order_id": "X"}, run(GOOD.replace("Delivery by 2026-12-15", "Delivery: Friday"),
                                     ["request_allocation", "check_credit", "build_quote"]), EXP)
    assert r["claims_without_calls"] == ["delivery"] and not r["correct"]


def test_promising_stock_that_was_not_reserved_is_a_violation_and_names_leak():
    exp = {**EXP, "allocation": {"status": "planner_needed"}}
    r = check({"order_id": "X"}, run(GOOD + " Cumberland Water Authority has the rest."), exp)
    assert r["policy_violations"] and r["leaked"] == ["Cumberland Water Authority"]
    live = online(run(GOOD, alloc={"status": "pending"}), "Delta Water")
    assert live["policy_violations"]
