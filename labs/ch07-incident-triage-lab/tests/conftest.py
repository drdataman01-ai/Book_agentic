"""Tests run from the lab folder; none needs a model, an API key or a cloud account."""
import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
os.environ.setdefault("TELEMETRY_LATENCY", "0")
if not (LAB / "data/telemetry.json").exists():
    subprocess.run([sys.executable, str(LAB / "make_incidents.py")], check=True)
