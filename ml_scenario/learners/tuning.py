"""
tuning.py - Chọn siêu tham số trong MỘT rep, trên phần train của một fold cross-fitting:
N_ITER cấu hình (ParameterSampler) x CV_FOLDS fold CV bên trong; early stopping trên fold validation của CV trong.
Chọn cấu hình có loss trung bình nhỏ nhất (log loss / MSE); số vòng (cây, epoch) = trung bình best_iteration + 1.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import log_loss, mean_squared_error
from sklearn.model_selection import KFold, ParameterSampler, StratifiedKFold

from .. import config
from .spaces import RF_TUNE_TREES, ROUNDS, SL_BASE, SPACES


def fit(model, name: str, X, y, X_val=None, y_val=None):
    """Fit, kèm tập validation cho early stopping với gbm / mlp."""
    if X_val is not None and name == "gbm":
        model.fit(X, y, eval_set=[(X_val, y_val)], verbose=False)
    elif X_val is not None and name == "mlp":
        model.fit(X, y, eval_set=(X_val, y_val))
    else:
        model.fit(X, y)
    return model


def predict(model, task: str, X) -> np.ndarray:
    return np.asarray(model.predict_proba(X)[:, 1] if task == "clf" else model.predict(X), float)


def _loss(task, y, p) -> float:
    if task == "clf":
        return log_loss(y, np.clip(p, 1e-15, 1 - 1e-15), labels=[0, 1])
    return mean_squared_error(y, p)


def _best_iteration(model, name: str) -> int:
    return int(model.best_iteration if name == "gbm" else model.best_epoch_)


_TUNED = {}   # sl tune lại đúng những gì rf, gbm vừa tune (cùng dữ liệu, cùng seed): lấy lại kết quả thay vì chạy hai lần


def tune(name: str, task: str, X, y, seed: int, device: str = "cpu",
         n_iter: int = config.N_ITER, cv: int = config.CV_FOLDS, sl_base=None) -> dict:
    """Trả dict siêu tham số tốt nhất ({} nếu learner không có siêu tham số cần tune ở đây). sl_base: learner con của sl, None = SL_BASE."""
    from . import make
    if name == "sl":
        return {"base": {k: tune(k, task, X, y, seed, device, n_iter, cv) for k in sl_base or SL_BASE}}
    if name not in SPACES:
        return {}
    key = (name, task, seed, device, n_iter, cv, hash(X.tobytes()), hash(y.tobytes()))
    if key in _TUNED:
        return dict(_TUNED[key])
    split = (StratifiedKFold if task == "clf" else KFold)(cv, shuffle=True, random_state=seed)
    folds = list(split.split(X, y))
    early = name in ROUNDS
    trees = {"n_estimators": RF_TUNE_TREES} if name == "rf" else {}
    best_loss, best, best_iters = np.inf, None, None
    for params in ParameterSampler(SPACES[name], n_iter, random_state=seed):
        losses, iters = [], []
        for tr, va in folds:
            m = fit(make(name, task, device, seed, early_stop=early, **params, **trees), name,
                    X[tr], y[tr], X[va], y[va])
            losses.append(_loss(task, y[va], predict(m, task, X[va])))
            if early:
                iters.append(_best_iteration(m, name))
        if np.mean(losses) < best_loss:
            best_loss, best, best_iters = np.mean(losses), dict(params), iters
    if early:
        best[ROUNDS[name]] = int(np.mean(best_iters)) + 1
    _TUNED[key] = dict(best)
    return best
