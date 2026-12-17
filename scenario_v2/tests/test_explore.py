import numpy as np
import pytest

from scenario_v2 import explore
from scenario_v2.simulate import distribution, role, variable


def test_one_sample_role():
    out = explore.one_sample(role, "confounder", 400, estimators=("naive", "ols", "iptw", "aipw"))
    assert set(out["e"]) == set(role.analyses("confounder"))
    assert out["e"]["none"] is not None and len(out["a"]) == 400
    est = out["estimates"]
    assert set(est.analysis) == set(role.analyses("confounder")) and (est.truth == role.truth("confounder")).all()
    assert list(out["balance"]["C1"].index) == ["C1"] and "smd_after" in out["balance"]["C1"]


def test_one_sample_marks_omitted_variable():
    out = explore.one_sample(variable, "V1", 500, estimators=("ols", "iptw"))
    t = out["balance"]["S2"]
    assert "X3" in t.index and not t.loc["X3", "in_model"] and t.loc["X1", "in_model"]


def test_large_sample_bias():
    d = explore.large_sample(role, "confounder", ("ols",), n=20_000)
    b = d.set_index("analysis").bias
    assert abs(b["C1"]) < 0.1 and b["none"] > 0.5    # bỏ confounder thì OLS chệch, hiệu chỉnh C1 thì không


def test_fwl_and_ols_weight():
    rng = np.random.default_rng(0)
    n = 5000
    X = np.column_stack([np.ones(n), rng.normal(size=n)])
    a = rng.binomial(1, 0.5, n).astype(float)
    y = X[:, 1] + 2 * a + rng.normal(size=n)
    f = explore.fwl(X, a, y)
    assert f["sd_sqrt_n"] == pytest.approx(f["sigma_res"] / f["sd_a_res"])
    assert f["sigma_res"] == pytest.approx(1, abs=0.05)
    e = 1 / (1 + np.exp(-X[:, 1]))
    w, L = explore.ols_weight(X, e)
    assert np.allclose(X.T @ (e - L), 0, atol=1e-8) and np.allclose(w, e * (1 - L))


def test_diagnostics_mc():
    s = distribution.location(0, 0.5)
    d = explore.diagnostics_mc(distribution, [s], 300, 3)
    assert list(d.scenario) == [s] and d.ps_failed.iloc[0] == 0
    assert 0 < d.ess_ratio.iloc[0] <= 1 and {"smd_before_X2", "smd_after_X2", "vr_after_X2"} <= set(d)
    assert 0 <= d.balanced_X2.iloc[0] <= 1


def test_variable_variant():
    name = variable.variant("V5", x3=(0.5, 0.5, 0.2))
    assert name.startswith("V5__") and variable.analyses(name) == variable.analyses("V5")
    assert variable.variant("V5", x3=(0.5, 0.5, 0.2)) == name
    df = variable.generate(name, 20_000, 1)
    assert np.corrcoef(df.X1, df.X3)[0, 1] == pytest.approx(0.2, abs=0.03)
