"""
methods.py - Cân bằng lại sau khi có e_hat. apply(a, e, method) -> {method, e, w, keep}:
    none       giữ nguyên                                   đích ATE
    trim       bỏ quan sát có e ngoài [alpha, 1 - alpha]     đích đổi: ATE trên vùng overlap
    clip_ps    ép e về [alpha, 1 - alpha], giữ mọi quan sát  đích ATE (thêm bias đổi lấy phương sai)
    winsorize  cắt trọng số IPW ở phân vị q                  đích ATE
w = None nghĩa là estimator tự tính trọng số từ e; keep = None nghĩa là giữ mọi quan sát.
Ngưỡng có thể ghi ngay trong tên để so nhiều mức trong cùng một PLAN: "trim:0.01" (alpha), "winsorize:0.95" (q).
Không có stabilize (Hájek bất biến khi nhân trọng số từng nhóm với hằng số) và overlap weighting
(đã là estimator "ow").
"""

from __future__ import annotations

import numpy as np

METHODS = ("none", "trim", "clip_ps", "winsorize")


def ipw_weights(a, e):
    """Trọng số IPW cho ATE: 1/e với treated, 1/(1-e) với control."""
    return a / e + (1 - a) / (1 - e)


def apply(a, e, method: str = "none", alpha: float = 0.05, q: float = 0.99) -> dict:
    out = {"method": method, "e": e, "w": None, "keep": None}
    method, _, arg = method.partition(":")
    if arg:
        alpha = q = float(arg)
    if e is None or method == "none":
        return out
    if method == "trim":
        out["keep"] = (e >= alpha) & (e <= 1 - alpha)
    elif method == "clip_ps":
        out["e"] = np.clip(e, alpha, 1 - alpha)
    elif method == "winsorize":
        with np.errstate(divide="ignore"):
            w = ipw_weights(a, e)
        out["w"] = np.minimum(w, np.quantile(w, q))
    else:
        raise ValueError(f"Method cân bằng không có: {method}. Chọn: {METHODS}")
    return out
