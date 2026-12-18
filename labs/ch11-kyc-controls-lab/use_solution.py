"""Copy the completed kestrel/checks.py over the skeleton.

    python use_solution.py                 # use the completed version
    git checkout kestrel/checks.py         # go back to the skeleton
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
shutil.copy(LAB / "solution" / "checks.py", LAB / "kestrel" / "checks.py")
print("copied solution/checks.py -> kestrel/checks.py")
