"""Configuration for the risk-routed workflow. Every value can be set in the environment."""
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import meridian

AUTHORITY_FILE = Path(meridian.__file__).resolve().parent / "data" / "authority.json"


@dataclass
class InvoiceConfig:
    # A pinned model version, never a "latest" alias.
    model: str = os.getenv("INVOICE_MODEL", "gemini-3.6-flash")
    # Set from the shadow run (Lab step 4). At 0 every invoice goes to a clerk.
    review_threshold: float = float(os.getenv("REVIEW_THRESHOLD", "0.30"))
    # Shadow mode: record what would be paid, pay nothing. The pilot starts here.
    shadow: bool = os.getenv("SHADOW_MODE", "true").lower() != "false"
    authority: dict = field(default_factory=lambda: json.loads(AUTHORITY_FILE.read_text())
                            if AUTHORITY_FILE.exists() else {})


config = InvoiceConfig()
