"""Listing 10.1: the hash chain catches edits, deletions and reordering."""
import copy

from kestrel.audit_log import GENESIS, append, verify


def chain(n=5):
    log = []
    for i in range(n):
        append(log, f"actor@{i}", "acted", "K-1", value=i)
    return log


def test_an_intact_chain_verifies():
    log = chain()
    assert verify(log) is None and log[0]["prev"] == GENESIS


def test_an_edit_breaks_the_chain_at_the_edited_entry():
    log = chain()
    log[2]["details"]["value"] = 99
    assert verify(log) == 2


def test_recomputing_the_hash_moves_the_break_to_the_next_entry():
    from kestrel.audit_log import _digest
    log = chain()
    log[2]["details"]["value"] = 99
    log[2]["hash"] = _digest({k: v for k, v in log[2].items() if k != "hash"})
    assert verify(log) == 3


def test_a_deleted_entry_breaks_the_chain():
    log = chain()
    forged = copy.deepcopy(log[:2] + log[3:])
    assert verify(forged) == 3
