import numpy as np
import pytest
import statsmodels.api as sm
from scipy.special import expit

from ml_scenario import balance, plots
from ml_scenario.estimator import ESTIMATORS, NEEDS, bcf, causal_forest, estimate_all, ra
from ml_scenario.learners import fit_nuisance
from ml_scenario.learners.nuisance import arm_predictions, fit_propensity

ML = ["tmle", "dml_plr", "causal_forest", "bcf"]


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


def _oracle(n, seed):
    """Nuisance thật; tau(X) = 2 + 0.5 X2 nên ATE = 2, khác ATO của mẫu."""
    a, y, X, e, tau = _data(n, seed)
    mu0 = 0.5 * X[:, 1] + 0.5 * X[:, 2]
    return a, y, X, e, tau, {"e": e, "mu0": mu0, "mu1": mu0 + tau, "parametric": False, "status": {}, "seed": seed}


@pytest.fixture
def small_forests(monkeypatch):
    monkeypatch.setattr(causal_forest, "TREES", 200)
    monkeypatch.setattr(bcf, "MCMC", 50)


@pytest.mark.parametrize("wrong", ["none", "mu", "e"])
def test_tmle_is_doubly_robust(wrong):
    a, y, X, e, tau, nu = _oracle(20000, 1)
    if wrong == "mu":
        nu.update(mu0=np.full(len(y), y.mean()), mu1=np.full(len(y), y.mean()))
    if wrong == "e":
        nu["e"] = np.full(len(y), a.mean())
    est, se = ESTIMATORS["tmle"](a, y, X, nu)
    assert abs(est - 2) < 4 * se and 0 < se < 0.05


def test_tmle_stays_in_outcome_range():
    """Y nhị phân, e sát biên: AIPW có thể vượt [-1, 1], TMLE thì không."""
    rng = np.random.default_rng(0)
    e = np.r_[np.full(95, 0.5), np.full(5, 0.01)]
    a = np.r_[rng.binomial(1, 0.5, 95), np.ones(5, int)]
    y = np.where(a == 1, 1.0, 0.0)
    y[:4] = 1 - y[:4]
    nu = {"e": e, "mu0": np.full(100, 0.5), "mu1": np.full(100, 0.5), "parametric": False, "status": {}}
    assert ESTIMATORS["aipw"](a, y, None, nu)[0] > 1
    assert abs(ESTIMATORS["tmle"](a, y, None, nu)[0]) <= 1


def test_dml_plr_is_residual_regression_and_targets_ato():
    a, y, X, e, tau, nu = _oracle(20000, 2)
    est, se = ESTIMATORS["dml_plr"](a, y, X, nu)
    v, u = a - e, y - (nu["mu0"] + e * tau)
    fit = sm.OLS(u, v).fit(cov_type="HC0")
    assert est == pytest.approx(fit.params[0], rel=1e-10) and se == pytest.approx(fit.bse[0], rel=1e-3)
    w = e * (1 - e)
    assert abs(est - w @ tau / w.sum()) < 4 * se


def test_causal_forest_ate_and_cate(small_forests):
    a, y, X, e, tau, nu = _oracle(4000, 3)
    est, se = ESTIMATORS["causal_forest"](a, y, X, nu)
    assert abs(est - 2) < 4 * se
    cate = causal_forest.cate_oob(a, y, X, nu)
    assert np.corrcoef(cate, tau)[0, 1] > 0.7
    assert np.array_equal(cate, causal_forest.cate_oob(a, y, X, nu))


def test_causal_forest_cate_is_out_of_bag(small_forests):
    """tau hằng: dự đoán out-of-bag không được bám theo nhiễu của chính quan sát đó."""
    rng = np.random.default_rng(4)
    X, a, eps = np.column_stack([np.ones(1000), rng.normal(size=(1000, 2))]), rng.binomial(1, 0.5, 1000), rng.normal(size=1000)
    nu = {"e": np.full(1000, 0.5), "mu0": np.zeros(1000), "mu1": np.ones(1000), "status": {}, "seed": 0}
    cate = causal_forest.cate_oob(a, a + eps, X, nu)
    assert np.corrcoef(cate, eps * (2 * a - 1))[0, 1] < 0.1


def test_bcf_recovers_ate(small_forests):
    pytest.importorskip("stochtree")
    a, y, X, e, tau, nu = _oracle(1000, 5)
    est, se = ESTIMATORS["bcf"](a, y, X, nu)
    assert abs(est - tau.mean()) < 4 * se and se < 0.2
    assert ESTIMATORS["bcf"](a, y, X, nu) == (est, se)


def test_ra_keeps_its_se_unless_rows_are_dropped():
    a, y, X, *_ = _data(400, 6)
    nu = fit_nuisance(X, a, y, "glm", seed=0)
    se = {m: estimate_all(a, y, X, nu, ["ra"], balance.apply(a, nu["e"], m))[0]["se"] for m in ("none", "clip_ps:0.4", "winsorize:0.9", "trim:0.3")}
    assert se["none"] == se["clip_ps:0.4"] == se["winsorize:0.9"] > 0 and np.isnan(se["trim:0.3"])


@pytest.mark.parametrize("method", ["none", "trim:0.3", "clip_ps", "winsorize:0.9"])
def test_ml_estimators_run_after_balance(method, small_forests):
    pytest.importorskip("stochtree")
    a, y, X, *_ = _data(400, 6)
    nu = fit_nuisance(X, a, y, "glm", seed=np.random.SeedSequence(1))
    rows = estimate_all(a, y, X, nu, ML, balance.apply(a, nu["e"], method))
    assert [r["status"] for r in rows] == ["ok"] * 4
    assert all(abs(r["est"] - 2) < 1 and r["se"] > 0 for r in rows)
    assert {r["estimator"]: r["estimand"] for r in rows} == {"tmle": "ATE", "dml_plr": "ATO", "causal_forest": "ATE", "bcf": "ATE"}


def test_ml_estimators_without_covariates(small_forests):
    """Analysis không hiệu chỉnh biến nào: X chỉ có cột chặn."""
    pytest.importorskip("stochtree")
    a, y, X, *_ = _data(400, 7)
    nu = fit_nuisance(X[:, :1], a, y, "glm", seed=0)
    rows = estimate_all(a, y, X[:, :1], nu, ML)
    assert [r["status"] for r in rows] == ["ok"] * 4


def test_ml_estimators_record_failures(small_forests):
    a, y, X, e, tau, nu = _oracle(200, 8)
    bad = {**nu, "e": None, "status": {"e": "perfect_separation"}}
    assert {r["status"] for r in estimate_all(a, y, X, bad, ML)} == {"perfect_separation"}
    e = e.copy()
    e[0] = 0.0
    rows = {r["estimator"]: r["status"] for r in estimate_all(a, y, X, {**nu, "e": e}, ["tmle", "causal_forest", "dml_plr"])}
    assert rows == {"tmle": "ps_at_boundary", "causal_forest": "ps_at_boundary", "dml_plr": "ok"}
    assert estimate_all(a, np.ones(200), X, nu, ["tmle"])[0]["status"] != "ok"


def test_every_estimator_is_registered_for_plots():
    assert set(NEEDS) == set(ESTIMATORS) == set(plots.ESTIMATOR_ORDER) == set(plots.LABELS) - {"none"}
    colors = [plots.style(m)["color"] for m in ESTIMATORS]
    assert len(set(colors)) == len(colors)
