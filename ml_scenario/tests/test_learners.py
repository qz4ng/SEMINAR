import functools
import json

import numpy as np
import pytest

from scipy.special import expit
from sklearn.linear_model import LogisticRegression

from ml_scenario import learners
from ml_scenario.estimator import FitFailure
from ml_scenario.learners import fit_nuisance, nuisance, tuning
from ml_scenario.learners.nnlogit import NonNegLogit
from ml_scenario.simulate import variable


def _rep(n=300):
    df = variable.generate("T0", n, 3)
    return variable.design(df, "T0", "continuous"), df.A.to_numpy(), df.Y.to_numpy(), df


def test_glm_is_full_sample_and_parametric():
    X, a, y, _ = _rep()
    nu = fit_nuisance(X, a, y, "glm", seed=0)
    assert nu["parametric"] and nu["status"] == {"e": "ok", "mu": "ok"}
    assert np.allclose(nu["e"], nuisance.fit_propensity(a, X))


def test_perfect_separation_is_reported():
    X, a, y, _ = _rep(60)
    X = np.column_stack([X, a])
    nu = fit_nuisance(X, a, y, "glm", seed=0, need=("e",))
    assert nu["e"] is None and nu["status"]["e"] in ("perfect_separation", "ps_at_boundary", "ps_not_converged")


def test_intercept_only_falls_back_to_glm():
    X, a, y, _ = _rep()
    nu = fit_nuisance(X[:, :1], a, y, "rf", seed=0)
    assert nu["parametric"] and np.allclose(nu["e"], a.mean())


def test_oracle():
    X, a, y, df = _rep()
    nu = fit_nuisance(X, a, y, "oracle", seed=0, truth=df)
    assert np.array_equal(nu["e"], df.e.to_numpy()) and np.allclose(nu["mu1"] - nu["mu0"], 2)


def _cheap(monkeypatch):
    monkeypatch.setattr(learners, "RF_TREES", 20)
    monkeypatch.setattr(nuisance, "tune", functools.partial(tuning.tune, n_iter=2, cv=2))


def test_rf_crossfit_is_reproducible(monkeypatch):
    _cheap(monkeypatch)
    X, a, y, _ = _rep()
    seed = np.random.SeedSequence(7)
    n1 = fit_nuisance(X, a, y, "rf", seed=seed, k_folds=2)
    n2 = fit_nuisance(X, a, y, "rf", seed=np.random.SeedSequence(7), k_folds=2)
    assert n1["status"] == {"e": "ok", "mu": "ok"} and not n1["parametric"]
    assert np.array_equal(n1["e"], n2["e"]) and np.array_equal(n1["mu1"], n2["mu1"])
    assert len(n1["params"]) == 2 * 3


def test_tune_once_uses_the_full_sample_and_keeps_predictions_out_of_fold(monkeypatch):
    _cheap(monkeypatch)
    X, a, y, _ = _rep()
    sizes = []
    monkeypatch.setattr(nuisance, "tune", lambda name, task, X, *args, _tune=nuisance.tune, **kw: sizes.append(len(X)) or _tune(name, task, X, *args, **kw))
    nu = fit_nuisance(X, a, y, "rf", seed=0, k_folds=2, tune_once=True)
    assert sizes == [300, (a == 0).sum(), (a == 1).sum()]                  # e, mu0, mu1: mỗi hàm một lần, không theo fold
    assert nu["status"] == {"e": "ok", "mu": "ok"} and [p["fold"] for p in nu["params"]] == [-1] * 3
    flipped = fit_nuisance(X, a, np.where(np.arange(300) == 0, y + 100, y), "rf", seed=0, k_folds=2, tune_once=True, need=("e",))
    assert np.array_equal(flipped["e"], fit_nuisance(X, a, y, "rf", seed=0, k_folds=2, tune_once=True, need=("e",))["e"])


def test_gbm_and_super_learner_share_tuned_params_when_tuning_once(monkeypatch):
    pytest.importorskip("xgboost")
    _cheap(monkeypatch)
    X, a, y, _ = _rep()
    nu = {l: fit_nuisance(X, a, y, l, seed=0, k_folds=2, sl_base=("glm", "gbm"), tune_once=True) for l in ("gbm", "sl")}
    gbm, sl = ([json.loads(p["params"]) for p in nu[l]["params"]] for l in ("gbm", "sl"))
    assert gbm == [p["base"]["gbm"] for p in sl] and nu["sl"]["status"] == {"e": "ok", "mu": "ok"}


@pytest.mark.parametrize("name", ["gbm", "mlp"])
def test_gpu_learners_tune_with_early_stopping(name, monkeypatch):
    pytest.importorskip("xgboost" if name == "gbm" else "torch")
    _cheap(monkeypatch)
    X, a, y, _ = _rep()
    p = tuning.tune(name, "clf", X[:, 1:], a, seed=0, n_iter=2, cv=2)
    assert {"gbm": "n_estimators", "mlp": "epochs"}[name] in p
    nu = fit_nuisance(X, a, y, name, seed=0, k_folds=2)
    assert nu["status"] == {"e": "ok", "mu": "ok"}


