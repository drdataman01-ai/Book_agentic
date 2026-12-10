"""Annual value case and one-at-a-time sensitivity for Lakeshore's refund design (Chapter 4)."""

BASE = dict(
    requests=124_800,       # refund requests per year (2,400 a week)
    customers=100_000,      # distinct customers who ask for a refund in a year
    closure_drop=0.01,      # 1 point fewer of those customers close their accounts
    customer_value=2_400,   # value to the bank of keeping one customer ($)
    minutes_saved=16,       # analyst minutes saved per request (18 -> 2)
    redeploy_share=0.5,     # share of freed analyst time that turns into value
    cost_per_min=1.20,      # loaded analyst cost per minute ($)
    credit_share=0.70,      # share of requests that end in a credit
    err_before=0.05,        # share of credits outside the policy today
    err_after=0.005,        # ... with the policy enforced in code
    loss_per_err=140,       # money paid out per out-of-policy credit ($)
    review_today=0.10,      # share of requests a supervisor reviews today
    review_share=0.10,      # ... and in the new design
    review_min=10,          # supervisor minutes per review
    model_cost=0.05,        # model + tool calls per request ($)
    platform_cost=36_000,   # hosting, search, monitoring per year ($)
    support_cost=80_000,    # 0.5 FTE engineer to run and improve it ($/yr)
)
BUILD_COST = 250_000        # one-time: build, integration, change management ($)

def annual(p):
    growth = p["customers"] * p["closure_drop"] * p["customer_value"]
    labor = p["requests"] * p["minutes_saved"] * p["cost_per_min"] * p["redeploy_share"]
    errors = p["requests"] * p["credit_share"] * (p["err_before"] - p["err_after"]) * p["loss_per_err"]
    review = p["requests"] * (p["review_share"] - p["review_today"]) * p["review_min"] * p["cost_per_min"]
    run = p["requests"] * p["model_cost"] + p["platform_cost"] + p["support_cost"]
    return dict(growth=growth, labor=labor, errors=errors,
                review=-review, run=-run)

parts = annual(BASE)
total = sum(parts.values())
for k, v in parts.items():
    print(f"{k:8s} {v:>12,.0f}")
print(f"{'net':8s} {total:>12,.0f}   payback {12 * BUILD_COST / total:.1f} months")

# One-at-a-time sensitivity: low and high value for the riskiest inputs
RANGES = dict(closure_drop=(0.0, 0.02), redeploy_share=(0.0, 1.0),
              model_cost=(0.50, 0.01), review_share=(0.40, 0.05),
              err_after=(0.01, 0.0), loss_per_err=(60, 300))
def net(p):
    return sum(annual(p).values())

swing = {k: (net({**BASE, k: lo}), net({**BASE, k: hi}))
         for k, (lo, hi) in RANGES.items()}
print("\ninput            net@low     net@high")
by_width = sorted(swing.items(), key=lambda kv: -abs(kv[1][1] - kv[1][0]))
for k, (n_lo, n_hi) in by_width:
    print(f"{k:15s} {n_lo:>10,.0f} {n_hi:>11,.0f}")

floor = net({**BASE, "closure_drop": 0.0})
print(f"\nfloor case (no retention benefit) {floor:,.0f}   payback {12 * BUILD_COST / floor:.1f} months")
