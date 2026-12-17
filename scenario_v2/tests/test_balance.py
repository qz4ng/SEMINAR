import numpy as np
import pandas as pd

from scenario_v2 import balance


def test_identical_groups_are_balanced():
    x = np.tile(np.arange(10.0), 2)
    a = np.repeat([1, 0], 10)
    assert balance.smd(x, a) == 0
    assert balance.variance_ratio(x, a) == 1


def test_binary_smd_uses_proportions():
    a = np.repeat([1, 0], 100)
    x = np.r_[np.ones(60), np.zeros(40), np.ones(40), np.zeros(60)]
    assert np.isclose(balance.smd(x, a), 0.2 / np.sqrt(0.24))
    assert np.isnan(balance.variance_ratio(x, a))


def test_methods():
    rng = np.random.default_rng(0)
    e = rng.uniform(0.01, 0.99, 1000)
    a = rng.binomial(1, e)
    b = balance.apply(a, e, "trim", alpha=0.05)
    assert np.array_equal(b["keep"], (e >= 0.05) & (e <= 0.95))
    assert balance.apply(a, e, "clip_ps")["e"].min() >= 0.05
    w = balance.apply(a, e, "winsorize", q=0.9)["w"]
    assert w.max() <= np.quantile(balance.ipw_weights(a, e), 0.9) + 1e-12
    assert balance.apply(a, None, "trim")["e"] is None
    assert balance.ess(np.ones(50)) == 50


def test_diagnostics_keys():
    rng = np.random.default_rng(1)
    x = rng.normal(size=500)
    e = 1 / (1 + np.exp(-x))
    a = rng.binomial(1, e)
    covs = pd.DataFrame({"x": x})
    d = balance.diagnostics(a, balance.apply(a, e, "trim"), covs, omitted=covs)
    assert 0 < d["ess_ratio"] <= 1 and d["trim_drop"] > 0
    assert d["max_abs_smd_after"] < d["max_abs_smd_before"]


def test_method_thresholds_in_name():
    rng = np.random.default_rng(0)
    e = rng.uniform(0.001, 0.999, 1000)
    a = rng.binomial(1, e)
    assert np.array_equal(balance.apply(a, e, "trim:0.01")["keep"], (e >= 0.01) & (e <= 0.99))
    assert balance.apply(a, e, "clip_ps:0.1")["e"].min() >= 0.1
    assert np.array_equal(balance.apply(a, e, "trim:0.05")["keep"], balance.apply(a, e, "trim")["keep"])


def test_diagnostics_e_outside_and_empty_arm():
    a = np.r_[np.ones(8, int), np.zeros(2, int)]
    e = np.r_[np.full(8, 0.97), np.full(2, 0.5)]
    covs = pd.DataFrame({"x": np.arange(10.0)})
    d = balance.diagnostics(a, balance.apply(a, e, "none"), covs)
    assert d["e_outside"] == 0.8
    # một nhóm chỉ có 1 quan sát (overlap cực kém): SMD không xác định, chẩn đoán không được làm hỏng cả rep
    a1 = np.r_[np.ones(9, int), 0]
    assert np.isnan(balance.smd(np.arange(10.0), a1))
    d = balance.diagnostics(a1, balance.apply(a1, None, "none"), covs)
    assert np.isnan(d["max_abs_smd_before"]) and np.isnan(d["e_outside"])
