"""ols.py - Hệ số của A trong Y ~ X + A (X đã có cột chặn), một hệ số chung cho X ở hai nhóm. SE HC1."""

import numpy as np

from ._common import check_rank


def estimate(a, y, X, nu=None, w=None):
    Z = np.column_stack([X, a])
    check_rank(Z)
    beta = np.linalg.lstsq(Z, y, rcond=None)[0]
    r = y - Z @ beta
    bread = np.linalg.inv(Z.T @ Z)
    cov = bread @ ((Z * (r ** 2)[:, None]).T @ Z) @ bread * len(y) / (len(y) - Z.shape[1])
    return float(beta[-1]), float(np.sqrt(cov[-1, -1]))
