"""Weighted trade-off scores and a weight-sensitivity check for Team A's and Team B's returns designs (Chapter 3)."""
import numpy as np

criteria = ["quality", "cost", "speed", "reliability", "security",
            "control", "maintainability", "workload"]
weights = np.array([0.20, 0.10, 0.20, 0.10, 0.10, 0.15, 0.05, 0.10])
scores = {                      # 1 (poor) .. 5 (excellent)
    "Team A": [2, 3, 5, 2, 2, 1, 3, 5],
    "Team B": [4, 4, 4, 4, 4, 4, 3, 4],
}
S = np.array(list(scores.values()), dtype=float)
names = list(scores)

base = S @ weights
for n, s in zip(names, base):
    print(f"{n:8s} {s:.2f}")

# Sensitivity: draw weight vectors near the base weights and count winners.
rng = np.random.default_rng(7)
W = rng.dirichlet(weights * 40, size=10_000)     # concentration 40 -> moderate spread
wins = np.bincount((W @ S.T).argmax(axis=1), minlength=len(names))
for n, k in zip(names, wins):
    print(f"{n:8s} wins {k / len(W):.1%} of perturbed weightings")

# Break-even: how much must one weight rise (others rescaled) before
# Team A's design beats Team B's?
for i, c in enumerate(criteria):
    for w_new in np.arange(weights[i], 0.99, 0.01):
        w = weights * (1 - w_new) / (1 - weights[i]); w[i] = w_new
        if (S @ w)[0] > (S @ w)[1]:
            print(f"Team A overtakes Team B if '{c}' weight rises from {weights[i]:.2f} to {w_new:.2f}")
            break
