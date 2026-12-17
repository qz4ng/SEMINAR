"""
check.py - Kiểm tra cân bằng và overlap.
    smd, variance_ratio, balance_table     SMD (mẫu số trước gán trọng số), VR có trọng số
    ess                                    cỡ mẫu hiệu dụng Kish
    diagnostics                            tóm tắt một rep sau balance.apply (ghi vào raw)
    role_diagnostics                       những gì dữ liệu "nhìn thấy" về mỗi biến (nhóm role)
Tiêu chí mặc định: |SMD| < 0.1 và 0.5 <= VR <= 2. SMD chỉ kiểm tra biến có trong dữ liệu; với biến hậu can thiệp
(mediator, collider) "cân bằng" không có ý nghĩa nhân quả.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .methods import ipw_weights


def _is_binary(x) -> bool:
    return bool(np.isin(x, (0.0, 1.0)).all())


def _wmean_var(x, w):
    s1, s2 = w.sum(), (w ** 2).sum()
    m = (w * x).sum() / s1
    d = s1 - s2 / s1
    return m, ((w * (x - m) ** 2).sum() / d if d > 0 else np.nan)


def smd(x, a, w=None) -> float:
    """
    (mean1_w - mean0_w) / mẫu số. Mẫu số tính trước khi gán trọng số để so sánh được trước/sau:
    biến nhị phân dùng sqrt((p1(1-p1) + p0(1-p0))/2) theo tỉ lệ từng nhóm, biến liên tục dùng sqrt((v1 + v0)/2).
    """
    x, a = np.asarray(x, float), np.asarray(a)
    if min((a == 1).sum(), (a == 0).sum()) < 2:
        return np.nan   # một nhóm rỗng hoặc chỉ 1 quan sát (overlap cực kém, n nhỏ): SMD không xác định
    w = np.ones(len(x)) if w is None else np.asarray(w, float)
    m1 = np.average(x[a == 1], weights=w[a == 1])
    m0 = np.average(x[a == 0], weights=w[a == 0])
    if _is_binary(x):
        p1, p0 = x[a == 1].mean(), x[a == 0].mean()
        denom = np.sqrt((p1 * (1 - p1) + p0 * (1 - p0)) / 2)
    else:
        denom = np.sqrt((x[a == 1].var(ddof=1) + x[a == 0].var(ddof=1)) / 2)
    if denom > 0:
        return float((m1 - m0) / denom)
    return 0.0 if m1 == m0 else float(np.inf)


def variance_ratio(x, a, w=None) -> float:
    """Var(treated) / Var(control) có trọng số; NaN với biến nhị phân."""
    x = np.asarray(x, float)
    if _is_binary(x):
        return np.nan
    w = np.ones(len(x)) if w is None else np.asarray(w, float)
    v1, v0 = _wmean_var(x[a == 1], w[a == 1])[1], _wmean_var(x[a == 0], w[a == 0])[1]
    return float(v1 / v0) if v0 > 0 else np.nan


def balance_table(covs: pd.DataFrame, a, w=None, smd_threshold: float = 0.1, vr_bounds=(0.5, 2.0)) -> pd.DataFrame:
    """Từng cột: smd/vr trước và (nếu có w) sau gán trọng số, cùng cờ balanced."""
    rows = {}
    for c in covs:
        x = covs[c].to_numpy(float)
        row = {"kind": "binary" if _is_binary(x) else "continuous",
               "smd_before": smd(x, a), "vr_before": variance_ratio(x, a)}
        if w is not None:
            sa, va = smd(x, a, w), variance_ratio(x, a, w)
            row.update(smd_after=sa, vr_after=va,
                       balanced_after=bool(abs(sa) < smd_threshold and (np.isnan(va) or vr_bounds[0] <= va <= vr_bounds[1])))
        rows[c] = row
    return pd.DataFrame(rows).T


def ess(w) -> float:
    """Cỡ mẫu hiệu dụng Kish: (sum w)^2 / sum w^2."""
    w = np.asarray(w, float)
    return float(w.sum() ** 2 / (w @ w))


E_CUT = 0.05   # ngưỡng 'ê cực đoan' của e_outside và vùng tô xám trong plots.ps_overlap


def _max_abs_smd(covs, a, w=None) -> float:
    if covs is None or covs.shape[1] == 0:
        return np.nan
    v = np.abs([smd(covs[c].to_numpy(float), a, w) for c in covs])
    return float(np.nanmax(v)) if (~np.isnan(v)).any() else np.nan


def diagnostics(a, b: dict, covs: pd.DataFrame, omitted: pd.DataFrame | None = None) -> dict:
    """
    Chẩn đoán một rep sau balance.apply (b): tỉ lệ treated, e min/max, trọng số lớn nhất, ESS/n (n gốc),
    tỉ lệ bị trim, tỉ lệ ê (sau balance, toàn mẫu) ngoài [0.05, 0.95], max |SMD| trước và sau gán trọng số,
    max |SMD| sau gán trọng số của biến bị bỏ (omitted).
    """
    out = {"treated_rate": float(a.mean()), "max_abs_smd_before": _max_abs_smd(covs, a),
           "e_min": np.nan, "e_max": np.nan, "e_outside": np.nan, "max_weight": np.nan, "ess_ratio": np.nan,
           "trim_drop": 0.0,
           "max_abs_smd_after": np.nan, "omitted_smd_after": np.nan}
    if b["e"] is None:
        return out
    out["e_outside"] = float(np.mean((b["e"] < E_CUT) | (b["e"] > 1 - E_CUT)))
    k = np.ones(len(a), bool) if b["keep"] is None else b["keep"]
    ak, ek = a[k], b["e"][k]
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        w = ipw_weights(ak, ek) if b["w"] is None else b["w"][k]
        out.update(e_min=float(ek.min()) if k.any() else np.nan, e_max=float(ek.max()) if k.any() else np.nan,
                   trim_drop=float(1 - k.mean()))
        if min((ak == 1).sum(), (ak == 0).sum()) < 2 or not np.all(np.isfinite(w)):
            return out
        out.update(max_weight=float(w.max()), ess_ratio=ess(w) / len(a),
                   max_abs_smd_after=_max_abs_smd(covs[k], ak, w),
                   omitted_smd_after=_max_abs_smd(None if omitted is None else omitted[k], ak, w))
    return out


def role_diagnostics(df: pd.DataFrame, covariates) -> pd.DataFrame:
    """
    Dấu vân tay của từng biến trong dữ liệu: smd_A (liên quan A?), corr_XY_A (liên quan Y sau khi loại A?).
    Confounder, mediator và collider hậu can thiệp có thể cho cùng dấu vân tay nên KHÔNG phân biệt được bằng dữ liệu.
    """
    a = df["A"].to_numpy(float)
    y = df["Y"].to_numpy(float)
    Z = np.column_stack([np.ones(len(a)), a])
    ry = y - Z @ np.linalg.lstsq(Z, y, rcond=None)[0]
    rows = {}
    for c in covariates:
        x = df[c].to_numpy(float)
        rx = x - Z @ np.linalg.lstsq(Z, x, rcond=None)[0]
        rows[c] = {"smd_A": smd(x, a), "corr_XY_A": float(np.corrcoef(rx, ry)[0, 1]),
                   "corr_XA": float(np.corrcoef(x, a)[0, 1])}
    t = pd.DataFrame(rows).T
    t["liên quan A?"] = np.where(t["smd_A"].abs() > 0.1, "có", "không")
    t["liên quan Y|A?"] = np.where(t["corr_XY_A"].abs() > 0.1, "có", "không")
    return t
