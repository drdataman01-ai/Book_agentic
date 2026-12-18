"""The checks that run before anything the agent proposed is written (step 2).

Code, not the agent, decides whether a proposed line may go to a coder as
"passed" or must be flagged as "blocked". Every line is written either way:
what the agent proposed is part of the record, and so is what the checks
found. A blocked line reaches the coder with its failures listed.

check_line looks at one proposed code:
  UNKNOWN_CODE         the code is not in the code set in force
  NOT_BILLABLE         the code is a category header (billable is false)
  NO_EVIDENCE          the line cites no passage
  OTHER_ENCOUNTER      a cited passage belongs to another stay
  UNGROUNDED           a cited passage does not exist in this stay's snapshot
  NON_PROVIDER_SOURCE  no cited passage was written by a provider; a diagnosis
                       must be documented by the treating provider, so a
                       dietitian's, nurse's or laboratory's note is not enough

check_proposal looks at the proposal as a whole:
  NO_PRINCIPAL, MULTIPLE_PRINCIPALS, DUPLICATE_CODE
"""
CHECKS_VERSION = "checks@1.0"
PROVIDER_ROLES = {"physician", "nurse_practitioner", "physician_assistant"}


def check_line(line: dict, encounter_id: str, passages: dict[str, dict], code_set: dict[str, dict]) -> list[str]:
    """Failures for one line. `passages` maps passage_id -> passage for THIS stay's snapshot only.

    line is a dict with code, role, evidence (a list of passage IDs), rationale and confidence.
    code_set maps code -> {"billable": bool, ...}. Return the failure names above, in that order.
    """
    raise NotImplementedError("Lab step 2: write check_line")


def check_proposal(lines: list[dict]) -> list[str]:
    """Failures for the proposal as a whole: NO_PRINCIPAL, MULTIPLE_PRINCIPALS, DUPLICATE_CODE."""
    raise NotImplementedError("Lab step 2: write check_proposal")
