"""
comparison.py - So sánh phương pháp ước lượng x learner, từ dễ đến khó (đặc tả: notebook/SO_SANH_Y_TUONG.md).

    X1..Xp ~ Uniform(-1, 1) độc lập; bốn thành phần T1..T4 dựng từ X1..X4 theo shape:
        linear         X1,           X2,        X3,           X4
        v              X1,           X2,        2|X3| - 1,    2|X4| - 1
        interaction    X1 sign(X2),  2|X2| - 1, X3 sign(X4),  2|X4| - 1
    logit e(X) = kappa (T1 + T2 + T3 + T4),   A ~ Bernoulli(e)
    mu0(X) = T1 + T2 + T3 + T4,   tau(X) = 1 + delta T1,   Y = mu0 + tau A + eps,   eps ~ N(0, sigma^2)

Ở cả ba shape, T1..T4 độc lập và cùng phân phối Uniform(-1, 1), nên với cùng kappa, sigma, delta thì phân phối của
(e, mu0, Y) y hệt nhau; chỉ khác quan hệ của chúng với X. ATE = ATO = 1 ở mọi kịch bản.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .base import sigmoid

GROUP = "comparison"
ATE = ATO = 1.0        # đích chung của mọi estimator, kể cả DML-PLR

# Thêm kịch bản bằng cách thêm dòng; tham số không ghi lấy từ DEFAULT
DEFAULT = dict(p=4, kappa=0.5, sigma=1.0, delta=0.0)
SCENARIOS = {
    "S1": dict(DEFAULT, shape="linear", label="tuyến tính"),
    "S2": dict(DEFAULT, shape="v", label="phi tuyến (chữ V)"),
    "S3": dict(DEFAULT, shape="interaction", label="tương tác (đổi chiều)"),
    "S4": dict(DEFAULT, shape="v", p=20, label="phi tuyến + 16 biến thừa"),
    "S4L": dict(DEFAULT, shape="linear", p=100, label="tuyến tính + 96 biến thừa"),
    "S5": dict(DEFAULT, shape="v", sigma=2.0, label="phi tuyến + nhiễu lớn"),
    "S6": dict(DEFAULT, shape="v", kappa=1.0, label="phi tuyến + overlap kém"),
    "S7": dict(DEFAULT, shape="v", delta=1.0, label="phi tuyến + hiệu ứng không đồng nhất"),
    "S4b": dict(DEFAULT, shape="v", p=12, label="phi tuyến + 8 biến thừa"),          # S4 quá khó: lùi về giữa S2 và S4
    "S8": dict(DEFAULT, shape="v", p=12, kappa=1.0, label="phi tuyến + 8 biến thừa + overlap kém"),
}


def terms(shape: str, x: np.ndarray) -> np.ndarray:
    """Ma trận (n, 4) gồm T1..T4, tính từ 4 cột đầu của x."""
    x1, x2, x3, x4 = x[:, 0], x[:, 1], x[:, 2], x[:, 3]
    v2, v3, v4 = 2 * np.abs(x2) - 1, 2 * np.abs(x3) - 1, 2 * np.abs(x4) - 1
    return np.column_stack({"linear": (x1, x2, x3, x4),
                            "v": (x1, x2, v3, v4),
                            "interaction": (x1 * np.sign(x2), v2, x3 * np.sign(x4), v4)}[shape])


def generate(scenario: str, n: int, seed) -> pd.DataFrame:
    s = SCENARIOS[scenario]
    rng = np.random.default_rng(seed)
    x = rng.uniform(-1, 1, (n, s["p"]))
    t = terms(s["shape"], x)
    mu0, tau = t.sum(1), ATE + s["delta"] * t[:, 0]
    e = sigmoid(s["kappa"] * mu0)
    a = rng.binomial(1, e)
    eps = rng.normal(0, s["sigma"], n)
    return pd.DataFrame({**{f"X{j + 1}": x[:, j] for j in range(s["p"])}, "A": a, "Y": mu0 + tau * a + eps,
                         "e": e, "mu0": mu0, "tau": tau, "Y0": mu0 + eps, "Y1": mu0 + tau + eps})


def truth(scenario: str) -> float:
    return ATE


def se_reference(scenario: str, n: int) -> float:
    """sqrt(V/n), V = sigma^2 [2 + 2 (sinh kappa / kappa)^4] + delta^2 / 3: cận phương sai khi không giả định dạng hàm."""
    s = SCENARIOS[scenario]
    v = s["sigma"] ** 2 * (2 + 2 * (np.sinh(s["kappa"]) / s["kappa"]) ** 4) + s["delta"] ** 2 / 3
    return float(np.sqrt(v / n))


def analyses(scenario: str) -> dict:
    return {"X": [f"X{j + 1}" for j in range(SCENARIOS[scenario]["p"])]}


def design(df: pd.DataFrame, scenario: str, analysis: str = "X") -> np.ndarray:
    """Cột chặn và X gốc; không learner nào được cho biết T."""
    return np.column_stack([np.ones(len(df)), covariates(df, scenario, analysis).to_numpy(float)])


def covariates(df: pd.DataFrame, scenario: str, analysis: str = "X") -> pd.DataFrame:
    return df[analyses(scenario)[analysis]]


def list_scenarios() -> pd.DataFrame:
    return pd.DataFrame(SCENARIOS).T.rename_axis("kịch bản")[["label", "shape", "p", "kappa", "sigma", "delta"]]
