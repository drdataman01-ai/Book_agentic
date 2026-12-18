"""Copy the completed tools.py and guards.py over the skeletons in app/.

    python use_solution.py            # use the completed versions
    git checkout app/tools.py app/guards.py   # go back to the skeletons
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
for name in ("tools.py", "guards.py"):
    shutil.copy(LAB / "solution" / name, LAB / "app" / name)
    print(f"copied solution/{name} -> app/{name}")
