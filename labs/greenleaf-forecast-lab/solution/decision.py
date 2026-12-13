"""The decision rule of Section 11.6, written before the backtest is run.

The foundation model is adopted if it improves simulated profit on fresh items
by at least 2% over the statistical design's models, with no product category
worse by more than 1%. Otherwise the statistical design's models are used.
"""
MIN_GAIN = 0.02            # at least 2% more simulated profit overall
MAX_CATEGORY_LOSS = 0.01   # no category more than 1% worse
CHALLENGER, INCUMBENT = "foundation_model", "seasonal_ets"


def decide(summary: dict) -> dict:
    """Apply the rule to backtest.json's summary.

    Returns {"adopt": bool, "winner": name, "gain": overall relative gain,
             "category_gains": {category: relative gain}, "reasons": [str, ...]}.
    """
    new, old = summary["forecasters"][CHALLENGER], summary["forecasters"][INCUMBENT]
    gain = round(new["all"]["profit"] / old["all"]["profit"] - 1, 9)        # round away float noise
    category_gains = {c: round(new["by_category"][c]["profit"] / old["by_category"][c]["profit"] - 1, 9)
                      for c in old["by_category"]}
    reasons = []
    if gain < MIN_GAIN:
        reasons.append(f"overall gain {gain:+.1%} is below the required {MIN_GAIN:.0%}")
    for c, g in category_gains.items():
        if g < -MAX_CATEGORY_LOSS:
            reasons.append(f"{c} is {g:+.1%}, worse than the allowed -{MAX_CATEGORY_LOSS:.0%}")
    adopt = not reasons
    return {"adopt": adopt, "winner": CHALLENGER if adopt else INCUMBENT, "gain": gain,
            "category_gains": category_gains, "reasons": reasons}
