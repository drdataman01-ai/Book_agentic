"""Copy the completed guards.py over the skeleton in triage_agent/.

    python use_solution.py                       # use the completed version
    git checkout triage_agent/guards.py          # go back to the skeleton
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
shutil.copy(LAB / "solution" / "guards.py", LAB / "triage_agent" / "guards.py")
print("copied solution/guards.py -> triage_agent/guards.py")
