"""Three forecasters for the backtest, all producing quantiles for the next 7 days.

Each forecaster's forecast(origin, horizon) uses only data before day `origin`
and returns an array of shape (series, horizon, 9) for the quantiles 0.1..0.9.
  - MovingAverage: today's method, the mean of the last 28 days.
  - SeasonalETS: the statistical design, additive exponential smoothing with a
    weekly season on log sales (ETS(A,N,A)), parameters chosen per series.
  - FoundationModel: the pinned time-series foundation model, given promotions
    and holidays as known-future covariates (tsfm.py).
The two statistical forecasters turn their point forecast into quantiles with a
negative binomial whose dispersion is estimated from each series' own errors.
"""
import numpy as np
from scipy.stats import nbinom

from .data import QUANTILES, load


def nb_quantiles(mean: np.ndarray, var: np.ndarray) -> np.ndarray:
    """Quantiles 0.1..0.9 of a negative binomial with the given mean and variance (broadcast)."""
    mean = np.maximum(mean, 0.05)
    var = np.maximum(var, mean * 1.05)
    n = mean ** 2 / (var - mean)
    p = n / (n + mean)
    return np.stack([nbinom.ppf(q, n, p) for q in QUANTILES], axis=-1)


class MovingAverage:
    name = "moving_average"
    version = "ma28@1"

    def forecast(self, origin: int, horizon: int = 7) -> np.ndarray:
        y = load()["sales"][:, :origin]
        point = y[:, -28:].mean(axis=1)
        # its own one-day-ahead errors over the last 8 weeks give the spread
        errs = np.stack([y[:, t] - y[:, t - 28:t].mean(axis=1) for t in range(origin - 56, origin)], axis=1)
        var = (errs ** 2).mean(axis=1)
        return nb_quantiles(np.repeat(point[:, None], horizon, 1), np.repeat(var[:, None], horizon, 1))


class SeasonalETS:
    name = "seasonal_ets"
    version = "ets_ana_log@1"
    GRID = [(a, g) for a in (0.03, 0.08, 0.15, 0.3) for g in (0.03, 0.1, 0.25)]

    def __init__(self):
        self._cache = {}

    def _filter(self, alpha, gamma):
        """One pass over all history for one parameter pair: one-step forecasts and states by day."""
        if (alpha, gamma) in self._cache:
            return self._cache[(alpha, gamma)]
        y = np.log1p(load()["sales"])
        S, T = y.shape
        level = y[:, :28].mean(axis=1)
        season = np.stack([y[:, d:28:7].mean(axis=1) - level for d in range(7)], axis=1)
        fitted = np.zeros((S, T))
        levels = np.zeros((S, T + 1))
        seasons = np.zeros((S, T + 1, 7))
        levels[:, 0], seasons[:, 0] = level, season
        for t in range(T):
            d = t % 7
            fitted[:, t] = level + season[:, d]
            err = y[:, t] - fitted[:, t]
            level = level + alpha * err
            season = season.copy()
            season[:, d] = season[:, d] + gamma * err
            levels[:, t + 1], seasons[:, t + 1] = level, season
        self._cache[(alpha, gamma)] = (fitted, levels, seasons)
        return self._cache[(alpha, gamma)]

    def forecast(self, origin: int, horizon: int = 7) -> np.ndarray:
        y = np.log1p(load()["sales"])
        raw = load()["sales"]
        S = y.shape[0]
        window = slice(origin - 182, origin)
        best_sse = np.full(S, np.inf)
        point = np.zeros((S, horizon))
        resid_var = np.zeros(S)
        for a, g in self.GRID:
            fitted, levels, seasons = self._filter(a, g)
            e = y[:, window] - fitted[:, window]
            sse = (e ** 2).sum(axis=1)
            better = sse < best_sse
            best_sse[better] = sse[better]
            sigma2 = (e ** 2).mean(axis=1)
            days = [(origin + h) % 7 for h in range(horizon)]
            logf = levels[:, origin][:, None] + seasons[:, origin][:, days]
            f = np.expm1(logf + sigma2[:, None] / 2)
            raw_err = raw[:, window] - np.expm1(fitted[:, window] + sigma2[:, None] / 2)
            point[better] = f[better]
            resid_var[better] = (raw_err[better] ** 2).mean(axis=1)
        return nb_quantiles(point, np.repeat(resid_var[:, None], horizon, 1))
