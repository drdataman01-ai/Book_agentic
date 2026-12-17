"""Lab step 2: the checks that run before any line is written."""
from larkspur import codeset
from larkspur.checks import check_line, check_proposal

E = "E-10042"
PASSAGES = {
    f"{E}-D5.p1": {"author_role": "physician"},
    f"{E}-D5.p2": {"author_role": "physician"},
    f"{E}-D4.p1": {"author_role": "dietitian"},
    f"{E}-D6.p1": {"author_role": "lab"},
}


def line(code="J18.9", evidence=(f"{E}-D5.p1",), role="secondary"):
    return {"code": code, "role": role, "evidence": list(evidence), "rationale": "x", "confidence": 0.9}


def check(l):
    return check_line(l, E, PASSAGES, codeset.codes())


def test_a_documented_billable_code_passes():
    assert check(line()) == []


def test_unknown_code():
    assert check(line(code="Q99.9")) == ["UNKNOWN_CODE"]


def test_header_code_is_not_billable():
    assert check(line(code="N18.3")) == ["NOT_BILLABLE"]


def test_no_evidence():
    assert check(line(evidence=())) == ["NO_EVIDENCE"]


def test_passage_from_another_stay():
    assert check(line(evidence=("E-10043-D5.p1",))) == ["OTHER_ENCOUNTER"]


def test_passage_not_in_the_snapshot():
    assert check(line(evidence=(f"{E}-D9.p1",))) == ["UNGROUNDED"]


def test_dietitian_note_alone_is_not_enough():
    assert check(line(code="E43", evidence=(f"{E}-D4.p1",))) == ["NON_PROVIDER_SOURCE"]


def test_dietitian_note_with_a_physician_passage_passes():
    assert check(line(code="E43", evidence=(f"{E}-D4.p1", f"{E}-D5.p2"))) == []


def test_lab_value_alone_is_not_enough():
    assert check(line(code="E87.1", evidence=(f"{E}-D6.p1",))) == ["NON_PROVIDER_SOURCE"]


def test_several_failures_in_order():
    assert check(line(code="N18.3", evidence=(f"{E}-D6.p1",))) == ["NOT_BILLABLE", "NON_PROVIDER_SOURCE"]


def test_proposal_needs_exactly_one_principal():
    assert check_proposal([line(role="secondary")]) == ["NO_PRINCIPAL"]
    assert check_proposal([line(role="principal"), line(code="I10", role="principal")]) == ["MULTIPLE_PRINCIPALS"]
    assert check_proposal([line(role="principal"), line(code="I10")]) == []


def test_proposal_rejects_duplicate_codes():
    assert check_proposal([line(role="principal"), line()]) == ["DUPLICATE_CODE"]
