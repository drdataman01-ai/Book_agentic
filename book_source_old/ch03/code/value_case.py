"""Annual value case and one-at-a-time sensitivity for Cymbal's returns design (Chapter 4)."""

BASE = dict(
    requests=112_320,       # return and refund requests per year (9,360 a month)
    customers=90_000,       # distinct customers who ask about a return in a year
    loss_drop=0.01,         # 1 point fewer of those customers stop buying
    customer_value=600,     # margin from keeping one customer ($)
    minutes_today=8.0,      # people's minutes per request today
    auto_share=0.55,        # share resolved with no person (replay of 2,000 requests)
    escalated_minutes=9.5,  # minutes when a request reaches a person (+1.5 to catch up)
    redeploy_share=0.75,    # share of freed time that turns into money
    cost_per_min=0.62,      # blended cost of a person's minute ($)
    seat_cost=0.45,         # contact-centre software per request a person handles ($)
    refund_share=0.75,      # share of requests that end in a refund
    err_before=0.022,       # share of refunds against policy today (audit of 400)
    err_after=0.003,        # ... with the policy enforced in the returns server
    loss_per_err=90,        # money paid out per refund against policy ($)
    model_cost=0.011,       # model + tool calls per request resolved automatically ($)
    platform_cost=36_000,   # hosting, search, monitoring per year ($)
    support_cost=80_000,    # 0.5 FTE engineer to run and improve it ($/yr)
)
BUILD_COST = 150_000        # one-time: build, integration, change management ($)


def annual(p):
    growth = p["customers"] * p["loss_drop"] * p["customer_value"]
    to_person = 1 - p["auto_share"]
    minutes_saved = p["minutes_today"] - to_person * p["escalated_minutes"]
    labor = p["requests"] * minutes_saved * p["cost_per_min"] * p["redeploy_share"]
    software = p["requests"] * p["auto_share"] * p["seat_cost"]
    errors = (p["requests"] * p["refund_share"]
              * (p["err_before"] - p["err_after"]) * p["loss_per_err"])
    run = (p["requests"] * p["auto_share"] * p["model_cost"]
           + p["platform_cost"] + p["support_cost"])
    return dict(growth=growth, labor=labor, software=software,
                errors=errors, run=-run)


def net(p):
    return sum(annual(p).values())


parts = annual(BASE)
total = sum(parts.values())
for k, v in parts.items():
    print(f"{k:9s} {v:>12,.0f}")
print(f"{'net':9s} {total:>12,.0f}   payback {12 * BUILD_COST / total:.1f} months")

# One-at-a-time sensitivity: low and high value for the riskiest inputs
RANGES = dict(loss_drop=(0.0, 0.02), redeploy_share=(0.5, 1.0),
              auto_share=(0.33, 0.70), loss_per_err=(40, 200),
              err_after=(0.008, 0.0), model_cost=(0.11, 0.001))
swing = {k: (net({**BASE, k: lo}), net({**BASE, k: hi}))
         for k, (lo, hi) in RANGES.items()}
print("\ninput             net@low     net@high")
for k, (n_lo, n_hi) in sorted(swing.items(), key=lambda kv: -abs(kv[1][1] - kv[1][0])):
    print(f"{k:15s} {n_lo:>10,.0f} {n_hi:>11,.0f}")

# Floor case: no retention benefit, and only the outsourced half of the
# freed time counted, because outsourced agents are paid per productive hour
floor = net({**BASE, "loss_drop": 0.0, "redeploy_share": 0.5})
print(f"\nfloor case {floor:,.0f}   payback {12 * BUILD_COST / floor:.1f} months")
