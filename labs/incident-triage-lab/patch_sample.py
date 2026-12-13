"""Lab step 1: move the sample's hard-coded model name into configuration.

    python patch_sample.py            # show what would change
    python patch_sample.py --apply    # change vendor/software-bug-assistant in place

The pinned software-bug-assistant names its model as a literal,
"gemini-2.5-flash", in two files. A sample that hard-codes its model stops
working when that model is retired. This patch makes both agents read the
model from the MODEL_NAME environment variable instead, keeping the old name
only as a default, so that the model becomes a configuration change that
can be regression-tested (Chapter 2).
"""
import difflib
import re
import sys
from pathlib import Path

SAMPLE = Path(__file__).resolve().parent / "vendor" / "software-bug-assistant" / "software_bug_assistant"
FILES = [SAMPLE / "agent.py", SAMPLE / "tools" / "tools.py"]
LITERAL = re.compile(r'model="(gemini-[\w.-]+)"')

if not SAMPLE.exists():
    sys.exit("Run `sh setup.sh` first: it copies the pinned sample into vendor/.")
apply = "--apply" in sys.argv
for path in FILES:
    old = path.read_text()
    found = LITERAL.findall(old)
    new = LITERAL.sub(lambda m: f'model=os.getenv("MODEL_NAME", "{m[1]}")', old)
    if "import os\n" not in new:
        new = new.replace("from google.adk.agents import Agent",
                          "import os\n\nfrom google.adk.agents import Agent", 1)
    print(f"{path.relative_to(SAMPLE.parents[1])}: hard-coded model(s) {found or 'none (already patched)'}")
    sys.stdout.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                               "before", "after", n=1))
    if apply and new != old:
        path.write_text(new)
print("\napplied" if apply else "\nRun with --apply to change the files.")
