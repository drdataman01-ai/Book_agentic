"""Rules that are code, not instructions: special needs, vouchers and compensation."""
from datetime import datetime

from coral.eu261 import eu261_cancellation

SPECIAL = ("wheelchair", "infant", "baby", "unaccompanied", "minor", "medical", "assistance",
           "mobility", "blind", "deaf", "pregnan", "service animal", "oxygen")
MEAL_EUR, HOTEL_NIGHTS = 15, 1


def is_special(needs: list[str]) -> bool:
    return any(w in n.lower() for n in needs for w in SPECIAL)


def compensation(original: dict, new_arr: str) -> int:
    """EU261 for a cancellation, from the case facts (Listing 9.3); never from a model."""
    delay_h = (datetime.fromisoformat(new_arr) - datetime.fromisoformat(original["arr"])).total_seconds() / 3600
    return eu261_cancellation(original["distance_km"], original["intra_eu"], original["cause"], 0, delay_h)


def vouchers_allowed(original: dict, new_dep: str) -> list[str]:
    wait_h = (datetime.fromisoformat(new_dep) - datetime.fromisoformat(original["dep"])).total_seconds() / 3600
    allowed = ["meal"] if wait_h >= 2 else []
    if new_dep[:10] > original["dep"][:10]:
        allowed.append("hotel")
    return allowed
