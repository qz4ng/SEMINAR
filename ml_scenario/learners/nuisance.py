"""
nuisance.py - fit_nuisance: e(X), mu0(X), mu1(X) cho một rep.

glm     statsmodels Logit (báo lỗi rõ: rank_deficient, perfect_separation, ps_not_converged, ps_at_boundary;
        không clip, không phạt) + OLS riêng từng nhóm, fit trên TOÀN mẫu với chính X. parametric=True
        => estimator dùng SE hiệu chỉnh (IPTW, RA).
ML      cross-fitting K_FOLDS fold phân tầng theo A; trong mỗi fold: tune trên phần train -> refit -> dự đoán fold.
        Bỏ cột hằng (cột chặn); không còn cột nào thì quay về glm.
        tune_once=True: tune một lần trên cả mẫu rồi giữ siêu tham số đó ở mọi fold (dự đoán vẫn ngoài fold).
oracle  e, mu0, mu0 + tau thật (truth là DataFrame của rep).
"""

from __future__ import annotations

import json
import warnings

import numpy as np
import statsmodels.api as sm
from sklearn.model_selection import StratifiedKFold
from statsmodels.tools.sm_exceptions import PerfectSeparationWarning

from .. import config
from ..estimator._common import FitFailure, check_rank
from . import make
from .tuning import fit, predict, tune

try:
    from statsmodels.tools.sm_exceptions import PerfectSeparationError
except ImportError:
    PerfectSeparationError = FitFailure

ML_FAILURES = (ValueError, RuntimeError, np.linalg.LinAlgError)


def fit_propensity(a, X) -> np.ndarray:
    """Logistic không phạt; lỗi -> FitFailure với mã lý do."""
    check_rank(X)
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            res = sm.Logit(a, X).fit(disp=False, maxiter=100)
    except PerfectSeparationError:
        raise FitFailure("perfect_separation")
    if any(issubclass(w.category, PerfectSeparationWarning) for w in caught):
        raise FitFailure("perfect_separation")
    if not res.mle_retvals.get("converged", False):
        raise FitFailure("ps_not_converged")
    e = np.asarray(res.predict(X))
    if not np.isfinite(e).all() or np.any((e <= 0) | (e >= 1)):
        raise FitFailure("ps_at_boundary")
    return e


def arm_predictions(y, a, X):
    """OLS riêng nhóm A=0 và A=1 trên X, dự đoán cho mọi quan sát. Ô rỗng -> FitFailure (không dùng pseudoinverse)."""
    out = []
    for t in (0, 1):
        xt = X[a == t]
        check_rank(xt)
        if len(xt) <= X.shape[1]:
            raise FitFailure("outcome_group_too_small")
        out.append(X @ np.linalg.lstsq(xt, y[a == t], rcond=None)[0])
    return out[0], out[1]


def _try(nu, part, fn):
    try:
        return fn()
    except (FitFailure, np.linalg.LinAlgError) + ML_FAILURES as exc:
        nu["status"][part] = str(exc) or type(exc).__name__
        return None


def fit_nuisance(X, a, y, learner: str, seed, device: str = "cpu", need=("e", "mu"),
                 k_folds: int = config.K_FOLDS, truth=None, sl_base=None, tune_once: bool = False) -> dict:
    """
    X: ma trận thiết kế có cột chặn; seed: SeedSequence (config.seed_for(..., stream=1)) hoặc int.
    sl_base: learner con của sl, None = SL_BASE.
    Trả dict: e, mu0, mu1 (None nếu không cần hoặc lỗi), status {e, mu}, parametric, learner,
    params (list {nuisance, fold, params(JSON)}: siêu tham số được chọn; fold = -1 khi tune_once), seed (int, cho estimator
    có ngẫu nhiên).
    """
    nu = {"learner": learner, "e": None, "mu0": None, "mu1": None, "parametric": False, "params": [],
          "status": {k: "ok" for k in need}, "seed": int(np.random.default_rng(seed).integers(2 ** 31 - 1))}
    if learner == "oracle":
        if "e" in need:
            nu["e"] = truth["e"].to_numpy(float)
        if "mu" in need:
            if "mu0" in truth:
                nu["mu0"] = truth["mu0"].to_numpy(float)
                nu["mu1"] = nu["mu0"] + truth["tau"].to_numpy(float)
            else:
                nu["status"]["mu"] = "oracle_mu_unavailable"
        return nu
    Xml = X[:, X.std(0) > 0]
    if learner == "glm" or Xml.shape[1] == 0:
        nu["parametric"] = True
        if "e" in need:
            nu["e"] = _try(nu, "e", lambda: fit_propensity(a, X))
        if "mu" in need:
            mu = _try(nu, "mu", lambda: arm_predictions(y, a, X))
            if mu is not None:
                nu["mu0"], nu["mu1"] = mu
        return nu

    rng = np.random.default_rng(seed)
    draw = lambda: int(rng.integers(2 ** 31 - 1))
    n = len(a)
    pred = {k: np.full(n, np.nan) for k in ("e", "mu0", "mu1")}
    folds = StratifiedKFold(k_folds, shuffle=True, random_state=draw()).split(Xml, a)

    once = {}

    def choose(name, task, rows, target, s, k):
        p = tune(learner, task, Xml[rows], target[rows], s, device, sl_base=sl_base)
        nu["params"].append({"nuisance": name, "fold": k, "params": json.dumps(p, default=str)})
        return p

    def one(name, task, rows, target, test, k):
        s = draw()
        p = once[name] if tune_once else choose(name, task, rows, target, s, k)
        m = fit(make(learner, task, device, s, **p), learner, Xml[rows], target[rows])
        pred[name][test] = predict(m, task, Xml[test])

    if tune_once:
        if "e" in need:
            _try(nu, "e", lambda: once.update(e=choose("e", "clf", np.arange(n), a, draw(), -1)))
        if "mu" in need:
            for t in (0, 1):
                _try(nu, "mu", lambda t=t: once.update({f"mu{t}": choose(f"mu{t}", "reg", np.flatnonzero(a == t), y, draw(), -1)}))

    for k, (tr, te) in enumerate(folds):
        if "e" in need and nu["status"]["e"] == "ok":
            _try(nu, "e", lambda: one("e", "clf", tr, a, te, k))
        if "mu" in need and nu["status"]["mu"] == "ok":
            for t in (0, 1):
                _try(nu, "mu", lambda t=t: one(f"mu{t}", "reg", tr[a[tr] == t], y, te, k))
    if "e" in need and nu["status"]["e"] == "ok":
        nu["e"] = pred["e"]
    if "mu" in need and nu["status"]["mu"] == "ok":
        nu["mu0"], nu["mu1"] = pred["mu0"], pred["mu1"]
    return nu
