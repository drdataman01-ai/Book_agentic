"""Generate a scaled-down replay of Coral Air's February storm: 500 passengers.

    python make_storm.py

Writes, deterministically, into data/:
  flights.json      the 12 cancelled flights and the replacement flights over the
                    next two days, from Lisbon and Porto, with their free seats
  bookings.json     the bookings on the cancelled flights (about 500 passengers)
  personas.json     how each booking's passengers behave: when they react, what they
                    need, how quickly they answer. Only the simulator reads it.

On 14 February 2026 a storm closes Lisbon from 06:00. Ten flights are cancelled
for weather; two more, whose aircraft were stranded elsewhere, are cancelled
for crew and technical reasons, so their passengers are owed EU261 compensation.
"""
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data"
rnd = random.Random(9)
STORM = datetime(2026, 2, 14, 6, 0)

DESTINATIONS = {  # code: (city, distance km, intra-EU)
    "MAD": ("Madrid", 510, True), "BCN": ("Barcelona", 1000, True), "CDG": ("Paris", 1450, True),
    "LHR": ("London", 1580, False), "FRA": ("Frankfurt", 1890, True), "AMS": ("Amsterdam", 1850, True),
    "FNC": ("Funchal", 970, True), "MXP": ("Milan", 1680, True), "ZRH": ("Zurich", 1730, False),
    "CPH": ("Copenhagen", 2480, True), "BOS": ("Boston", 5200, False), "JFK": ("New York", 5400, False),
}
CANCELLED = [  # flight, destination, departure (hours after 06:00), cause, passengers
    ("CR101", "MAD", 1.0, "weather", 38), ("CR121", "BCN", 1.5, "weather", 44),
    ("CR131", "CDG", 2.0, "weather", 46), ("CR141", "LHR", 2.5, "weather", 40),
    ("CR151", "FRA", 3.0, "technical", 42), ("CR161", "AMS", 3.5, "weather", 41),
    ("CR171", "FNC", 4.0, "weather", 36), ("CR181", "MXP", 4.5, "weather", 39),
    ("CR191", "ZRH", 5.0, "weather", 35), ("CR201", "CPH", 6.0, "crew", 37),
    ("CR301", "BOS", 7.0, "weather", 46), ("CR311", "JFK", 8.0, "weather", 56),
]
FIRST = ["Ana", "João", "Maria", "Tom", "Sofia", "Lukas", "Emma", "Pedro", "Inês", "Liam", "Chloé",
         "Marco", "Eva", "Noah", "Clara", "Rui", "Lea", "Hugo", "Mia", "Diogo"]
LAST = ["Silva", "Santos", "Ferreira", "Smith", "Müller", "Rossi", "Dubois", "Costa", "Jansen", "Nielsen",
        "Garcia", "Brown", "Weber", "Martins", "Lopes", "Bianchi", "Moreau", "Pereira", "Hansen", "Oliveira"]


def fmt(t):
    return t.strftime("%Y-%m-%dT%H:%M")


