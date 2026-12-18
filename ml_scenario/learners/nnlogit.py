"""
nnlogit.py - Tầng cuối của sl cho PS: logit e = sum_j w_j logit p_j với w_j >= 0, không phạt, không hệ số chặn.

w >= 0: các learner con gần trùng nhau (glm, lasso) không nhận hệ số trái dấu.
Không ép sum w = 1: khi mọi learner con đều kéo e về giữa, tổng w > 1 kéo giãn lại được.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.base import BaseEstimator, ClassifierMixin


def _clipped_logit(p):
    return logit(np.clip(p, 1e-3, 1 - 1e-3))   # rf có thể cho xác suất đúng bằng 0 hoặc 1


class NonNegLogit(ClassifierMixin, BaseEstimator):
    def fit(self, P, a):
        self.classes_ = np.array([0, 1])
        Z, a = _clipped_logit(P), np.asarray(a, float)
        k = Z.shape[1]

        def log_loss(w):
            eta = Z @ w
            return np.mean(np.logaddexp(0, eta) - a * eta), Z.T @ (expit(eta) - a) / len(a)

        # SLSQP: L-BFGS-B đôi khi dừng sớm mà vẫn báo thành công khi các learner con gần trùng nhau
        res = minimize(log_loss, np.full(k, 1 / k), jac=True, method="SLSQP", bounds=[(0, None)] * k,
                       options={"ftol": 1e-12, "maxiter": 1000})
        if not res.success:
            raise ValueError("sl_meta_not_converged")
        self.coef_ = np.maximum(res.x, 0)
        return self

    def predict_proba(self, P):
        p = expit(_clipped_logit(P) @ self.coef_)
        return np.column_stack([1 - p, p])
