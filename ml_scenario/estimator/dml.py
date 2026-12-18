"""
dml.py - DML cho mô hình tuyến tính từng phần (PLR, Chernozhukov et al. 2018): Y = theta A + g(X) + eps.

Partialling-out: theta = sum v u / sum v^2 với v = a - e, u = y - m, m(X) = E[Y|X] (xem _common.residuals).
Khi tau(X) không đồng nhất, theta nhắm E[e(1-e) tau] / E[e(1-e)] = ATO, không phải ATE (tau hằng thì hai đích trùng nhau).
Không chia cho e nên không dùng w (winsorize), giống ow.
"""

from ._common import residuals, se_from_if


def estimate_plr(a, y, X, nu, w=None):
    v, u = residuals(a, y, nu)
    theta = float(v @ u / (v @ v))
    return theta, se_from_if(v * (u - theta * v) / (v @ v / len(y)))
