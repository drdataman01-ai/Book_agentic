"""Three-year total cost of ownership for Cymbal's returns desk: build on
three targets, or buy a vendor platform (Chapter 3).

Every input is an illustrative planning figure; replace it with quotes and
measurements before showing the result to a sponsor.
"""
YEARS = 3
REQUESTS_PER_YEAR = 112_000       # return and refund requests
ENGINEER = 190_000                # loaded cost of one engineer-year ($)

OPTIONS = {
    #                      build    platform/yr  ops FTE  per request  integration  exit
    "Build: Agent Runtime": (180_000,  24_000,     0.4,     0.06,        0,          15_000),
    "Build: Cloud Run":     (200_000,  12_000,     0.6,     0.06,        0,          10_000),
    "Build: GKE":           (230_000,  40_000,     1.0,     0.05,        0,          10_000),
    "Buy: vendor platform": (0,        90_000,     0.2,     0.40,    60_000,         50_000),
}


def tco(build, platform, ops_fte, per_request, integration, exit_cost,
        requests=REQUESTS_PER_YEAR):
    yearly = platform + ops_fte * ENGINEER + per_request * requests
    return build + integration + YEARS * yearly + exit_cost


for name, args in OPTIONS.items():
    print(f"{name:22s} 3-year TCO ${tco(*args):>9,.0f}")

print("\nTCO by annual volume (requests):")
print("volume   " + "  ".join(f"{n:>13s}" for n in ("Agent Runtime", "Cloud Run", "GKE", "Vendor")))
for v in (40_000, 112_000, 336_000):
    print(f"{v:7,d}  " + "  ".join(f"${tco(*a, requests=v):>12,.0f}" for a in OPTIONS.values()))
