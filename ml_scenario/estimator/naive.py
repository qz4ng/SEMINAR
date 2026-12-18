"""naive.py - Chênh lệch trung bình hai nhóm, bỏ qua confounding. SE Welch."""

import numpy as np

from ._common import FitFailure


def estimate(a, y, X=None, nu=None, w=None):
    y1, y0 = y[a == 1], y[a == 0]
    if min(len(y1), len(y0)) < 2:
        raise FitFailure("treatment_group_too_small")
    return float(y1.mean() - y0.mean()), float(np.sqrt(y1.var(ddof=1) / len(y1) + y0.var(ddof=1) / len(y0)))
