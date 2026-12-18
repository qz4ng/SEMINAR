"""
causal_forest.py - Honest causal forest (Wager & Athey 2018; Athey, Tibshirani & Wager 2019), cài bằng cây của sklearn.

Mỗi cây lấy ngẫu nhiên nửa mẫu không hoàn lại, chia đôi (honesty): một phần chọn điểm cắt, phần kia ước lượng trong lá.
Chọn điểm cắt: cây hồi quy của u/v trên X, trọng số v^2 (v = a - e, u = y - m), tức cực tiểu R-loss sum (u - v tau)^2.
tau(x) = sum alpha_i(x) u_i v_i / sum alpha_i(x) v_i^2, alpha là trọng số rừng, chỉ lấy các cây không chứa x (out-of-bag).
ATE như average_treatment_effect của grf: psi = tau + (r1 - r0)(u - v tau), r1 = a/e, r0 = (1-a)/(1-e); SE = sd(psi)/sqrt(n).
Khác grf: cắt theo R-loss trực tiếp thay vì xấp xỉ gradient, không có ràng buộc alpha (tỉ lệ tối thiểu mỗi nhánh).
"""

import numpy as np
from sklearn.tree import DecisionTreeRegressor

from ._common import covariates, need, residuals, se_from_if
from .iptw import _weights

TREES = 500      # chỉ cần tau làm đầu vào cho ATE; muốn báo cáo CATE từng điểm thì tăng (grf mặc định 2000)
MIN_LEAF = 5     # như min.node.size của grf


def cate_oob(a, y, X, nu):
    """tau(X_i) out-of-bag cho mọi quan sát."""
    v, u = residuals(a, y, nu)
    uv, vv = u * v, v * v
    target = np.divide(u, v, out=np.zeros_like(u), where=v != 0)
    X = covariates(X).astype(np.float32)
    n, p = X.shape
    mtry, h = min(int(np.ceil(np.sqrt(p) + 20)), p), n // 4
    rng = np.random.default_rng(nu["seed"])
    num, den = np.zeros(n), np.zeros(n)
    for _ in range(TREES):
        idx = rng.permutation(n)
        split, est, oob = idx[:h], idx[h:2 * h], idx[2 * h:]
        tree = DecisionTreeRegressor(min_samples_leaf=MIN_LEAF, max_features=mtry,
                                     random_state=int(rng.integers(2 ** 31 - 1)))
        leaf = tree.fit(X[split], target[split], sample_weight=vv[split]).apply(X)
        size = np.maximum(np.bincount(leaf[est], minlength=tree.tree_.node_count), 1)
        for total, part in ((num, uv), (den, vv)):
            total[oob] += (np.bincount(leaf[est], part[est], len(size)) / size)[leaf[oob]]
    return num / den


def estimate(a, y, X, nu, w=None):
    r1, r0 = _weights(a, nu, w)
    need(nu, "mu")
    v, u = residuals(a, y, nu)
    tau = cate_oob(a, y, X, nu)
    psi = tau + (r1 - r0) * (u - v * tau)
    return float(psi.mean()), se_from_if(psi)
