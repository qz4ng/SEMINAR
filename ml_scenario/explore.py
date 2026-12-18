"""
explore.py - Tính toán cho các hình "nhìn dữ liệu" và "mẫu lớn" trong notebook (không phải vòng Monte Carlo).

one_sample    một mẫu (trùng rep 0 trong data/): ê theo từng analysis, bảng balance trước/sau IPW
              (kể cả biến bị bỏ), ước lượng + SE của từng estimator, truth theo estimand.
large_sample  ước lượng trên một mẫu rất lớn (luồng seed 2): xấp xỉ giới hạn khi n -> vô cùng,
              dùng làm "bias tiệm cận" (role) hay "giới hạn OLS" (variable).
diagnostics_mc  trung bình chẩn đoán overlap/balance (ê glm, không gán lại trọng số) qua R rep cho mỗi kịch bản,
              kể cả |SMD| từng biến: vẽ overlap theo tham số quét mà không cần chạy estimator.
fwl           ba thành phần FWL của OLS trên một mẫu: sigma_res, SD(Ã) và SD(tau_hat)*sqrt(n) = sigma_res / SD(Ã).
ols_weight    trọng số ngầm OLS đặt lên tau(X): w = e (1 - L), L là chiếu tuyến tính của e lên X.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import balance, config, metrics
from .estimator import estimate_all, needs
from .learners import fit_nuisance

N_LARGE = 200_000


def _need(estimators):
    return tuple(dict.fromkeys(("e",) + needs(estimators)))


def one_sample(sim, scenario: str, n: int, estimators=("naive", "ols", "iptw", "aipw"), rep: int = 0,
               learner: str = "glm", df: pd.DataFrame | None = None) -> dict:
    """
    Trả dict: df, a, e {analysis: ê hoặc None}, balance {analysis: bảng balance_table (cột kind, smd_before,
    smd_after, ...) kèm cột in_model}, estimates (DataFrame analysis, estimator, est, se, status, estimand, truth).
    """
    if df is None:
        df = sim.generate(scenario, n, config.seed_for(sim.GROUP, scenario, n, rep))
    a, y = df["A"].to_numpy(), df["Y"].to_numpy(float)
    out = {"df": df, "a": a, "e": {}, "balance": {}, "estimates": None}
    rows = []
    for analysis in sim.analyses(scenario):
        X = sim.design(df, scenario, analysis)
        nu = fit_nuisance(X, a, y, learner, seed=config.seed_for(sim.GROUP, scenario, n, rep, 1),
                          need=_need(estimators), truth=df)
        out["e"][analysis] = nu["e"]
        covs = sim.covariates(df, scenario, analysis)
        dropped = sim.omitted(df, scenario, analysis) if hasattr(sim, "omitted") else None
        if dropped is not None and dropped.shape[1]:
            covs = pd.concat([covs, dropped.drop(columns=[c for c in dropped if c in covs])], axis=1)
        w = None
        if nu["e"] is not None and np.all((nu["e"] > 0) & (nu["e"] < 1)):
            w = balance.ipw_weights(a, nu["e"])
        if covs.shape[1]:
            t = balance.balance_table(covs, a, w)
            gone = set() if dropped is None else set(dropped.columns)
            t["in_model"] = [c not in gone for c in t.index]
            out["balance"][analysis] = t
        for r in estimate_all(a, y, X, nu, estimators):
            rows.append({"analysis": analysis, **r,
                         "truth": metrics.true_value(df, r["estimand"], None, sim.truth(scenario))})
    out["estimates"] = pd.DataFrame(rows)
    return out


def large_sample(sim, scenario: str, estimators=("ols", "iptw", "aipw"), n: int = N_LARGE, analyses=None,
                 learner: str = "glm", df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Một mẫu n rất lớn (seed_for(..., rep=0, stream=2)): est, truth (theo estimand), bias cho mỗi analysis x estimator."""
    if df is None:
        df = sim.generate(scenario, n, config.seed_for(sim.GROUP, scenario, n, 0, 2))
    a, y = df["A"].to_numpy(), df["Y"].to_numpy(float)
    rows = []
    for analysis in analyses or sim.analyses(scenario):
        X = sim.design(df, scenario, analysis)
        nu = fit_nuisance(X, a, y, learner, seed=config.seed_for(sim.GROUP, scenario, n, 0, 1),
                          need=_need(estimators), truth=df)
        for r in estimate_all(a, y, X, nu, estimators):
            truth = metrics.true_value(df, r["estimand"], None, sim.truth(scenario))
            rows.append({"scenario": scenario, "analysis": analysis, "estimator": r["estimator"], "est": r["est"],
                         "truth": truth, "bias": r["est"] - truth, "status": r["status"], "n": n})
    return pd.DataFrame(rows)


