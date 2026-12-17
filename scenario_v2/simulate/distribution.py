"""
distribution.py - Nhóm kịch bản phân phối của covariate: hình dạng, vị trí (kỳ vọng), độ phân tán.

DGP chung, chỉ phân phối của X1, X2 (và độ mạnh confounding gamma) thay đổi:
    e(X) = sigmoid(gamma0 + gamma1 X1 + gamma2 X2),  A ~ Bernoulli(e)
    m(X) = 0 + 0.5 X1 + 0.5 X2,  tau = 2,  Y = m(X) + tau*A + eps,  eps ~ N(0,1)
gamma0 hiệu chỉnh trên mẫu tham chiếu để P(A=1) = 0.5:
    shape, dispersion: hiệu chỉnh ở chính kịch bản;
    location: hiệu chỉnh MỘT lần ở X2 ~ N(0,1) rồi giữ nguyên (fix_gamma0). Nếu hiệu chỉnh lại theo mu
              thì gamma0 chỉ trượt -gamma2*mu và mọi kịch bản có cùng phân phối e(X).

Tên kịch bản:
    shape      baseline, outlier, skewed, bimodal, skewed_outlier, skewed_bimodal, outlier_bimodal
    location   location(mu, gamma) -> "loc_mu+2_g0.5"   (X2 ~ N(mu;1))
    dispersion dispersion(v, gamma) -> "disp_v5_g0.5"   (X2 ~ N(0;v), v là phương sai)
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from .base import N_REF, REF_SEED, calibrate_intercept, sigmoid

GROUP = "distribution"
TAU = 2.0
BETA = (0.0, 0.5, 0.5)
COVARIATES = ["X1", "X2"]

# Bộ sinh covariate, mô tả bằng tuple để đặt tên và pickle được
NORMAL = ("normal", 0.0, 1.0)
T2 = ("t", 2.0)                    # Student-t(2): phương sai vô hạn
SKEWED = ("skewed",)               # Exp(1) - 1: lệch phải, trung bình 0, phương sai 1
BIMODAL = ("bimodal", 0.8, 0.6)    # 0.5 N(-0.8; 0.36) + 0.5 N(0.8; 0.36): trung bình 0, phương sai 1


def _draw(spec, rng: np.random.Generator, n: int) -> np.ndarray:
    kind = spec[0]
    if kind == "normal":
        return rng.normal(spec[1], np.sqrt(spec[2]), n)
    if kind == "t":
        return rng.standard_t(spec[1], n)
    if kind == "skewed":
        return rng.exponential(1.0, n) - 1.0
    if kind == "bimodal":
        centers = np.where(rng.integers(0, 2, n) == 0, -spec[1], spec[1])
        return rng.normal(centers, spec[2])
    raise ValueError(f"Bộ sinh không hỗ trợ: {spec}")


def _scn(x1, x2, label, gamma=0.5, fix_gamma0=False, **extra):
    return dict(x1=x1, x2=x2, label=label, gamma=(gamma, gamma), fix_gamma0=fix_gamma0, **extra)


SCENARIOS = {
    "baseline": _scn(NORMAL, NORMAL, "X1~N(0;1), X2~N(0;1)", family="shape"),
    "outlier": _scn(NORMAL, T2, "X1~N(0;1), X2~t(2)", family="shape"),
    "skewed": _scn(NORMAL, SKEWED, "X1~N(0;1), X2~Exp(1)-1", family="shape"),
    "bimodal": _scn(NORMAL, BIMODAL, "X1~N(0;1), X2~Bimodal", family="shape"),
    "skewed_outlier": _scn(SKEWED, T2, "X1~Exp(1)-1, X2~t(2)", family="shape"),
    "skewed_bimodal": _scn(SKEWED, BIMODAL, "X1~Exp(1)-1, X2~Bimodal", family="shape"),
    "outlier_bimodal": _scn(T2, BIMODAL, "X1~t(2), X2~Bimodal", family="shape"),
}
SHAPE = list(SCENARIOS)


def location(mu: float, gamma: float = 0.5) -> str:
    """Đăng ký (nếu chưa có) kịch bản X2 ~ N(mu;1) với gamma1 = gamma2 = gamma và trả về tên."""
    name = f"loc_mu{mu:+g}_g{gamma:g}"
    SCENARIOS.setdefault(name, _scn(NORMAL, ("normal", float(mu), 1.0), f"X1~N(0;1), X2~N({mu:g};1), γ={gamma:g}",
                                    gamma, fix_gamma0=True, family="location", mu=float(mu)))
    return name


def dispersion(v: float, gamma: float = 0.5) -> str:
    """Đăng ký (nếu chưa có) kịch bản X2 ~ N(0;v) (v là phương sai) và trả về tên."""
    name = f"disp_v{v:g}_g{gamma:g}"
    SCENARIOS.setdefault(name, _scn(NORMAL, ("normal", 0.0, float(v)), f"X1~N(0;1), X2~N(0;{v:g}), γ={gamma:g}",
                                    gamma, family="dispersion", var=float(v)))
    return name


LOCATION = [location(mu) for mu in (0, 1, -1, 2, -2, 7)]
DISPERSION = [dispersion(v) for v in (1, 0.5, 2, 5, 10)]


def _get(scenario: str) -> dict:
    """Tham số của kịch bản; tên loc_/disp_ chưa đăng ký (ví dụ trong tiến trình con) được dựng lại từ tên."""
    if scenario not in SCENARIOS:
        head, g = scenario.rsplit("_g", 1)
        if head.startswith("loc_mu"):
            location(float(head[6:]), float(g))
        elif head.startswith("disp_v"):
            dispersion(float(head[6:]), float(g))
        else:
            raise KeyError(f"Kịch bản '{scenario}' không tồn tại.")
    return SCENARIOS[scenario]


@lru_cache(maxsize=None)
def gamma0(scenario: str) -> float:
    """Hệ số chặn để P(A=1) = 0.5 trên mẫu tham chiếu (location: tính ở X2 ~ N(0;1))."""
    s = _get(scenario)
    x2 = NORMAL if s["fix_gamma0"] else s["x2"]
    ref = np.random.default_rng(REF_SEED)
    lin = s["gamma"][0] * _draw(s["x1"], ref, N_REF) + s["gamma"][1] * _draw(x2, ref, N_REF)
    return calibrate_intercept(lin, 0.5)


def generate(scenario: str, n: int, seed) -> pd.DataFrame:
    s = _get(scenario)
    rng = np.random.default_rng(seed)
    x1, x2 = _draw(s["x1"], rng, n), _draw(s["x2"], rng, n)
    e = sigmoid(gamma0(scenario) + s["gamma"][0] * x1 + s["gamma"][1] * x2)
    a = rng.binomial(1, e)
    mu0 = BETA[0] + BETA[1] * x1 + BETA[2] * x2
    eps = rng.normal(0, 1, n)
    tau = np.full(n, TAU)
    return pd.DataFrame({"X1": x1, "X2": x2, "A": a, "Y": mu0 + tau * a + eps,
                         "e": e, "mu0": mu0, "tau": tau, "Y0": mu0 + eps, "Y1": mu0 + tau + eps})


def truth(scenario: str) -> float:
    return TAU


def analyses(scenario: str) -> dict:
    return {"X1+X2": COVARIATES}


def design(df: pd.DataFrame, scenario: str, analysis: str) -> np.ndarray:
    cols = analyses(scenario)[analysis]
    return np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in cols])


def covariates(df: pd.DataFrame, scenario: str, analysis: str) -> pd.DataFrame:
    return df[analyses(scenario)[analysis]]


def list_scenarios(names=None) -> pd.DataFrame:
    names = list(SCENARIOS) if names is None else names
    return pd.DataFrame([{"kịch bản": k, "mô tả": SCENARIOS[k]["label"], "gamma0": gamma0(k)} for k in names])
