"""
matching.py - 1-NN matching theo logit(e), có hoàn lại, hai chiều (ATE), caliper = 0.2 * SD(logit e).
Quan sát không có đối sánh trong caliper bị loại. Chưa có SE: trả NaN, báo cáo cần ghi rõ.
"""

import numpy as np

from ._common import FitFailure, check_ps, need


def estimate(a, y, X, nu, w=None, caliper: float = 0.2):
    need(nu, "e")
    e = nu["e"]
    check_ps(e)
    lg = np.log(e / (1 - e))
    cal = caliper * lg.std()
    idx1, idx0 = np.where(a == 1)[0], np.where(a == 0)[0]
    if min(len(idx1), len(idx0)) < 2:
        raise FitFailure("treatment_group_too_small")
    effects, kept = np.full(len(y), np.nan), np.zeros(len(y), bool)
    for src, pool in ((idx1, idx0), (idx0, idx1)):
        order = pool[np.argsort(lg[pool])]
        pl = lg[order]
        pos = np.clip(np.searchsorted(pl, lg[src]), 1, len(pl) - 1)
        left, right = pos - 1, pos
        pick = np.where(np.abs(pl[left] - lg[src]) <= np.abs(pl[right] - lg[src]), left, right)
        ok = np.abs(pl[pick] - lg[src]) <= cal
        ycf = y[order[pick]]
        eff = np.where(a[src] == 1, y[src] - ycf, ycf - y[src])
        effects[src[ok]] = eff[ok]
        kept[src[ok]] = True
    if not kept.any():
        raise FitFailure("no_match_within_caliper")
    return float(np.nanmean(effects)), np.nan