def diagnostics_mc(sim, scenarios, n: int, R: int, learner: str = "glm") -> pd.DataFrame:
    """
    Mỗi kịch bản một dòng: trung bình qua R rep (cùng seed với Monte Carlo) của balance.diagnostics (balance "none",
    analysis đầu tiên), |SMD| từng biến trước/sau IPW (cột smd_before_<biến>, smd_after_<biến>) và tỉ lệ rep lỗi fit PS.
    """
    # shortcut: chạy tuần tự (vài nghìn lần fit logistic), cần nhanh hơn thì bọc vòng rep bằng joblib như run()
    rows = []
    for s in scenarios:
        an = next(iter(sim.analyses(s)))
        for rep in range(R):
            df = sim.generate(s, n, config.seed_for(sim.GROUP, s, n, rep))
            a = df["A"].to_numpy()
            nu = fit_nuisance(sim.design(df, s, an), a, df["Y"].to_numpy(float), learner,
                              seed=config.seed_for(sim.GROUP, s, n, rep, 1), need=("e",))
            covs = sim.covariates(df, s, an)
            row = {"scenario": s, "ps_failed": float(nu["e"] is None),
                   **balance.diagnostics(a, balance.apply(a, nu["e"], "none"), covs)}
            if nu["e"] is not None and np.all((nu["e"] > 0) & (nu["e"] < 1)):
                t = balance.balance_table(covs, a, balance.ipw_weights(a, nu["e"]))
                for c in t.index:
                    row[f"smd_before_{c}"] = abs(float(t.loc[c, "smd_before"]))
                    row[f"smd_after_{c}"] = abs(float(t.loc[c, "smd_after"]))
                    row[f"vr_after_{c}"] = float(t.loc[c, "vr_after"])
                    row[f"balanced_{c}"] = float(t.loc[c, "balanced_after"])   # trung bình = tỉ lệ rep cân bằng
            rows.append(row)
    return pd.DataFrame(rows).groupby("scenario", sort=False).mean(numeric_only=True).reset_index()


def fwl(X, a, y) -> dict:
    """OLS của y trên [X, a] (X có cột chặn): sigma_res, SD(Ã) (phần dư của a trên X) và SD(tau_hat)*sqrt(n)."""
    Z = np.column_stack([X, a])
    res_y = y - Z @ np.linalg.lstsq(Z, y, rcond=None)[0]
    res_a = a - X @ np.linalg.lstsq(X, a, rcond=None)[0]
    sigma, sd_a = float(res_y.std(ddof=Z.shape[1])), float(res_a.std())
    return {"sigma_res": sigma, "sd_a_res": sd_a, "sd_sqrt_n": sigma / sd_a}


def ols_weight(X, e) -> tuple:
    """(w, L): L = chiếu tuyến tính của e lên X; OLS (hiệu ứng không đồng nhất) nhắm sum w tau / sum w với w = e(1 - L)."""
    L = X @ np.linalg.lstsq(X, e, rcond=None)[0]
    return e * (1 - L), L
