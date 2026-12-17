"""
iptw.py - Inverse probability of treatment weighting.

estimate     Hájek (trọng số chuẩn hóa). SE từ IF; khi e từ logit tham số (glm, không cân bằng lại) IF được
             hiệu chỉnh cho việc ước lượng PS (bản của variable_scenario), ngược lại dùng IF plug-in.
estimate_ht  Horvitz-Thompson (không chuẩn hóa), SE IF plug-in.
estimate_plugin  Hájek như estimate nhưng luôn dùng SE plug-in (coi PS là đã biết), để so với SE hiệu chỉnh.
w (nếu có) là trọng số đã cân bằng lại (winsorize) thay cho 1/e, 1/(1-e).
"""

import numpy as np

from ._common import check_ps, hajek, need, se_from_if


def _weights(a, nu, w):
    need(nu, "e")
    if w is not None:
        return a * w, (1 - a) * w
    check_ps(nu["e"])
    return a / nu["e"], (1 - a) / (1 - nu["e"])


def estimate(a, y, X, nu, w=None):
    w1, w0 = _weights(a, nu, w)
    est, psi, m1, m0 = hajek(y, w1, w0)
    if nu.get("parametric") and w is None:
        e, n = nu["e"], len(y)
        a1 = X.T @ (-w1 * (y - m1) * (1 - e)) / n / w1.mean()
        a0 = X.T @ (w0 * (y - m0) * e) / n / w0.mean()
        information = (X * (e * (1 - e))[:, None]).T @ X / n
        psi = psi + (X * (a - e)[:, None]) @ np.linalg.solve(information, a1 - a0)
    return est, se_from_if(psi)


def estimate_plugin(a, y, X, nu, w=None):
    return estimate(a, y, X, {**nu, "parametric": False}, w)


def estimate_ht(a, y, X, nu, w=None):
    w1, w0 = _weights(a, nu, w)
    psi = w1 * y - w0 * y
    return float(psi.mean()), se_from_if(psi)
