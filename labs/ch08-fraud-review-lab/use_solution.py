"""Copy the completed scoring_server.py over the skeleton.

    python use_solution.py                 # use the completed version
    git checkout scoring_server.py         # go back to the skeleton
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
shutil.copy(LAB / "solution" / "scoring_server.py", LAB / "scoring_server.py")
print("copied solution/scoring_server.py -> scoring_server.py")
