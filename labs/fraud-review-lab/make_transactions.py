"""Generate 18 months of Northgate Bank's synthetic card-not-present transactions.

    python make_transactions.py          # about 15 seconds; data/ is about 60 MB

Writes, deterministically, into data/:
  transactions.npz   about 1.6 million transactions, June 2025 to November 2026,
                     with the features the authorization platform recorded,
                     whether each was fraud, and the day the fraud was reported
  cards.npz          each card's typical behaviour (its "usual" values)
  merchants.npz      each merchant's category and fraud history

Fraud labels arrive late, as in life: most within two weeks, some after two
months, a few after three or four. So at the end of November 2026 the fraud
in September to November is not yet fully known -- which Lab step 5 is about.
From month 13 on, part of the fraud comes from account takeover on the
cardholder's own device, so the pattern shifts after the training period.

The bank, cards, merchants and amounts are all invented.
"""
from datetime import date, timedelta
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent / "data"
START = date(2025, 6, 1)
END = date(2026, 11, 30)
PER_DAY = 3_000
FRAUD_RATE = 0.0015
N_CARDS, N_MERCHANTS = 60_000, 5_000
CATEGORIES = ["groceries", "fashion", "electronics", "travel", "digital goods", "gift cards",
              "restaurants", "home", "health", "subscriptions"]
CATEGORY_RISK = np.array([0.2, 0.6, 1.6, 1.2, 1.8, 2.5, 0.3, 0.7, 0.4, 0.9])


def main():
    rng = np.random.default_rng(80)
    OUT.mkdir(exist_ok=True)
    days = (END - START).days + 1
    n = days * PER_DAY

    # Cards: a typical amount, a usual hour, a home area, an age.
    card_typical = np.round(np.exp(rng.normal(3.9, 0.6, N_CARDS)), 2)
    card_hour = rng.normal(15, 3.5, N_CARDS).clip(7, 23)
    card_geo = rng.exponential(12, N_CARDS) + 2
    card_opened = rng.integers(30, 3650, N_CARDS)

    # Merchants: a category and a hidden riskiness; merchant_risk is its observed fraud rate.
    m_cat = rng.choice(len(CATEGORIES), N_MERCHANTS, p=np.full(len(CATEGORIES), 0.1))
    m_hidden = rng.gamma(2.0, 0.5, N_MERCHANTS) * CATEGORY_RISK[m_cat]
    merchant_risk = np.round(np.clip(0.0008 * m_hidden * rng.lognormal(0, 0.3, N_MERCHANTS), 0, 0.05), 5)
    m_weight_legit = 1 / (1 + m_hidden)
    m_weight_fraud = m_hidden ** 1.5

    day = np.repeat(np.arange(days), PER_DAY)
    month = np.array([(START + timedelta(days=int(d))).month for d in range(days)])[day]
    year = np.array([(START + timedelta(days=int(d))).year for d in range(days)])[day]
    month_index = (year - 2025) * 12 + month - 5                    # 1 = June 2025 ... 18 = Nov 2026
    fraud = rng.random(n) < FRAUD_RATE * (1 + 0.02 * (month_index - 1))
    takeover = fraud & (month_index >= 13) & (rng.random(n) < 0.4)  # the new pattern
    card = rng.integers(0, N_CARDS, n)
    merchant = np.where(fraud,
                        rng.choice(N_MERCHANTS, n, p=m_weight_fraud / m_weight_fraud.sum()),
                        rng.choice(N_MERCHANTS, n, p=m_weight_legit / m_weight_legit.sum()))

    ratio = np.where(fraud, rng.lognormal(1.3, 0.7, n), rng.lognormal(0, 0.45, n))
    ratio = np.where(takeover, rng.lognormal(0.5, 0.5, n), ratio)
    amount = np.round(card_typical[card] * ratio, 2)
    history_median = card_typical[card] * rng.lognormal(0, 0.1, n)
    feats = {
        "amount_vs_history": np.round(amount / history_median, 3),
        "new_device": (rng.random(n) < np.where(takeover, 0.08, np.where(fraud, 0.65, 0.03))).astype(np.int8),
        "merchant_risk": merchant_risk[merchant],
        "geo_distance_km": np.round(np.where(
            fraud & ~takeover, rng.lognormal(5.5, 1.3, n),
            np.where(rng.random(n) < 0.02, rng.lognormal(6.5, 0.8, n), rng.exponential(card_geo[card]))), 1),
        "hour_of_day": np.where(fraud & (rng.random(n) < 0.45), rng.integers(0, 6, n),
                                np.round(rng.normal(card_hour[card], 3)).clip(0, 23)).astype(np.int8),
        "txn_velocity_1h": np.where(fraud, rng.poisson(1.6, n), rng.poisson(0.2, n)).astype(np.int8),
        "new_merchant": (rng.random(n) < np.where(fraud, 0.8, 0.25)).astype(np.int8),
        "card_age_days": card_opened[card] + day,
        "is_international": (rng.random(n) < np.where(fraud & ~takeover, 0.3, 0.03)).astype(np.int8),
        "log_amount": np.round(np.log10(np.maximum(amount, 1)), 4),
    }
    delay = np.where(rng.random(n) < 0.6, rng.exponential(10, n),
                     np.where(rng.random(n) < 0.75, rng.uniform(20, 60, n), rng.uniform(60, 120, n)))
    reported_day = np.where(fraud, day + np.ceil(delay).astype(int), -1)

    np.savez_compressed(OUT / "transactions.npz", txn_id=np.arange(n, dtype=np.int32) + 10_000_000,
                        day=day.astype(np.int16), month=month_index.astype(np.int8),
                        card=card.astype(np.int32), merchant=merchant.astype(np.int16),
                        amount=amount, channel=rng.choice(np.array(["web", "app"]), n, p=[0.6, 0.4]),
                        is_fraud=fraud, reported_day=reported_day.astype(np.int16), **feats)
    np.savez_compressed(OUT / "cards.npz", typical_amount=card_typical, usual_hour=np.round(card_hour),
                        usual_geo_km=np.round(card_geo, 1), last4=rng.integers(1000, 10000, N_CARDS))
    np.savez_compressed(OUT / "merchants.npz", category=np.array(CATEGORIES)[m_cat],
                        merchant_risk=merchant_risk)
    (OUT / "START_DATE").write_text(START.isoformat() + "\n")
    per_month = np.bincount(month_index[fraud], minlength=19)[1:]
    print(f"{n:,} transactions over {days} days; {fraud.sum():,} fraud ({fraud.mean():.3%}), "
          f"fraud value ${amount[fraud].sum():,.0f}")
    print("fraud per month:", " ".join(str(x) for x in per_month))
    as_of = days - 1
    late = fraud & (reported_day > as_of)
    print(f"as of {END}: {late.sum()} fraud transactions not yet reported "
          f"(months 16-18: {late[month_index >= 16].sum()} of {fraud[month_index >= 16].sum()})")


if __name__ == "__main__":
    main()
