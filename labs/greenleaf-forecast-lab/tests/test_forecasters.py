"""The forecasters use only the past, and return proper quantiles."""
import numpy as np
import pytest

from greenleaf import data
from greenleaf.forecasters import MovingAverage, SeasonalETS
from greenleaf.standin import StandIn


@pytest.fixture(scope="module")
def d():
    return data.load()


def test_quantiles_have_the_right_shape_and_do_not_cross(d):
    o = d["history_days"] - 7
    for q in (MovingAverage().forecast(o), SeasonalETS().forecast(o),
              StandIn().predict(d["sales"], d["discount"], d["display"], d["holiday"], o)):
        assert q.shape == (len(d["series"]), 7, 9)
        assert (np.diff(q, axis=-1) >= -1e-9).all() and (q >= 0).all()


def test_the_foundation_model_never_sees_sales_on_or_after_the_origin(d):
    o = d["history_days"] - 14
    m = StandIn()
    a = m.predict(d["sales"], d["discount"], d["display"], d["holiday"], o)
    future_changed = d["sales"].copy()
    future_changed[:, o:] *= 5
    b = m.predict(future_changed, d["discount"], d["display"], d["holiday"], o)
    assert np.array_equal(a, b)


def test_the_statistical_forecasters_never_see_the_future(d, monkeypatch):
    o = d["history_days"] - 14
    a, b = MovingAverage().forecast(o), SeasonalETS().forecast(o)
    changed = dict(d)
    changed["sales"] = d["sales"].copy()
    changed["sales"][:, o:] *= 5
    monkeypatch.setattr("greenleaf.forecasters.load", lambda: changed)
    assert np.array_equal(a, MovingAverage().forecast(o))
    assert np.allclose(b, SeasonalETS().forecast(o))


def test_the_stand_in_was_pretrained_on_another_retailers_series():
    import pretrain_standin
    corpus = pretrain_standin.corpus()
    greenleaf = data.load()
    assert corpus["dates"][0] < greenleaf["dates"][0] and len(corpus["stores"]) != len(greenleaf["stores"])
    s = corpus["sales"].reshape(-1, corpus["sales"].shape[-1])
    assert not any(np.array_equal(s[k, :100], greenleaf["sales"][k, :100]) for k in range(50))
