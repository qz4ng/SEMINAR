"""
metrics.py - Đích ước lượng theo từng dòng và tóm tắt Monte Carlo.

true_value   truth đúng với estimand của estimator sau balance:
             ATE không trim -> ATE tổng thể (sim.truth); trim -> mean(tau) trên các quan sát được giữ (từng rep);
             ATO -> sum e(1-e) tau / sum e(1-e) với e thật (từng rep, trên các quan sát được giữ); nếu kịch bản cho biết
             ATO tổng thể (ato) và không trim thì dùng giá trị đó.
nuisance_quality  sai số của ê, mu_hat so với sự thật, và log-loss, R^2, độ trải của hiệu ứng đo được trên dữ liệu.
summarize    bias, MC-SE, SD thực nghiệm, SE trung bình, SE/SD, RMSE, coverage (+ MC-SE), độ rộng CI, tỉ lệ lỗi,
             cùng trung bình các cột chẩn đoán. Dòng hợp lệ: status ok và est hữu hạn; coverage/SE chỉ trên dòng có SE.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

KEYS = ["scenario", "n", "analysis", "learner", "balance", "estimator"]
DIAG = ["treated_rate", "e_min", "e_max", "e_outside", "max_weight", "ess_ratio", "trim_drop",
        "max_abs_smd_before", "max_abs_smd_after", "omitted_smd_after", "min_cell_count", "empty_cell",
        "rmse_e", "rmse_mu", "loss_e", "r2_y", "sd_cate", "clipped", "sec"]


def true_value(df: pd.DataFrame, estimand: str, b: dict | None, ate: float, ato: float | None = None) -> float:
    keep = None if b is None else b["keep"]
    if estimand == "ATE":
        return ate if keep is None else float(df["tau"].to_numpy()[keep].mean())
    if estimand == "ATO":
        if ato is not None and keep is None:
            return ato
        k = slice(None) if keep is None else keep
        e, tau = df["e"].to_numpy()[k], df["tau"].to_numpy()[k]
        w = e * (1 - e)
        return float(w @ tau / w.sum())
    raise ValueError(f"Estimand không hỗ trợ: {estimand}")


def nuisance_quality(df: pd.DataFrame, nu: dict) -> dict:
    """
    Chất lượng nuisance của một rep (NaN nếu nuisance đó fit lỗi).
    rmse_e, rmse_mu   so với e, mu0, mu1 thật (rmse_mu gộp hai nhóm): chỉ mô phỏng mới tính được
    loss_e, r2_y      log-loss của ê trên A; R^2 của mu_hat_A(X) trên Y trong từng nhóm: tính được trên dữ liệu thật
    sd_cate           SD của mu1_hat(X) - mu0_hat(X): hiệu ứng khác nhau bao nhiêu giữa các cá thể, cũng tính được trên dữ liệu thật
    """
    a, y = df["A"].to_numpy(), df["Y"].to_numpy(float)
    out = dict.fromkeys(("rmse_e", "rmse_mu", "loss_e", "r2_y", "sd_cate"), np.nan)
    if nu.get("e") is not None:
        e = nu["e"]
        out["rmse_e"] = float(np.sqrt(np.mean((e - df["e"].to_numpy()) ** 2)))
        with np.errstate(divide="ignore"):
            out["loss_e"] = float(-np.mean(np.log(np.where(a == 1, e, 1 - e))))
    if nu.get("mu0") is not None:
        m0, m1 = df["mu0"].to_numpy(), (df["mu0"] + df["tau"]).to_numpy()
        out["rmse_mu"] = float(np.sqrt(np.mean(np.r_[nu["mu0"] - m0, nu["mu1"] - m1] ** 2)))
        out["sd_cate"] = float(np.std(nu["mu1"] - nu["mu0"]))
        mean = np.where(a == 1, y[a == 1].mean(), y[a == 0].mean())
        out["r2_y"] = float(1 - np.sum((y - np.where(a == 1, nu["mu1"], nu["mu0"])) ** 2) / np.sum((y - mean) ** 2))
    return out


def summarize(raw: pd.DataFrame, by=None) -> pd.DataFrame:
    by = [c for c in (by or KEYS) if c in raw]
    out = []
    for key, g in raw.groupby(by, sort=False, dropna=False):
        ok = g["status"].eq("ok") & np.isfinite(g["est"])
        est, se, truth = (g.loc[ok, c].to_numpy(float) for c in ("est", "se", "truth"))
        err, k = est - truth, len(est)
        has_se = np.isfinite(se)
        sd = est.std(ddof=1) if k > 1 else np.nan
        cov = float(np.mean(np.abs(err[has_se]) <= config.Z * se[has_se])) if has_se.any() else np.nan
        mean_se = float(se[has_se].mean()) if has_se.any() else np.nan
        row = dict(zip(by, key if isinstance(key, tuple) else (key,)))
        row.update(
            R=len(g), valid_reps=int(k), failure_rate=float(1 - ok.mean()),
            truth=float(truth.mean()) if k else np.nan,
            bias=float(err.mean()) if k else np.nan,
            mc_se_bias=float(err.std(ddof=1) / np.sqrt(k)) if k > 1 else np.nan,
            emp_sd=sd, mean_se=mean_se,
            se_sd_ratio=mean_se / sd if sd and sd > 0 else np.nan,
            rmse=float(np.sqrt(np.mean(err ** 2))) if k else np.nan,
            coverage=cov, mc_se_coverage=float(np.sqrt(cov * (1 - cov) / has_se.sum())) if has_se.any() else np.nan,
            mean_ci_width=2 * config.Z * mean_se,
            **{c: float(g[c].mean()) for c in DIAG if c in g},
        )
        out.append(row)
    return pd.DataFrame(out)


def ratio_table(summary: pd.DataFrame, key: str, num, den, metrics=("rmse",)) -> pd.DataFrame:
    """
    metric(num) / metric(den) khi mọi khóa khác giống nhau, ra cột <metric>_ratio.
    Ví dụ RMSE(iptw)/RMSE(ols): key="estimator", num=["iptw", "aipw"], den="ols";
    SD(S3)/SD(S2): key="analysis", num="S3", den="S2", metrics=("emp_sd", "rmse").
    """
    num = [num] if isinstance(num, str) else list(num)
    on = [c for c in KEYS if c in summary and c != key]
    base = summary[summary[key] == den].set_index(on)[list(metrics)].add_suffix("_den")
    out = summary[summary[key].isin(num)].join(base, on=on)
    for m in metrics:
        out[f"{m}_ratio"] = out[m] / out[f"{m}_den"]
    return out[on + [key] + [f"{m}_ratio" for m in metrics]].reset_index(drop=True)


def failure_table(raw: pd.DataFrame, by=None) -> pd.DataFrame:
    """Đếm các mã lỗi (status khác ok) theo nhóm."""
    by = [c for c in (by or KEYS) if c in raw]
    bad = raw[raw["status"] != "ok"]
    return bad.groupby(by + ["status"], sort=False).size().rename("count").reset_index()


def mc_band(p: float, R: int) -> tuple:
    """Dải ±2 MC-SE quanh mức danh nghĩa p (ví dụ coverage 0.95) với R lần lặp."""
    h = 2 * np.sqrt(p * (1 - p) / R)
    return p - h, p + h
