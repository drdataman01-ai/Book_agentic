"""A short shadow run and its report: the pipeline of Lab step 4 works end to end."""
import asyncio
from argparse import Namespace

import shadow_report
import shadow_run


def test_shadow_run_and_report(capsys):
    from invoice_agent.audit import AUDIT_FILE
    asyncio.run(shadow_run.main(Namespace(limit=400, model="offline")))
    shadow_report.main(AUDIT_FILE)
    out = capsys.readouterr().out
    assert "Amount >= $1,000" in out and "Recommended REVIEW_THRESHOLD" in out
