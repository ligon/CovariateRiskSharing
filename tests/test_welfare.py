"""Exercise the two fits using CFEDemands' own panel generator."""
import inspect

import numpy as np
import pytest
from cfe import Regression

from src.welfare import compare_welfare, welfare_regression


@pytest.mark.skipif('w_estimator' not in inspect.signature(Regression).parameters,
                    reason='The archived library predates joint welfare estimation')
def test_fit_uses_library_default_or_requested_legacy():
    from cfe.dgp import frisch_panel

    rng = np.random.default_rng(20)
    y, d, _ = frisch_panel([.5, 1., 1.6], rng.normal(size=(50, 2)), rng=rng)
    default = welfare_regression(y, d)
    legacy = welfare_regression(y, d, 'legacy')
    assert default.attrs['w_estimator'] == 'joint'
    assert legacy.attrs['w_estimator'] == 'legacy'
    assert default.attrs['Mpd'] and legacy.attrs['Mpd']
    np.testing.assert_allclose(default.get_w(), legacy.get_w(), atol=1e-8, rtol=0)


@pytest.mark.skipif('w_estimator' not in inspect.signature(Regression).parameters,
                    reason='The archived library predates joint welfare estimation')
def test_unequal_baskets_change_welfare_at_fixed_loadings():
    from cfe.dgp import frisch_panel

    rng = np.random.default_rng(20250118)
    w = rng.normal(size=(100, 2))
    mask = rng.uniform(size=(100, 2, 4)) > .35
    mask[:, :, 0] = True
    y, d, _ = frisch_panel([.5, .9, 1.3, 1.6], w, rng=rng)
    stats = compare_welfare(y[mask.ravel()], d)
    assert stats['observations'] == 200
    assert stats['correlation'] == pytest.approx(.9994732, abs=1e-6)
    assert stats['rms'] == pytest.approx(.0323775, abs=1e-6)
    assert stats['max_abs'] == pytest.approx(.0732251, abs=1e-6)
