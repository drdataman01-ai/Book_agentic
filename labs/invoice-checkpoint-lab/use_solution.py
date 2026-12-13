"""Copy the completed controls.py over the skeleton in invoice_agent/.

    python use_solution.py                         # use the completed version
    git checkout invoice_agent/controls.py         # go back to the skeleton
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
shutil.copy(LAB / "solution" / "controls.py", LAB / "invoice_agent" / "controls.py")
print("copied solution/controls.py -> invoice_agent/controls.py")
