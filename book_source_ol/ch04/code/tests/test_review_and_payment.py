"""Steps 6 and 7: a specialist decides large refunds; order management pays."""
import cymbal.orders as orders


def test_large_refund_is_queued_with_the_agents_note(server):
    rs = server("C-1042")
    r = rs.start_return("A18850", "L1", 1, "defective", "k1",
                        review_note="Trimmer stopped working after two uses.")
    assert r["status"] == "pending_review"
    assert orders.returns_store.pending_review()[0]["review_note"].startswith("Trimmer")


def test_only_a_specialist_can_decide(server):
    r = server("C-1042").start_return("A18850", "L1", 1, "defective", "k1")
    refused = server("C-1042").decide_refund(r["return_id"], True, "looks fine")
    assert refused["error"] == "NOT_ALLOWED"
    decided = server("S-07", scopes=["returns:review"]).decide_refund(
        r["return_id"], True, "Defect confirmed from photos.")
    assert decided["status"] == "approved"


def test_refund_is_paid_only_when_approved_and_received(server):
    rs = server("C-1042")
    r = rs.start_return("A18850", "L1", 1, "defective", "k1")
    orders.receive(r["return_id"])                     # arrived, not yet approved
    assert orders.PAYMENTS == []
    orders.decide(r["return_id"], True, "ok", reviewer="S-07")
    assert orders.PAYMENTS == [{"return_id": r["return_id"],
                                "customer_id": "C-1042", "amount": 289.00}]


def test_patio_set_is_paid_when_the_warehouse_scans_it(server):
    server("C-1042")
    orders.receive("R-4987")
    assert orders.PAYMENTS[0]["amount"] == 389.00
