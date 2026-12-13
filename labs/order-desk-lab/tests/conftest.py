import os
import sys
from pathlib import Path

os.environ.setdefault("DESK_BUILD_ON_IMPORT", "0")
LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
