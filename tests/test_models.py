"""Unit tests for valuation and risk engines. Run:  python -m pytest -q"""
import numpy as np
import pandas as pd
import pytest
from scipy import stats

import config as C
from src import montecarlo as M, risk, valuation as V, var_models as VM


def test_dcf_matches_hand_calculation():
    fc = pd.DataFrame({"fcff": [100.0, 100.0]}, index=[2027, 2028])
    res = V.dcf(fc, 0.10, 0.0)
    pv = 100 / 1.1 + 100 / 1.1**2
    tv = 100 / 0.10 / 1.1**2
    assert res["enterprise_value"] == pytest.approx(pv + tv)
    assert res["value_per_share"] == pytest.approx((pv + tv + C.NET_CASH) / C.SHARES_M)


def test_dcf_value_falls_as_wacc_rises():
    fc = V.forecast(C.SCENARIOS["Base"]["growth"], 0.42)
    assert V.dcf(fc, 0.08)["value_per_share"] > V.dcf(fc, 0.10)["value_per_share"] > V.dcf(fc, 0.12)["value_per_share"]


def test_reverse_dcf_recovers_growth():
    w, m = 0.10, 0.42
    target = V.dcf(V.forecast([0.15] * 5, m), w)["value_per_share"]
    assert V.reverse_dcf(target, w, m) == pytest.approx(0.15, abs=1e-4)


def test_monte_carlo_dcf_centres_near_base():
    mc = V.monte_carlo_dcf(0.10, n=20_000)
    base = V.dcf(V.forecast(C.SCENARIOS["Base"]["growth"], C.SCENARIOS["Base"]["ebit_margin"]), 0.10)["value_per_share"]
    assert 0.75 * base < mc["value_per_share"].median() < 1.1 * base   # China-ban draws pull it slightly below base
    assert 0.2 < mc["china_ban"].mean() < 0.3


def test_var_and_es_on_normal_data():
    r = pd.Series(np.random.default_rng(0).normal(0, 0.01, 200_000))
    assert risk.var_hist(r, 0.99) == pytest.approx(2.326 * 0.01, rel=0.02)
    assert risk.es_normal(r, 0.99) == pytest.approx(0.01 * stats.norm.pdf(2.326) / 0.01, rel=0.02)
    assert risk.es_hist(r, 0.99) > risk.var_hist(r, 0.99)


def test_kupiec_and_basel():
    assert risk.kupiec_pof(10, 1000, 0.99)["p_value"] > 0.9
    assert risk.kupiec_pof(30, 1000, 0.99)["p_value"] < 0.001
    assert [risk.basel_traffic_light(x) for x in (4, 5, 9, 10)] == ["Green", "Yellow", "Yellow", "Red"]


def test_christoffersen_detects_clusters():
    spread = np.zeros(1000, dtype=int); spread[::100] = 1
    clustered = np.zeros(1000, dtype=int); clustered[500:510] = 1
    assert VM.christoffersen(spread, 0.99)["p_independence"] > 0.5
    assert VM.christoffersen(clustered, 0.99)["p_independence"] < 0.001


def test_simulated_paths_shape_and_start():
    r = pd.Series(np.random.default_rng(1).normal(0, 0.02, 1500))
    for method in ["garch_fhs", "bootstrap", "gbm"]:
        p = M.simulate_paths(r, 100.0, 50, 500, method)
        assert p.shape == (500, 51) and np.allclose(p[:, 0], 100.0) and (p > 0).all()


def test_density_surface_integrates_to_one():
    p = M.simulate_paths(pd.Series(np.random.default_rng(2).normal(0, 0.02, 1500)), 100.0, 60, 4000, "gbm")
    days, prices, z = M.density_surface(p, step=10, bins=60, clip=(0.0, 1.0))
    width = prices[1] - prices[0]
    assert np.allclose(z.sum(axis=1) * width, 1.0, atol=0.02)
