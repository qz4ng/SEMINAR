"""
tmle.py - Targeted maximum likelihood (van der Laan & Rose 2011). Với learner ML, mu đã cross-fit nên là CV-TMLE.

1. Đưa y, mu0, mu1 về [0, 1] theo min, max của y.
2. Với từng nhóm, tìm eps_a để sum r_a (y - mu_a*) = 0, logit mu_a* = logit mu_a + eps_a, r_1 = a/e, r_0 = (1-a)/(1-e)
   (1/e nằm ở trọng số của hồi quy logistic thay vì ở clever covariate: cùng phương trình điểm, ổn định hơn khi e gần biên).
3. est = mean(mu1* - mu0*), SE = sd(psi)/sqrt(n) với psi của AIPW tại mu*.
"""

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, logit

from ._common import need, se_from_if
from .iptw import _weights

BOUND = 1e-4   # giữ mu trong (0, 1) để logit hữu hạn


def _target(s, q, r):
    lq = logit(np.clip(q, BOUND, 1 - BOUND))
    return expit(lq + brentq(lambda eps: r @ (s - expit(lq + eps)), -30, 30))


def estimate(a, y, X, nu, w=None):
    r1, r0 = _weights(a, nu, w)
    need(nu, "mu")
    lo, width = y.min(), np.ptp(y)
    s = (y - lo) / width
    q1, q0 = _target(s, (nu["mu1"] - lo) / width, r1), _target(s, (nu["mu0"] - lo) / width, r0)
    psi = q1 - q0 + r1 * (s - q1) - r0 * (s - q0)
    return float(width * (q1 - q0).mean()), width * se_from_if(psi)
