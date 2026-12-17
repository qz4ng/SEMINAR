"""
baseline.py - Kịch bản mốc: hai confounder chuẩn, mô hình PS và outcome đều đúng dạng.

    X1 ~ N(0,1),  X2 = alpha*X1 + sqrt(1-alpha^2)*N(0,1)   (alpha = 0: độc lập)
    e(X) = sigmoid(0 + 0.5 X1 + 0.5 X2),  A ~ Bernoulli(e)
    m(X) = 1 + 0.5 X1 + 0.5 X2,  tau = 3,  Y = m(X) + tau*A + eps,  eps ~ N(0,1)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import sigmoid

GROUP = "baseline"
TAU = 3.0
GAMMA = (0.0, 0.5, 0.5)
BETA = (1.0, 0.5, 0.5)
COVARIATES = ["X1", "X2"]

# alpha: tương quan giữa X1 và X2 (0 = độc lập). Thêm kịch bản bằng cách thêm dòng.
SCENARIOS = {"baseline": dict(alpha=0.0)}


def generate(scenario: str, n: int, seed) -> pd.DataFrame:
    alpha = SCENARIOS[scenario]["alpha"]
    rng = np.random.default_rng(seed)
    x1 = rng.normal(0, 1, n)
    x2 = alpha * x1 + rng.normal(0, np.sqrt(1 - alpha ** 2), n)
    e = sigmoid(GAMMA[0] + GAMMA[1] * x1 + GAMMA[2] * x2)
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
