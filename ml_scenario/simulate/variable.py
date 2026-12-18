"""
variable.py - Nhóm kịch bản về BIẾN: kiểu dữ liệu (T*), thêm biến X3 (V*), các DGP bất lợi cho OLS (H*, M*).
Gộp dgp_* của ba notebook variable_scenario thành một DGP có tham số.

DGP chung (X1 ~ N(0,1)):
    X2 liên tục ~ N(0,1)      : g2 = gamma2*X2,           h2 = 0.5*X2
    X2 phân loại (probs, g, h): g2 = s(g)[X2],            h2 = s(h)[X2],  s = standardize_effect (Var đóng góp 0.25)
    X3 (V*)                   : X3 = rho*X1 + sqrt(1-rho²)*N(0,1);  thêm g3*X3 vào logit, b3*X3 vào mu0
    logit e(X) = gamma0 + gamma1*X1 + g2 (+ g3*X3) (+ delta_r*1[X2=2] khi có mức hiếm)
    mu0(X)     = 0.5*X1 + h2 (+ b3*X3) (+ He3(X2) ở M*)
    tau(X)     = 2 | 2 + 0.5*X2 | 2 + (X2²-1)/sqrt(2) | 2 + 2*(1[X2=2] - p2)        (E[tau] = 2 ở mọi kịch bản)
    A ~ Bernoulli(e),  Y = mu0 + tau*A + eps,  eps ~ N(0,1)
gamma0 hiệu chỉnh trên mẫu tham chiếu để P(A=1) = target. Có mức hiếm (T5, H2): hiệu chỉnh thêm delta_r để
E[e | X2 = 2] = e_rare, giữ P(A=1) = target. V0 trùng T0 nên không khai báo riêng: add_variable dùng T0 làm mốc.
Thứ tự rút ngẫu nhiên giữ như notebook cũ: X1, X2, (X3), A, eps.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Dict

import numpy as np
import pandas as pd
from scipy.stats import norm

from .base import N_REF, REF_SEED, calibrate_intercept, sigmoid

GROUP = "variable"
TAU = 2.0
BETA = (0.0, 0.5, 0.5)
KAPPA_M1 = 1.0


def standardize_effect(raw, probs) -> np.ndarray:
    """Tâm hóa theo xác suất tổng thể; Var đóng góp = 0.25 (như 0.5*X với X ~ N(0,1))."""
    raw, p = np.asarray(raw, float), np.asarray(probs, float)
    centered = raw - p @ raw
    return 0.5 * centered / np.sqrt(p @ centered ** 2)


def he3(x):
    """Đa thức Hermite bậc 3 chuẩn hóa: E = 0, Var = 1 khi x ~ N(0,1)."""
    return (x ** 3 - 3 * x) / np.sqrt(6)


def _s(part, label, probs=None, g=None, h=None, rare=None, target=0.5, gamma=(0.5, 0.5), x3=None,
       tau="const", he3=False):
    return dict(part=part, label=label, probs=probs, g=g, h=h, rare=rare, target=target, gamma=gamma,
                x3=x3, tau=tau, he3=he3)


SCENARIOS: Dict[str, dict] = {
    # Phần A - kiểu dữ liệu của X2
    "T0": _s("type", "X2 ~ N(0,1)"),
    "T1": _s("type", "X2 nhị phân (.5, .5)", probs=(.5, .5), g=(0, 1), h=(0, 1)),
    "T2": _s("type", "X2 nhị phân (.9, .1)", probs=(.9, .1), g=(0, 1), h=(0, 1)),
    "T3a": _s("type", "X2 thứ bậc 5 mức, hiệu ứng tuyến tính", probs=(.1, .2, .4, .2, .1),
              g=(0, 1, 2, 3, 4), h=(0, 1, 2, 3, 4)),
    "T3b": _s("type", "X2 thứ bậc 5 mức, hiệu ứng không đơn điệu", probs=(.1, .2, .4, .2, .1),
              g=(0, 1, 1, 0, -1), h=(0, 1, 1, 0, -1)),
    "T4": _s("type", "X2 danh nghĩa 4 mức", probs=(.4, .3, .2, .1), g=(0, 1, -1, .5), h=(0, .5, -.5, 1.5)),
    # T5 cố ý phá quy tắc Var(g) = 0.25: X2 chỉ vào PS qua mức hiếm, E[e | X2=2] = 0.98
    "T5": _s("type", "X2 danh nghĩa 3 mức, overlap kém ở mức hiếm", probs=(.45, .45, .1), h=(-1, 0, 1), rare=.98),
    "T6": _s("type", "X2 ~ N(0,1), phân tích bằng nhóm phân vị"),
    # Phần B - thêm X3: x3 = (g3, b3, rho)
    "V1": _s("add", "X3 confounder", x3=(.5, .5, 0.)),
    "V2": _s("add", "X3 chỉ vào outcome (precision)", x3=(0., .5, 0.)),
    "V3": _s("add", "X3 chỉ vào PS (instrument)", x3=(1., 0., 0.)),
    "V4": _s("add", "X3 nhiễu thuần", x3=(0., 0., 0.)),
    "V5": _s("add", "X3 confounder tương quan X1 (rho = 0.7)", x3=(.5, .5, .7)),
    # Phần D - DGP bất lợi cho OLS
    "H0": _s("ols", "P(A=1) = 0.2", target=.2),
    "H1a": _s("ols", "tau = 2 + 0.5 X2", tau="linear"),
    "H1b": _s("ols", "tau = 2 + 0.5 X2, P(A=1) = 0.2", tau="linear", target=.2),
    "H2": _s("ols", "X2 3 mức, mức hiếm có tau lớn, E[e|hiếm] = 0.9", probs=(.45, .45, .1), h=(-1, 0, 1),
             rare=.9, tau="rare"),
    "H3": _s("ols", "tau = 2 + (X2² - 1)/sqrt(2)", tau="quad"),
    "M1a": _s("ols", "mu0 + He3(X2), gamma = 0.5", he3=True),
    "M1b": _s("ols", "mu0 + He3(X2), gamma = 1.0", he3=True, gamma=(1., 1.)),
    "M1c": _s("ols", "mu0 + He3(X2), gamma = 1.5", he3=True, gamma=(1.5, 1.5)),
}
TYPE = [k for k, v in SCENARIOS.items() if v["part"] == "type"]
ADD = ["T0"] + [k for k, v in SCENARIOS.items() if v["part"] == "add"]       # T0 đóng vai V0
OLS_UNFAVORABLE = ["T0"] + [k for k, v in SCENARIOS.items() if v["part"] == "ols"]

_C = {"X1": "continuous", "X2": "continuous"}
_ANALYSES = {
    "T0": {"continuous": _C},
    "T1": {"binary": {"X1": "continuous", "X2": "integer"}},
    "T2": {"binary": {"X1": "continuous", "X2": "integer"}},
    "T3a": {a: {"X1": "continuous", "X2": a} for a in ("integer", "dummy")},
    "T3b": {a: {"X1": "continuous", "X2": a} for a in ("integer", "dummy")},
    "T4": {a: {"X1": "continuous", "X2": a} for a in ("dummy", "label")},
    "T5": {"dummy": {"X1": "continuous", "X2": "dummy"}},
    "T6": {"continuous": _C, "omit_X2": {"X1": "continuous"},
           **{f"binned_{k}": {"X1": "continuous", "X2": f"binned_{k}"} for k in (2, 3, 5, 10)}},
    "H2": {"dummy": {"X1": "continuous", "X2": "dummy"}},
}
for _k, _v in SCENARIOS.items():
    if _v["part"] == "add":
        _ANALYSES[_k] = {"S2": _C, "S3": {**_C, "X3": "continuous"}}
    elif _k not in _ANALYSES:
        _ANALYSES[_k] = {"linear": _C}


# ---------------------------------------------------------------- sinh dữ liệu
def _draw(s: dict, n: int, rng: np.random.Generator):
    """X, phần tuyến tính của logit (chưa có gamma0), mu0, tau."""
    x1 = rng.normal(size=n)
    if s["probs"] is None:
        x2 = rng.normal(size=n)
        g2, h2 = s["gamma"][1] * x2, BETA[2] * x2
    else:
        x2 = rng.choice(len(s["probs"]), size=n, p=s["probs"])
        h2 = standardize_effect(s["h"], s["probs"])[x2]
        g2 = standardize_effect(s["g"], s["probs"])[x2] if s["g"] is not None else 0.0
    X = {"X1": x1, "X2": x2}
    lin = s["gamma"][0] * x1 + g2
    mu0 = BETA[0] + BETA[1] * x1 + h2
    if s["x3"] is not None:
        g3, b3, rho = s["x3"]
        x3 = rho * x1 + np.sqrt(1 - rho ** 2) * rng.normal(size=n)
        X["X3"] = x3
        lin, mu0 = lin + g3 * x3, mu0 + b3 * x3
    if s["he3"]:
        mu0 = mu0 + KAPPA_M1 * he3(x2)
    tau = {"const": lambda: np.full(n, TAU),
           "linear": lambda: TAU + 0.5 * x2,
           "quad": lambda: TAU + (x2 ** 2 - 1) / np.sqrt(2),
           "rare": lambda: TAU + 2.0 * ((x2 == 2) - s["probs"][2])}[s["tau"]]()
    return X, lin, mu0, tau


@lru_cache(maxsize=None)
def intercepts(scenario: str):
    """(gamma0, delta_r) hiệu chỉnh một lần trên mẫu tham chiếu cố định."""
    s = SCENARIOS[scenario]
    X, lin, _, _ = _draw(s, N_REF, np.random.default_rng(REF_SEED))
    if s["rare"] is None:
        return calibrate_intercept(lin, s["target"]), 0.0
    rare = X["X2"] == 2
    p = rare.mean()
    g0 = calibrate_intercept(lin[~rare], (s["target"] - p * s["rare"]) / (1 - p))
    return g0, calibrate_intercept(lin[rare], s["rare"]) - g0


def generate(scenario: str, n: int, seed) -> pd.DataFrame:
    s = SCENARIOS[scenario]
    rng = np.random.default_rng(seed)
    X, lin, mu0, tau = _draw(s, n, rng)
    g0, shift = intercepts(scenario)
    if s["rare"] is not None:
        lin = lin + shift * (X["X2"] == 2)
    e = sigmoid(g0 + lin)
    a = rng.binomial(1, e)
    eps = rng.normal(0, 1, n)
    return pd.DataFrame({**X, "A": a, "Y": mu0 + tau * a + eps,
                         "e": e, "mu0": mu0, "tau": tau, "Y0": mu0 + eps, "Y1": mu0 + tau + eps})


def truth(scenario: str) -> float:
    """ATE tổng thể: E[tau(X)] = 2 ở mọi kịch bản."""
    return TAU


# ---------------------------------------------------------------- phân tích
def analyses(scenario: str) -> Dict[str, Dict[str, str]]:
    """Tên cách phân tích -> {cột: mã hóa}; mã hóa: continuous, integer, label, dummy, binned_k."""
    return _ANALYSES[scenario]


def _levels(df, scenario, col, encoding):
    """(giá trị mức, danh sách mức) của một cột dummy hoặc binned_k (ngưỡng phân vị N(0,1) cố định)."""
    if encoding == "dummy":
        return df[col].to_numpy(), range(len(SCENARIOS[scenario]["probs"]))
    k = int(encoding.split("_")[1])
    return np.digitize(df[col], norm.ppf(np.arange(1, k) / k)), range(k)


def _encode(df, scenario, spec, full_dummies=False) -> pd.DataFrame:
    out = {}
    for col, enc in spec.items():
        if enc in ("continuous", "integer", "label"):
            out[col] = df[col].to_numpy(float)
        elif enc == "dummy" or enc.startswith("binned_"):
            values, levels = _levels(df, scenario, col, enc)
            # Đủ mức theo DGP kể cả khi mẫu vắng một mức (cột 0 => rank thiếu => FitFailure, không giả vờ fit được)
            for lv in list(levels)[0 if full_dummies else 1:]:
                out[f"{col}_{lv}"] = (values == lv).astype(float)
        else:
            raise ValueError(f"Mã hóa không hỗ trợ: {enc}")
    return pd.DataFrame(out, index=df.index)


def design(df: pd.DataFrame, scenario: str, analysis: str) -> np.ndarray:
    """Có chặn; dummy bỏ mức 0 làm tham chiếu. Dùng chung cho OLS, PS và outcome."""
    enc = _encode(df, scenario, analyses(scenario)[analysis])
    return np.column_stack([np.ones(len(df)), enc.to_numpy(float)]) if enc.shape[1] else np.ones((len(df), 1))


def covariates(df: pd.DataFrame, scenario: str, analysis: str) -> pd.DataFrame:
    """Cột kiểm tra balance: X2 phân loại luôn kiểm tra đủ mọi dummy (kể cả khi fit bằng integer/label)."""
    spec = dict(analyses(scenario)[analysis])
    if "X2" in spec and SCENARIOS[scenario]["probs"] is not None:
        spec["X2"] = "dummy"
    return _encode(df, scenario, spec, full_dummies=True)


def omitted(df: pd.DataFrame, scenario: str, analysis: str) -> pd.DataFrame:
    """Biến mà người phân tích bỏ đi hoặc rời rạc hóa, ở dạng gốc (X3 ở S2, X2 liên tục ở T6). Chỉ mô phỏng mới đo được."""
    spec = analyses(scenario)[analysis]
    cols = [c for c in df.columns if c.startswith("X") and spec.get(c) not in ("continuous", "integer", "label", "dummy")]
    return df[cols]


def cell_counts(df: pd.DataFrame, scenario: str, analysis: str) -> pd.DataFrame:
    """Bảng A x mức của X2 (rỗng nếu X2 liên tục và không chia nhóm)."""
    enc = analyses(scenario)[analysis].get("X2", "")
    if SCENARIOS[scenario]["probs"] is not None:
        enc = "dummy"
    if not (enc == "dummy" or enc.startswith("binned_")):
        return pd.DataFrame()
    values, levels = _levels(df, scenario, "X2", enc)
    return (pd.crosstab(df.A, pd.Series(np.asarray(values), index=df.index, name="X2_level"))
            .reindex(index=[0, 1], columns=list(levels), fill_value=0))


def variant(base: str, **changes) -> str:
    """Đăng ký (trong tiến trình hiện tại) kịch bản giống base nhưng đổi vài tham số, vd x3=(.5, .5, rho)
    để quét rho; trả về tên. Không dùng trong vòng Monte Carlo song song: tiến trình con không có tên này."""
    name = base + "__" + ",".join(f"{k}={v}" for k, v in sorted(changes.items()))
    SCENARIOS.setdefault(name, {**SCENARIOS[base], **changes})
    _ANALYSES.setdefault(name, _ANALYSES[base])
    return name


def list_scenarios(names=None) -> pd.DataFrame:
    names = list(SCENARIOS) if names is None else names
    rows = []
    for k in names:
        g0, shift = intercepts(k)
        rows.append({"kịch bản": k, "mô tả": SCENARIOS[k]["label"], "P(A=1)": SCENARIOS[k]["target"],
                     "gamma0": g0, "delta_r": shift if SCENARIOS[k]["rare"] else np.nan,
                     "phân tích": ", ".join(analyses(k))})
    return pd.DataFrame(rows)
