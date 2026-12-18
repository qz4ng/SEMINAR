"""
ra.py - Regression adjustment: mean(mu1_hat - mu0_hat), mô hình outcome riêng từng nhóm.

SE: khi mu từ glm (OLS từng nhóm trên chính X, toàn mẫu) dùng IF của hệ estimating equations
(est_ra của ols_unfavorable.ipynb), tương đương OLS có tương tác A x (X - Xbar) (Lin 2013).
Với learner ML chưa có SE hợp lệ: trả NaN (coverage bỏ qua dòng này).
"""

import numpy as np

from ._common import need, se_from_if


def estimate(a, y, X, nu, w=None):
    need(nu, "mu")
    m0, m1 = nu["mu0"], nu["mu1"]
    theta = float(np.mean(m1 - m0))
    if not nu.get("parametric"):
        return theta, np.nan
    n, xbar = len(y), X.mean(0)
    psi = m1 - m0 - theta
    for t, sign, m in ((1, 1.0, m1), (0, -1.0, m0)):
        at = (a == t).astype(float)
        M = (X * at[:, None]).T @ X / n
        psi = psi + sign * (X @ np.linalg.solve(M, xbar)) * at * (y - m)
    return theta, se_from_if(psi)