def test_lasso_and_super_learner_fit(monkeypatch):
    _cheap(monkeypatch)
    monkeypatch.setattr("ml_scenario.learners.tuning.SL_BASE", ("glm", "lasso", "rf"))
    X, a, y, _ = _rep()
    for name in ("lasso", "sl"):
        nu = fit_nuisance(X, a, y, name, seed=1, k_folds=2)
        assert nu["status"] == {"e": "ok", "mu": "ok"}, (name, nu["status"])
        assert np.all((nu["e"] > 0) & (nu["e"] < 1))


def test_rf_tunes_with_fewer_trees_than_final_fit(monkeypatch):
    X, a, y, _ = _rep()
    trees = []
    monkeypatch.setattr(learners, "make", lambda *args, _make=learners.make, **kw: trees.append(_make(*args, **kw)) or trees[-1])
    p = tuning.tune("rf", "clf", X[:, 1:], a, seed=0, n_iter=2, cv=2)
    assert [m.n_estimators for m in trees] == [tuning.RF_TUNE_TREES] * 4 and "n_estimators" not in p
    assert learners.make("rf", "clf", **p).n_estimators == learners.RF_TREES > tuning.RF_TUNE_TREES


def test_super_learner_requires_tuned_params():
    for task in ("clf", "reg"):
        with pytest.raises(ValueError, match="đã tune"):
            learners.make("sl", task)


def test_super_learner_ps_combines_on_logit_scale():
    """Chỉ một learner con (glm): logit ê của sl = w * logit ê glm với cùng một w >= 0 ở mọi quan sát, kể cả ở đuôi."""
    X, a, _, _ = _rep(1000)
    X = X[:, 1:]
    lg = lambda m: np.log(m.predict_proba(X)[:, 1] / m.predict_proba(X)[:, 0])
    sl = learners.make("sl", "clf", base={"glm": {}}).fit(X, a)
    w = sl.final_estimator_.coef_
    assert w.shape == (1,) and w[0] > 0.5
    assert np.allclose(lg(sl), w[0] * lg(learners.make("glm", "clf").fit(X, a)))


def test_nnlogit_matches_unpenalized_logistic_when_constraint_is_inactive():
    z = np.random.default_rng(0).normal(size=(4000, 2))
    a = np.random.default_rng(1).binomial(1, expit(1.2 * z[:, 0] + 0.6 * z[:, 1]))
    free = LogisticRegression(C=np.inf, fit_intercept=False, tol=1e-8).fit(z, a).coef_[0]
    w = NonNegLogit().fit(expit(z), a).coef_
    assert np.allclose(w, free, atol=1e-3) and w.sum() > 1.5     # tổng không bị ép về 1


def test_nnlogit_sets_negative_weight_to_zero():
    rng = np.random.default_rng(2)
    z = rng.normal(size=(4000, 2))
    a = rng.binomial(1, expit(z[:, 0] - 0.5 * z[:, 1]))          # không ràng buộc thì hệ số thứ hai là -0.5
    w = NonNegLogit().fit(expit(z), a).coef_
    assert w[0] > 0.8 and 0 <= w[1] < 1e-8


@pytest.mark.parametrize("seed", [282, 803, 1358])   # các seed mà L-BFGS-B dừng sớm nhưng vẫn báo thành công
def test_nnlogit_reaches_optimum_with_near_duplicate_learners(seed):
    """Hai learner con gần trùng nhau: gradient chiếu tại nghiệm phải bằng 0."""
    rng = np.random.default_rng(seed)
    n = 400
    eta = rng.normal(size=n) * 2.5
    a = rng.binomial(1, expit(eta))
    glm = eta + 0.1 * rng.normal(size=n)
    Z = np.clip(np.column_stack([glm, glm + 0.02 * rng.normal(size=n), 0.4 * eta + 0.3 * rng.normal(size=n),
                                 2 * eta + 2 * rng.normal(size=n)]), -6, 6)
    w = NonNegLogit().fit(expit(Z), a).coef_
    g = Z.T @ (expit(Z @ w) - a) / n
    assert np.abs(w - np.maximum(w - g, 0)).max() < 1e-5


def test_nnlogit_keeps_base_rate_without_intercept():
    """Tỉ lệ treated 20%, X không có tín hiệu: ê vẫn phải quanh 20%."""
    rng = np.random.default_rng(3)
    a = rng.binomial(1, 0.2, 4000)
    P = np.clip(a.mean() + rng.normal(0, 0.02, (4000, 2)), 0.01, 0.99)
    assert NonNegLogit().fit(P, a).predict_proba(P)[:, 1].mean() == pytest.approx(a.mean(), abs=0.01)


def test_nnlogit_accepts_probabilities_at_boundary():
    P = np.random.default_rng(4).uniform(size=(200, 2))
    a = np.random.default_rng(5).binomial(1, P[:, 0])
    P[P < 0.1], P[P > 0.9] = 0.0, 1.0
    p = NonNegLogit().fit(P, a).predict_proba(P)
    assert np.all((p > 0) & (p < 1)) and np.allclose(p.sum(1), 1)