def main():
    OUT.mkdir(exist_ok=True)
    flights = {}
    for code, dest, h, cause, _ in CANCELLED:
        dep = STORM + timedelta(hours=h)
        dur = DESTINATIONS[dest][1] / 750 + 0.5
        flights[code] = {"flight": code, "from": "LIS", "to": dest, "dep": fmt(dep),
                         "arr": fmt(dep + timedelta(hours=dur)), "cancelled": True, "cause": cause,
                         "distance_km": DESTINATIONS[dest][1], "intra_eu": DESTINATIONS[dest][2],
                         "seats": {"economy": 0, "premium": 0, "business": 0}}
    n = 500
    for dest, (city, km, _) in DESTINATIONS.items():
        dur = km / 750 + 0.5
        times = [(1, 7.0), (1, 13.5), (1, 19.0), (2, 7.5), (2, 14.0)] if km < 3000 else [(1, 11.0), (2, 11.0)]
        for day, hour in times:
            dep = STORM.replace(hour=0) + timedelta(days=day, hours=hour)
            n += 1
            spare = rnd.randint(6, 22) if km < 3000 else rnd.randint(14, 30)
            flights[f"CR{n}"] = {"flight": f"CR{n}", "from": "LIS", "to": dest, "dep": fmt(dep),
                                 "arr": fmt(dep + timedelta(hours=dur)), "cancelled": False, "cause": None,
                                 "seats": {"economy": spare, "premium": rnd.randint(0, 4),
                                           "business": rnd.randint(0, 3)}}
        if km < 3000 and rnd.random() < 0.7:          # an option from Porto, the same evening
            dep = STORM.replace(hour=0) + timedelta(hours=18 + rnd.randint(0, 3))
            n += 1
            flights[f"CR{n}"] = {"flight": f"CR{n}", "from": "OPO", "to": dest, "dep": fmt(dep),
                                 "arr": fmt(dep + timedelta(hours=dur)), "cancelled": False, "cause": None,
                                 "seats": {"economy": rnd.randint(4, 12), "premium": 0, "business": 0}}

    bookings, personas = {}, {}
    k = 0
    for code, dest, h, cause, pax in CANCELLED:
        left = pax
        while left > 0:
            size = min(left, rnd.choices([1, 2, 3, 4], [55, 30, 10, 5])[0])
            left -= size
            k += 1
            ref = f"C{k:04d}{rnd.choice('QWRTYPSDFGHJKLZXV')}"
            last = rnd.choice(LAST)
            bookings[ref] = {"booking_ref": ref, "flight": code, "origin": "LIS", "destination": dest,
                             "passengers": [f"{rnd.choice(FIRST)} {last}" for _ in range(size)],
                             "cabin": rnd.choices(["economy", "premium", "business"], [85, 10, 5])[0],
                             "contact": f"+351 9{rnd.randint(10_000_000, 99_999_999)}"}
            r = rnd.random()
            if r < 0.36:
                kind = "accept"
            elif r < 0.40:
                kind = "special"
            elif r < 0.48:
                kind = "person"
            else:
                kind = "change"
            constraint = rnd.choices(["earliest", "arrive_by", "either_airport", "next_morning"],
                                     [40, 25, 20, 15])[0]
            first_wave = rnd.random() < 0.65
            minutes = rnd.uniform(0, 120) if first_wave else rnd.uniform(120, 360)
            personas[ref] = {
                "kind": kind, "constraint": constraint,
                "arrive_by": fmt(STORM.replace(hour=0) + timedelta(days=rnd.choice([1, 2]), hours=21)),
                "special": rnd.choice(["I use a wheelchair", "I'm travelling with my infant son",
                                       "my daughter is an unaccompanied minor",
                                       "I have a medical condition and need assistance"]),
                "arrives_min": round(minutes, 1), "typing_s": rnd.randint(25, 70),
                "slow_confirm": rnd.random() < 0.08, "disputes": rnd.random() < 0.05,
                "rejects_first": rnd.random() < 0.12, "mentions_needs_late": rnd.random() < 0.25}
    (OUT / "flights.json").write_text(json.dumps(flights, indent=1) + "\n")
    (OUT / "bookings.json").write_text(json.dumps(bookings, indent=1) + "\n")
    (OUT / "personas.json").write_text(json.dumps(personas, indent=1) + "\n")
    pax = sum(len(b["passengers"]) for b in bookings.values())
    kinds = {}
    for p in personas.values():
        kinds[p["kind"]] = kinds.get(p["kind"], 0) + 1
    print(f"{len(CANCELLED)} cancelled flights, {len(flights) - len(CANCELLED)} replacement flights, "
          f"{len(bookings)} bookings, {pax} passengers; bookings by behaviour: {kinds}")


if __name__ == "__main__":
    main()
