"""Lab step 10: change one output row, as someone covering a mistake would, and catch it.

    python tamper_test.py

Works on a copy of out_suggestions, so the real table is never touched:
  1. copy the production run's lines into out_suggestions_tamper_copy and
     verify the copy: every row hash and the output hash match the manifest
  2. UPDATE one secondary line to a major-severity code that pays more
  3. verify again: the changed row is found by its own hash
  4. recompute that row's hash as a careful forger would, and verify again:
     the manifest's output hash still catches it
  5. in BigQuery only, show the row as it was before the edit, with time
     travel (FOR SYSTEM_TIME AS OF), which BigQuery keeps for up to 7 days
The copy is dropped at the end.
"""
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.hashing import suggestion_hash      # noqa: E402
from larkspur.verify import verify_run            # noqa: E402
from larkspur.warehouse import connect            # noqa: E402
from review import last_run                       # noqa: E402

COPY = "out_suggestions_tamper_copy"


def main():
    wh = connect()
    run_id = last_run()
    wh.query(f"DROP TABLE IF EXISTS {COPY}")
    if not re.fullmatch(r"R-[A-Za-z0-9-]+", run_id):
        raise SystemExit(f"unexpected run ID {run_id!r}")
    wh.query(f"CREATE TABLE {COPY} AS SELECT * FROM out_suggestions WHERE run_id = '{run_id}'")
    v = verify_run(wh, run_id, COPY)
    print(f"1. Copy of {run_id}: {v['lines']} lines. Verify: {'intact' if v['ok'] else v['problems']}")
    target = wh.query(f"SELECT * FROM {COPY} WHERE run_id = @r AND status = 'passed' AND role = 'secondary' "
                      "AND code = 'E78.5' ORDER BY encounter_id, line_no LIMIT 1", r=run_id)[0]
    before = datetime.now(timezone.utc)
    if wh.kind == "bigquery":
        time.sleep(2)
    wh.query(f"UPDATE {COPY} SET code = 'J96.01', confidence = 0.97 "
             "WHERE run_id = @r AND encounter_id = @e AND line_no = @n",
             r=run_id, e=target["encounter_id"], n=target["line_no"])
    print(f"2. Changed {target['encounter_id']} line {target['line_no']} from E78.5 (hyperlipidemia, no severity) "
          f"to J96.01 (acute respiratory failure, major).")
    v = verify_run(wh, run_id, COPY)
    print("3. Verify after the edit:\n   " + "\n   ".join(v["problems"]))
    row = wh.query(f"SELECT * FROM {COPY} WHERE run_id = @r AND encounter_id = @e AND line_no = @n",
                   r=run_id, e=target["encounter_id"], n=target["line_no"])[0]
    ev = [x["passage_id"] for x in wh.query("SELECT passage_id FROM out_evidence WHERE run_id = @r AND "
                                             "encounter_id = @e AND line_no = @n", r=run_id,
                                             e=target["encounter_id"], n=target["line_no"])]
    wh.query(f"UPDATE {COPY} SET row_sha256 = @h WHERE run_id = @r AND encounter_id = @e AND line_no = @n",
             h=suggestion_hash(row, ev), r=run_id, e=target["encounter_id"], n=target["line_no"])
    v = verify_run(wh, run_id, COPY)
    print("4. Verify after the forger also recomputes the row's hash:\n   " + "\n   ".join(v["problems"]))
    if wh.kind == "bigquery":
        old = wh.query(f"SELECT code, confidence FROM {COPY} FOR SYSTEM_TIME AS OF @t "
                       "WHERE run_id = @r AND encounter_id = @e AND line_no = @n",
                       t=before, r=run_id, e=target["encounter_id"], n=target["line_no"])
        print(f"5. Time travel to {before:%H:%M:%S} UTC shows the row as it was: {old}")
    else:
        print("5. (In BigQuery, time travel would now show the row as it was before the edit.)")
    wh.query(f"DROP TABLE IF EXISTS {COPY}")
    print("The copy is dropped; out_suggestions was never touched.")


if __name__ == "__main__":
    main()
