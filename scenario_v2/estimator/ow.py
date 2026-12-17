"""ow.py - Overlap weighting: Hájek với w1 = 1 - e, w0 = e. Đích là ATO, không phải ATE. SE IF plug-in."""

import numpy as np

from ._common import FitFailure, hajek, need, se_from_if


def estimate(a, y, X, nu, w=None):
    need(nu, "e")
    e = nu["e"]
    if not np.all(np.isfinite(e)):
        raise FitFailure("ps_not_finite")
    est, psi, _, _ = hajek(y, a * (1 - e), (1 - a) * e)
    return est, se_from_if(psi)
