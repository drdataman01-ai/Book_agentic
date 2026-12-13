"""The decision rule of Section 11.6, written before the backtest is run.

The foundation model is adopted if it improves simulated profit on fresh items
by at least 2% over the statistical design's models, with no product category
worse by more than 1%. Otherwise the statistical design's models are used.

Lab step 3: decide is a skeleton; `python use_solution.py` copies in the completed version.
"""
MIN_GAIN = 0.02            # at least 2% more simulated profit overall
MAX_CATEGORY_LOSS = 0.01   # no category more than 1% worse
CHALLENGER, INCUMBENT = "foundation_model", "seasonal_ets"


def decide(summary: dict) -> dict:
    """Apply the rule to backtest.json's summary.

    Returns {"adopt": bool, "winner": name, "gain": overall relative gain,
             "category_gains": {category: relative gain}, "reasons": [str, ...]}.
    """
    # SKELETON (Lab step 3). Compare CHALLENGER with INCUMBENT on simulated profit, overall and by
    # category. Adopt only if the overall gain is at least MIN_GAIN and no category's gain is below
    # -MAX_CATEGORY_LOSS; give one reason for each part of the rule that fails. Round each gain to
    # 9 decimal places, so that exactly -1% counts as -1%.
    raise NotImplementedError("Lab step 3: write decide (see solution/decision.py)")