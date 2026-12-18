"""Copy the completed versions of the three functions you write over the skeletons.

    python use_solution.py                                  # use the completed versions
    git checkout greenleaf/metrics.py greenleaf/decision.py greenleaf/service.py   # back to the skeletons
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
for name in ("metrics.py", "decision.py", "service.py"):
    shutil.copy(LAB / "solution" / name, LAB / "greenleaf" / name)
    print(f"copied solution/{name} -> greenleaf/{name}")
