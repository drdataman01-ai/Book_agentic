"""The backtest's metrics (Section 11.6): the quantile that will be ordered, and what ordering it earns.

Orders use each product's critical ratio, so the main metric is the pinball
loss of exactly that quantile. The most direct metric is simulated profit:
order that quantile through the newsvendor rule every day of the backtest and
add up what it would have earned, given what actually sold.
"""
import numpy as np

LEVELS = np.array([round(0.1 * k, 1) for k in range(1, 10)])


def quantile_at(q: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """Interpolate quantile forecasts (series, days, 9 levels) at each series' level tau (series,)."""
    tau = np.clip(tau, LEVELS[0], LEVELS[-1])
    pos = (tau - LEVELS[0]) / 0.1
    lo = np.minimum(np.floor(pos).astype(int), len(LEVELS) - 2)
    w = (pos - lo)[:, None]
    rows = np.arange(q.shape[0])
    return q[rows, :, lo] * (1 - w) + q[rows, :, lo + 1] * w


def pinball(y: np.ndarray, f: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """Pinball loss of forecast f for actuals y at level tau (series,), elementwise."""
    tau = tau[:, None]
    diff = y - f
    return np.maximum(tau * diff, (tau - 1) * diff)


def simulated_profit(order: np.ndarray, demand: np.ndarray, economics: np.ndarray) -> np.ndarray:
    """Daily profit of ordering `order` units against `demand`; unsold units are salvaged."""
    price, cost, salvage = (economics[:, k][:, None] for k in range(3))
    sold = np.minimum(order, demand)
    return price * sold - cost * order + salvage * (order - sold)
