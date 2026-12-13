"""Copy the completed versions of the three functions you write over the skeletons.

    python use_solution.py
    git checkout harbor/operations.py order_desk/allocation_client.py order_desk/agent.py   # back to the skeletons
"""
import shutil
from pathlib import Path

LAB = Path(__file__).resolve().parent
for src, dest in [("operations.py", "harbor/operations.py"), ("allocation_client.py", "order_desk/allocation_client.py"),
                  ("agent.py", "order_desk/agent.py")]:
    shutil.copy(LAB / "solution" / src, LAB / dest)
    print(f"copied solution/{src} -> {dest}")
