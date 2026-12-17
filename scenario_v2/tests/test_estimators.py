import numpy as np
import pytest
import statsmodels.api as sm
from scipy.special import expit

from scenario_v2.estimator import ESTIMATORS, estimate_all, ra
from scenario_v2.learners.nuisance import arm_predictions, fit_propensity


def _data(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(n, 2))
    X = np.column_stack([np.ones(n), x])
    e = expit(0.5 * x[:, 0] + 0.5 * x[:, 1])
    a = rng.binomial(1, e)
    tau = 2 + 0.5 * x[:, 1]
    y = 0.5 * x[:, 0] + 0.5 * x[:, 1] + tau * a + rng.normal(size=n)
    return a, y, X, e, tau


def _glm(a, y, X):
    e = fit_propensity(a, X)
    m0, m1 = arm_predictions(y, a, X)
    return {"e": e, "mu0": m0, "mu1": m1, "parametric": True, "status": {"e": "ok", "mu": "ok"}}


def test_ols_matches_statsmodels_hc1():
    a, y, X, *_ = _data()
    est, se = ESTIMATORS["ols"](a, y, X)
    fit = sm.OLS(y, np.column_stack([X, a])).fit(cov_type="HC1")
    assert est == pytest.approx(fit.params[-1], rel=1e-10)
    assert se == pytest.approx(fit.bse[-1], rel=1e-10)


def test_iptw_corrected_se_matches_sandwich():
    """SE hiệu chỉnh PS = sandwich của hệ (score logit, hai phương trình Hájek), Jacobian số."""
    a, y, X, *_ = _data()
    nu = _glm(a, y, X)
    est, se = ESTIMATORS["iptw"](a, y, X, nu)
    n, p = X.shape
    beta = sm.Logit(a, X).fit(disp=False).params
    m1 = (a / nu["e"]) @ y / (a / nu["e"]).sum()
    m0 = ((1 - a) / (1 - nu["e"])) @ y / ((1 - a) / (1 - nu["e"])).sum()
    theta = np.r_[beta, m1, m0]

    def g(t):
        e = expit(X @ t[:p])
        return np.column_stack([X * (a - e)[:, None], a / e * (y - t[p]), (1 - a) / (1 - e) * (y - t[p + 1])])

    G = g(theta)
    J = np.column_stack([(g(theta + h) - g(theta - h)).mean(0) / (2e-6) for h in np.eye(len(theta)) * 1e-6])
    Jinv = np.linalg.inv(J)
    V = Jinv @ (G.T @ G / n) @ Jinv.T / n
    c = np.zeros(len(theta))
    c[p], c[p + 1] = 1, -1
    assert est == pytest.approx(m1 - m0, rel=1e-10)
    assert se == pytest.approx(np.sqrt(c @ V @ c), rel=2e-3)   # ddof=1 so với ddof=0


def test_ra_equals_lin_regression():
    a, y, X, *_ = _data()
    est, se = ra.estimate(a, y, X, _glm(a, y, X))
    xc = X[:, 1:] - X[:, 1:].mean(0)
    lin = sm.OLS(y, np.column_stack([np.ones(len(y)), a, xc, a[:, None] * xc])).fit()
    assert est == pytest.approx(lin.params[1], rel=1e-10)
    assert np.isfinite(se) and se > 0


def test_oracle_aipw_and_ow_targets():
    a, y, X, e, tau = _data(n=20000, seed=1)
    mu0 = 0.5 * X[:, 1] + 0.5 * X[:, 2]
    nu = {"e": e, "mu0": mu0, "mu1": mu0 + tau, "parametric": False, "status": {}}
    est, se = ESTIMATORS["aipw"](a, y, X, nu)
    assert abs(est - 2) < 4 * se
    w = e * (1 - e)
    est, se = ESTIMATORS["ow"](a, y, X, nu)
    assert abs(est - w @ tau / w.sum()) < 4 * se


def test_estimate_all_records_failures():
    a, y, X, *_ = _data(n=50)
    nu = {"e": None, "mu0": None, "mu1": None, "parametric": True, "status": {"e": "perfect_separation", "mu": "ok"}}
    rows = {r["estimator"]: r for r in estimate_all(a, y, X, nu, ["naive", "iptw", "aipw", "matching"])}
    assert rows["naive"]["status"] == "ok"
    assert rows["iptw"]["status"] == "perfect_separation" and np.isnan(rows["iptw"]["est"])
    one_arm = estimate_all(np.ones(50, int), y, X, nu, ["naive", "ols"])
    assert all(r["status"] == "treatment_group_too_small" for r in one_arm)


def test_ps_at_boundary_is_failure_not_clip():
    a, y, X, e, _ = _data(n=200)
    e = e.copy()
    e[0] = 0.0
    nu = {"e": e, "mu0": y * 0, "mu1": y * 0, "parametric": False, "status": {}}
    rows = {r["estimator"]: r["status"] for r in estimate_all(a, y, X, nu, ["iptw", "aipw", "ow"])}
    assert rows["iptw"] == rows["aipw"] == "ps_at_boundary"
    assert rows["ow"] == "ok"


def test_iptw_plugin_same_estimate_plugin_se():
    a, y, X, *_ = _data()
    nu = _glm(a, y, X)
    est, se = ESTIMATORS["iptw"](a, y, X, nu)
    est_p, se_p = ESTIMATORS["iptw_plugin"](a, y, X, nu)
    assert est_p == pytest.approx(est, rel=1e-12)
    assert np.isfinite(se_p) and se_p != pytest.approx(se, rel=1e-6)
    assert se_p == pytest.approx(ESTIMATORS["iptw"](a, y, X, {**nu, "parametric": False})[1], rel=1e-12)
