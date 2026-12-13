"""Tests run from the lab folder; none needs a model, an API key or a cloud account."""
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
if not (LAB / "data/flights.json").exists():
    subprocess.run([sys.executable, str(LAB / "make_storm.py")], check=True)
