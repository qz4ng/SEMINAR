"""
learners - Learner cho nuisance e(X) (clf) và mu_a(X) (reg). Siêu tham số học từ dữ liệu từng rep (tuning.tune).

    glm     logistic không phạt / OLS                     CPU
    lasso   LogisticRegressionCV L1 / LassoCV (lambda CV)  CPU
    rf      RandomForest của sklearn                       CPU (n_jobs=1: các rep đã chạy song song)
    gbm     XGBoost hist, early stopping                   device (cuda:k)
    mlp     MLP PyTorch, early stopping                    device (cuda:k)
    sl      stacking các learner con (mặc định SL_BASE)    theo learner con (PS: nnlogit.py; mu: NNLS)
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
from .nnlogit import NonNegLogit
from .spaces import MAX_ROUNDS, PATIENCE, RF_TREES, SL_BASE  # noqa: F401  (notebook đọc SL_BASE từ đây)

LEARNERS = ("glm", "lasso", "rf", "gbm", "mlp", "sl", "oracle")

# sklearn >= 1.8 bỏ penalty= và dùng l1_ratios; bản cũ hơn cần penalty="l1"
_L1 = (dict(l1_ratios=(1.0,), use_legacy_attributes=False)
       if tuple(map(int, sklearn.__version__.split(".")[:2])) >= (1, 8) else dict(penalty="l1"))

LASSO_CS = np.logspace(-3, 1, 30)   # vùng C có ích của L1 khi X đã chuẩn hóa; C = 10 đã gần như không phạt


def make(name: str, task: str, device: str = "cpu", seed: int = 0, early_stop: bool = False, **params):
    """Estimator kiểu sklearn chưa fit. task = "clf" (e) hoặc "reg" (mu). params lấy từ tuning.tune."""
    clf = task == "clf"
    if name == "glm":
        return make_pipeline(StandardScaler(), LogisticRegression(C=np.inf, max_iter=2000)) if clf else LinearRegression()
    if name == "lasso":
        if clf:
            return make_pipeline(StandardScaler(), LogisticRegressionCV(
                Cs=LASSO_CS, solver="saga", **_L1, scoring="neg_log_loss", cv=config.CV_FOLDS, max_iter=2000,
                random_state=seed))
        return make_pipeline(StandardScaler(), LassoCV(cv=config.CV_FOLDS, max_iter=5000, random_state=seed))
    if name == "rf":
        cls = RandomForestClassifier if clf else RandomForestRegressor
        return cls(n_jobs=1, random_state=seed, **{"n_estimators": RF_TREES, **params})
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
        if "base" not in params:   # thiếu thì gbm chạy hết MAX_ROUNDS mà không có early stopping
            raise ValueError('sl cần siêu tham số đã tune: make("sl", task, **tune("sl", task, X, y, seed))')
        est = [(k, make(k, task, device, seed, **p)) for k, p in params["base"].items()]
        if clf:
            return StackingClassifier(est, final_estimator=NonNegLogit(), cv=config.CV_FOLDS, stack_method="predict_proba")
        # NNLS làm meta-learner như SuperLearner (van der Laan)
        return StackingRegressor(est, final_estimator=LinearRegression(positive=True), cv=config.CV_FOLDS)
    raise ValueError(f"Learner không có: {name}. Chọn: {LEARNERS}")


from .nuisance import fit_nuisance  # noqa: E402  (nuisance import make từ module này)
from .tuning import tune  # noqa: E402
