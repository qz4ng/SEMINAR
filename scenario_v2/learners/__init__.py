"""
learners - Learner cho nuisance e(X) (clf) và mu_a(X) (reg). Siêu tham số học từ dữ liệu từng rep (tuning.tune).

    glm     logistic không phạt / OLS                     CPU
    lasso   LogisticRegressionCV L1 / LassoCV (lambda CV)  CPU
    rf      RandomForest của sklearn                       CPU (n_jobs=1: các rep đã chạy song song)
    gbm     XGBoost hist, early stopping                   device (cuda:k)
    mlp     MLP PyTorch, early stopping                    device (cuda:k)
    sl      stacking các learner trên, meta bằng CV        theo learner con
    oracle  e, mu thật từ DGP (chỉ để đối chiếu)
xgboost và torch chỉ được import khi dùng gbm / mlp.
"""

from __future__ import annotations

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor, StackingClassifier, StackingRegressor
from sklearn.linear_model import LassoCV, LinearRegression, LogisticRegression, LogisticRegressionCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .. import config
from .spaces import MAX_ROUNDS, PATIENCE, RF_TREES, SL_BASE

LEARNERS = ("glm", "lasso", "rf", "gbm", "mlp", "sl", "oracle")

# sklearn >= 1.8 bỏ penalty= và dùng l1_ratios; bản cũ hơn cần penalty="l1" (như ml_scenario/learners.py)
_L1 = (dict(l1_ratios=(1.0,), use_legacy_attributes=False)
       if tuple(map(int, sklearn.__version__.split(".")[:2])) >= (1, 8) else dict(penalty="l1"))


def make(name: str, task: str, device: str = "cpu", seed: int = 0, early_stop: bool = False, **params):
    """Estimator kiểu sklearn chưa fit. task = "clf" (e) hoặc "reg" (mu). params lấy từ tuning.tune."""
    clf = task == "clf"
    if name == "glm":
        return make_pipeline(StandardScaler(), LogisticRegression(C=np.inf, max_iter=2000)) if clf else LinearRegression()
    if name == "lasso":
        if clf:
            return make_pipeline(StandardScaler(), LogisticRegressionCV(
                Cs=10, solver="saga", **_L1, scoring="neg_log_loss", cv=config.CV_FOLDS, max_iter=2000,
                random_state=seed))
        return make_pipeline(StandardScaler(), LassoCV(cv=config.CV_FOLDS, max_iter=5000, random_state=seed))
    if name == "rf":
        cls = RandomForestClassifier if clf else RandomForestRegressor
        return cls(n_estimators=RF_TREES, n_jobs=1, random_state=seed, **params)
    if name == "gbm":
        from xgboost import XGBClassifier, XGBRegressor
        cls = XGBClassifier if clf else XGBRegressor
        params = {"n_estimators": MAX_ROUNDS["gbm"], **params}
        return cls(tree_method="hist", device=device, random_state=seed, n_jobs=1, verbosity=0,
                   eval_metric="logloss" if clf else "rmse",
                   early_stopping_rounds=PATIENCE["gbm"] if early_stop else None, **params)
    if name == "mlp":
        from .mlp import MLPClassifier, MLPRegressor
        cls = MLPClassifier if clf else MLPRegressor
        params = {"epochs": MAX_ROUNDS["mlp"], **params}
        return cls(device=device, random_state=seed, early_stop=early_stop, patience=PATIENCE["mlp"], **params)
    if name == "sl":
        base = params.get("base", {})
        est = [(k, make(k, task, device, seed, **base.get(k, {}))) for k in SL_BASE]
        if clf:
            return StackingClassifier(est, final_estimator=LogisticRegression(), cv=config.CV_FOLDS)
        # NNLS làm meta-learner như SuperLearner (van der Laan)
        return StackingRegressor(est, final_estimator=LinearRegression(positive=True), cv=config.CV_FOLDS)
    raise ValueError(f"Learner không có: {name}. Chọn: {LEARNERS}")


from .nuisance import fit_nuisance  # noqa: E402  (nuisance import make từ module này)
from .tuning import tune  # noqa: E402
