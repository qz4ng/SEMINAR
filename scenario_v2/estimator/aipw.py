"""aipw.py - Augmented IPW (doubly robust): mean(psi), SE = sd(psi)/sqrt(n)."""

from ._common import check_ps, need, se_from_if


def estimate(a, y, X, nu, w=None):
    need(nu, "e")
    need(nu, "mu")
    e, m0, m1 = nu["e"], nu["mu0"], nu["mu1"]
    if w is None:
        check_ps(e)
        r1, r0 = a / e, (1 - a) / (1 - e)
    else:
        r1, r0 = a * w, (1 - a) * w
    psi = m1 - m0 + r1 * (y - m1) - r0 * (y - m0)
    return float(psi.mean()), se_from_if(psi)
