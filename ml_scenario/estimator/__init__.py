"""
estimator - Công thức ước lượng; không fit learner (riêng causal_forest, bcf tự fit rừng cho tau(X)).
Mọi hàm có chữ ký estimate(a, y, X, nu, w) -> (est, se):
    a, y   numpy 0/1 và outcome;  X  ma trận thiết kế CÓ cột chặn (OLS; hiệu chỉnh SE khi nuisance là glm)
    nu     dict từ learners.fit_nuisance: e, mu0, mu1, status, parametric, seed (causal_forest, bcf)
    w      trọng số đã cân bằng lại (balance winsorize) hoặc None
Lỗi fit -> raise FitFailure("lý do"); estimate_all bắt lỗi và ghi vào status.
"""

from __future__ import annotations

import numpy as np

from . import aipw, bcf, causal_forest, dml, iptw, matching, naive, ols, ow, ra, tmle
from ._common import FitFailure

try:
    from statsmodels.tools.sm_exceptions import PerfectSeparationError
except ImportError:  # statsmodels bản mới có thể bỏ lớp này
    PerfectSeparationError = FitFailure

ESTIMATORS = {
    "naive": naive.estimate, "ols": ols.estimate, "ra": ra.estimate,
    "iptw": iptw.estimate, "iptw_ht": iptw.estimate_ht, "iptw_plugin": iptw.estimate_plugin, "aipw": aipw.estimate,
    "ow": ow.estimate, "matching": matching.estimate,
    "tmle": tmle.estimate, "dml_plr": dml.estimate_plr, "causal_forest": causal_forest.estimate, "bcf": bcf.estimate,
}
NEEDS = {"naive": (), "ols": (), "ra": ("mu",), "iptw": ("e",), "iptw_ht": ("e",), "iptw_plugin": ("e",), "aipw": ("e", "mu"),
         "ow": ("e",), "matching": ("e",), "tmle": ("e", "mu"), "dml_plr": ("e", "mu"), "causal_forest": ("e", "mu"),
         "bcf": ("e",)}
ESTIMAND = {m: ("ATO" if m in ("ow", "dml_plr") else "ATE") for m in ESTIMATORS}
FAILURES = (ValueError, RuntimeError, ZeroDivisionError, np.linalg.LinAlgError, PerfectSeparationError)


def needs(methods) -> tuple:
    """Các nuisance mà nhóm estimator cần: tập con của ("e", "mu")."""
    return tuple(k for k in ("e", "mu") if any(k in NEEDS[m] for m in methods))


def estimate_all(a, y, X, nu: dict, methods, b: dict | None = None) -> list:
    """
    Chạy các estimator trên một rep. b là kết quả balance.apply (None = không cân bằng lại):
    e thay bằng b["e"], trọng số b["w"], và chỉ giữ các dòng b["keep"] (trim).
    Hiệu chỉnh SE theo nuisance tham số chỉ đúng khi nuisance fit trên đúng mẫu và e không bị sửa,
    nên mọi method cân bằng khác "none" dùng SE plug-in. RA không dùng e nên chỉ mất SE (NaN) khi có dòng bị bỏ (trim).
    Trả list dict {estimator, est, se, status, estimand}.
    """
    nu, w = dict(nu), None
    ra_parametric = nu.get("parametric") and (b is None or b["keep"] is None)
    if b is not None:
        nu["e"], w = b["e"], b["w"]
        if b["method"] != "none":
            nu["parametric"] = False
        keep = b["keep"]
        if keep is not None:
            a, y, X = a[keep], y[keep], X[keep]
            nu.update({k: nu[k][keep] for k in ("e", "mu0", "mu1") if nu.get(k) is not None})
            w = None if w is None else w[keep]
    small = min((a == 1).sum(), (a == 0).sum()) < 2
    rows = []
    for m in methods:
        try:
            if small:
                raise FitFailure("treatment_group_too_small")
            with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
                est, se = ESTIMATORS[m](a, y, X, {**nu, "parametric": ra_parametric} if m == "ra" else nu, w)
            if not np.isfinite(est) or np.isinf(se) or se < 0:
                raise FitFailure("nonfinite_estimate_or_se")
            status = "ok"
        except FAILURES as exc:
            est, se, status = np.nan, np.nan, str(exc) or type(exc).__name__
        rows.append({"estimator": m, "est": est, "se": se, "status": status, "estimand": ESTIMAND[m]})
    return rows