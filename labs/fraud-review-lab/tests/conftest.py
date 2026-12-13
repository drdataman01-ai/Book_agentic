"""Tests run from the lab folder; none needs a model, an API key or a cloud account."""
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
if not (LAB / "data/transactions.npz").exists():
    subprocess.run([sys.executable, str(LAB / "make_transactions.py")], check=True)
if not (LAB / "data/decisions.npz").exists():
    subprocess.run([sys.executable, str(LAB / "train_model.py")], check=True, cwd=LAB)
