import functools

import numpy as np
import pytest

from scenario_v2 import learners
from scenario_v2.estimator import FitFailure
from scenario_v2.learners import fit_nuisance, nuisance, tuning
from scenario_v2.simulate import variable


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
    monkeypatch.setattr("scenario_v2.learners.SL_BASE", ("glm", "lasso", "rf"))
    monkeypatch.setattr("scenario_v2.learners.tuning.SL_BASE", ("glm", "lasso", "rf"))
    X, a, y, _ = _rep()
    for name in ("lasso", "sl"):
        nu = fit_nuisance(X, a, y, name, seed=1, k_folds=2)
        assert nu["status"] == {"e": "ok", "mu": "ok"}, (name, nu["status"])
        assert np.all((nu["e"] > 0) & (nu["e"] < 1))
