"""The backtest's metrics and the newsvendor rule."""
import numpy as np

from greenleaf.data import critical_ratio
from greenleaf.metrics import pinball, quantile_at, simulated_profit


def test_pinball_weights_under_and_over_forecasts_by_tau():
    y = np.array([[10.0, 10.0]])
    f = np.array([[8.0, 12.0]])
    assert np.allclose(pinball(y, f, np.array([0.7])), [[0.7 * 2, 0.3 * 2]])
    assert np.allclose(pinball(y, y, np.array([0.3])), 0)


def test_quantile_at_interpolates_between_levels():
    q = np.tile(np.arange(1, 10, dtype=float), (2, 3, 1))          # level k*0.1 has value k
    out = quantile_at(q, np.array([0.35, 0.9]))
    assert np.allclose(out[0], 3.5) and np.allclose(out[1], 9.0)


def test_simulated_profit_matches_the_newsvendor_arithmetic():
    econ = np.array([[4.00, 2.60, 0.20]])                         # replenish.py's fresh item
    assert np.allclose(simulated_profit(np.array([[10.0]]), np.array([[7.0]]), econ), 4 * 7 - 2.6 * 10 + 0.2 * 3)
    assert np.allclose(simulated_profit(np.array([[5.0]]), np.array([[9.0]]), econ), (4 - 2.6) * 5)
    assert np.isclose(critical_ratio(econ)[0], 1.4 / 3.8)


def test_ordering_the_critical_ratio_beats_ordering_the_mean():
    rng = np.random.default_rng(0)
    econ = np.array([[4.00, 2.60, 0.20]])
    mean = 30.0
    demand = rng.negative_binomial(6, 6 / (6 + mean), (1, 20_000)).astype(float)
    cr = critical_ratio(econ)[0]
    q = np.quantile(rng.negative_binomial(6, 6 / (6 + mean), 100_000), cr)
    assert simulated_profit(np.full_like(demand, q), demand, econ).mean() > \
        simulated_profit(np.full_like(demand, mean), demand, econ).mean()
