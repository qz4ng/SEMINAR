"""
role.py - Nhóm kịch bản VAI TRÒ của biến (confounder và bốn biến thể của nó, instrument, precision, mediator, collider,
M-bias, bias amplification, proxy). Một mô hình cấu trúc tuyến tính-logistic duy nhất; mỗi kịch bản bật/tắt cạnh
bằng tham số (hệ số 0 = không có cạnh). So với scenario_v2/simulate/role.py: thêm C3..C10, rho, cột mu0 và bốn kịch bản confounder.

    ngoại sinh : C1, ..., C10, Z, P, U, V1, V2 ~ N(0,1) độc lập; riêng C2 = rho*C1 + sqrt(1-rho^2)*N(0,1)
    proxy      : W  = C1 + w_noise * N(0,1)
    M-bias     : K0 = k0_v1*V1 + k0_v2*V2 + k0_noise*N(0,1)
    can thiệp  : logit e = g0 + sum_j g_cj*Cj + g_z*Z + g_u*U + g_v1*V1 ;  A ~ Bernoulli(e)
    mediator   : M  = a_m*A + m_noise*N(0,1)
    outcome    : Y  = tau_d*A + mu0 + b_m*M + sigma*N(0,1),  mu0 = sum_j b_cj*Cj + b_p*P + b_u*U + b_v2*V2
    collider   : K  = k_a*A + k_y*Y + k_noise*N(0,1)

ATE tổng = tau_d + a_m*b_m; hiệu ứng trực tiếp = tau_d.
Mỗi kịch bản có nhiều chiến lược hiệu chỉnh (analyses = tập biến đưa vào PS và outcome): valid_sets là các tập thỏa tiêu chuẩn
backdoor, learner_sets là các tập chạy với mọi learner (xem notebook/role_scenario/ROLE_Y_TUONG.md, mục 2.2).
Kịch bản quét tham số có tên dạng "instrument__g_z=0.5" (xem key()).
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Sequence, Set, Tuple

import numpy as np
import pandas as pd

from .base import sigmoid

GROUP = "role"
CONFOUNDERS = [f"C{j}" for j in range(1, 11)]
EXOGENOUS = [*CONFOUNDERS, "Z", "P", "U", "V1", "V2"]

BASE_PARAMS: Dict[str, float | None] = dict(
    tau_d=2.0, sigma=1.0, g0=0.0,
    g_c1=0.0, g_c2=0.0, g_z=0.0, g_u=0.0, g_v1=0.0,                 # cạnh vào A
    b_c1=0.0, b_c2=0.0, b_p=0.0, b_u=0.0, b_v2=0.0, b_m=0.0,         # cạnh vào Y
    a_m=0.0, m_noise=1.0,                                            # mediator
    k0_v1=0.0, k0_v2=0.0, k0_noise=1.0,                              # collider tiền can thiệp (M-bias)
    k_a=0.0, k_y=0.0, k_noise=1.0,                                   # collider hậu can thiệp
    w_noise=None,                                                    # proxy của C1 (None = không có)
    rho=0.0,                                                         # tương quan giữa C1 và C2
    **{f"{k}_c{j}": 0.0 for k in "gb" for j in range(3, 11)},        # C3..C10
)

PARAM_DOC = {
    "tau_d": "Hiệu ứng trực tiếp của A lên Y", "sigma": "Độ lệch chuẩn nhiễu outcome",
    "g0": "Hệ số chặn của logit e(X); 0 => P(A=1)=50%",
    "g_c1": "C1 -> A", "g_c2": "C2 -> A", "g_z": "Z -> A (instrument)", "g_u": "U -> A (confounder ẩn)",
    "g_v1": "V1 -> A (M-bias)",
    "b_c1": "C1 -> Y", "b_c2": "C2 -> Y", "b_p": "P -> Y (precision)", "b_u": "U -> Y (confounder ẩn)",
    "b_v2": "V2 -> Y (M-bias)", "b_m": "M -> Y (mediator)",
    "a_m": "A -> M (mediator)", "m_noise": "Nhiễu của M",
    "k0_v1": "V1 -> K0", "k0_v2": "V2 -> K0", "k0_noise": "Nhiễu của K0",
    "k_a": "A -> K (collider hậu can thiệp)", "k_y": "Y -> K (collider hậu can thiệp)", "k_noise": "Nhiễu của K",
    "w_noise": "SD sai số đo của proxy W = C1 + w_noise*N(0,1)", "rho": "Tương quan giữa C1 và C2",
    **{f"{k}_c{j}": f"C{j} -> {v}" for k, v in (("g", "A"), ("b", "Y")) for j in range(3, 11)},
}

VAR_LABELS = {
    "A": "A: áp dụng kỹ thuật", "Y": "Y: năng suất",
    "C1": "C1: chất lượng đất", "C2": "C2: kinh nghiệm", "Z": "Z: khoảng cách\ntrạm khuyến nông",
    "P": "P: lượng mưa", "U": "U: động lực\n(không đo)", "V1": "V1: tiếp cận\ntín dụng",
    "V2": "V2: thích ứng\nthời tiết", "K0": "K0: mức sống\n(đo được)", "M": "M: độ ẩm đất\nsau can thiệp",
    "K": "K: được chọn vào\nkhảo sát sau vụ", "W": "W: chất lượng đất\n(đo có sai số)",
    **{c: f"{c}: confounder" for c in CONFOUNDERS[2:]},
}

NODE_POS = {
    "A": (0.0, 0.0), "Y": (4.0, 0.0),
    "C1": (1.3, 1.7), "C2": (2.7, 1.7), "U": (2.0, 3.1), "Z": (-1.3, 1.5), "P": (5.2, 1.5),
    "M": (2.0, -1.3), "K": (2.0, -2.6),
    "V1": (-1.3, -1.6), "V2": (5.2, -1.6), "K0": (2.0, -4.0),
    "W": (3.6, 3.1),
}


def _S(label: str, adjust: Sequence[str], note: str = "", valid: bool = False, ml: bool = True) -> dict:
    """valid: thỏa tiêu chuẩn backdoor; ml: chạy với mọi learner (tập rỗng thì không, vì không có gì để học)."""
    return {"label": label, "adjust": list(adjust), "note": note, "valid": valid, "ml": ml and bool(adjust)}


def _mixed(strong: int, weak: int) -> List[str]:
    """multiple_confounder: strong biến mạnh đầu tiên (C1..C5) và weak biến yếu đầu tiên (C6..C10)."""
    return CONFOUNDERS[:strong] + CONFOUNDERS[5:5 + weak]


# Bỏ dần từng biến mạnh (giữ đủ biến yếu) rồi từng biến yếu (giữ đủ biến mạnh), chỉ dùng cho multiple_confounder
OMIT_SETS = {f"{i}-{j}": _mixed(i, j) for i, j in [(i, 5) for i in range(5, -1, -1)] + [(5, j) for j in range(4, -1, -1)]}


ROLES: Dict[str, dict] = {
    "confounder": dict(
        title="Confounder (C1 -> A, C1 -> Y)", role="confounder",
        params=dict(g_c1=1.0, b_c1=1.0), observed=["C1"],
        strategies={"none": _S("Không hiệu chỉnh", []), "C1": _S("Hiệu chỉnh C1", ["C1"], "đúng theo backdoor", valid=True)},
    ),
    "omitted_confounder": dict(
        title="Bỏ sót confounder: C1 mạnh, C2 yếu", role="confounder",
        params=dict(g_c1=1.0, b_c1=1.0, g_c2=0.1, b_c2=0.1), observed=["C1", "C2"],
        strategies={"none": _S("Không hiệu chỉnh", []), 
                    "C1": _S("{C1}", ["C1"], "bỏ sót biến yếu"),
                    "C2": _S("{C2}", ["C2"], "bỏ sót biến mạnh"),
                    "C1+C2": _S("{C1, C2}", ["C1", "C2"], "đúng theo backdoor", valid=True)},
    ),
    "multiple_confounder": dict(
        title="Nhiều confounder: 5 biến mạnh (C1-C5), 5 biến yếu (C6-C10)", role="confounder",
        params={f"{k}_c{j}": v for k, strong, weak in (("g", 0.45, 0.045), ("b", 1.0, 0.1))
                for j, v in enumerate([strong] * 5 + [weak] * 5, 1)}, observed=list(CONFOUNDERS),
        pos={c: (2.0 + 1.6 * (j % 5 - 2), 2.2 if j < 5 else -2.2) for j, c in enumerate(CONFOUNDERS)},     # DAG: mạnh ở trên, yếu ở dưới
        strategies={"none": _S("Không hiệu chỉnh", []),
                    "5-0": _S("5 mạnh, 0 yếu", _mixed(5, 0), "bỏ sót cả 5 biến yếu"),
                    "0-5": _S("0 mạnh, 5 yếu", _mixed(0, 5), "bỏ sót cả 5 biến mạnh"),
                    "3-2": _S("3 mạnh, 2 yếu", _mixed(3, 2), "bỏ sót 2 biến mạnh, 3 biến yếu"),
                    "4-5": _S("4 mạnh, 5 yếu", _mixed(4, 5), "bỏ sót 1 biến mạnh"),
                    "5-5": _S("5 mạnh, 5 yếu", _mixed(5, 5), "đúng theo backdoor", valid=True)},
    ),
    "correlated_confounder": dict(
        title="Hai confounder tương quan", role="confounder",
        params=dict(g_c1=0.7, b_c1=0.7, g_c2=0.7, b_c2=0.7, rho=0.6), observed=["C1", "C2"],
        strategies={"none": _S("Không hiệu chỉnh", []), "C1": _S("{C1}", ["C1"], "bỏ sót C2"),
                    "C1+C2": _S("{C1, C2}", ["C1", "C2"], "đúng theo backdoor", valid=True)},
    ),
    "opposite_confounder": dict(
        title="Hai confounder gây bias ngược chiều", role="confounder",
        params=dict(g_c1=0.7, b_c1=0.7, g_c2=0.7, b_c2=-0.7), observed=["C1", "C2"],
        strategies={"none": _S("Không hiệu chỉnh", []), "C1": _S("{C1}", ["C1"], "bỏ sót C2"),
                    "C2": _S("{C2}", ["C2"], "bỏ sót C1", ml=False),
                    "C1+C2": _S("{C1, C2}", ["C1", "C2"], "đúng theo backdoor", valid=True)},
    ),
    "instrument": dict(
        title="Instrument (Z -> A, không tác động Y) cạnh một confounder quan sát được", role="instrument",
        params=dict(g_c1=1.0, b_c1=1.0, g_z=1.5), observed=["C1", "Z"],
        strategies={"none": _S("Không hiệu chỉnh", []), 
                    "C1": _S("{C1}", ["C1"], "đủ để chặn backdoor", valid=True),
                    "Z": _S("{Z}", ["Z"], "hiệu chỉnh nhầm instrument", valid=True),
                    "C1+Z": _S("{C1, Z}", ["C1", "Z"], "thêm instrument", valid=True)},
    ),
    "precision": dict(
        title="Precision / risk factor (P -> Y, không tác động A)", role="precision",
        params=dict(g_c1=1.0, b_c1=1.0, b_p=1.5), observed=["C1", "P"],
        strategies={"none": _S("Không hiệu chỉnh", []), 
                    "C1": _S("{C1}", ["C1"], valid=True),
                    "P": _S("{P}", ["P"], "Hiệu chỉnh nhầm precision", valid=True),
                    "C1+P": _S("{C1, P}", ["C1", "P"], "thêm biến chỉ ảnh hưởng Y", valid=True)},
    ),
    "mediator": dict(
        title="Mediator (A -> M -> Y); ATE tổng = trực tiếp + gián tiếp", role="mediator",
        params=dict(g_c1=1.0, b_c1=1.0, tau_d=1.0, a_m=1.0, b_m=1.0), observed=["C1", "M"],
        strategies={"none": _S("Không hiệu chỉnh", []), 
                    "C1": _S("{C1}", ["C1"], "ước lượng hiệu ứng tổng", valid=True),
                    "M": _S("{M}", ["M"], "chỉ hiệu chỉnh mỗi mediator", valid=True),
                    "C1+M": _S("{C1, M}", ["C1", "M"], "chặn đường qua M -> chỉ còn hiệu ứng trực tiếp")},
    ),
    "collider": dict(
        title="Collider hậu can thiệp (A -> K <- Y)", role="collider",
        params=dict(g_c1=1.0, b_c1=1.0, k_a=1.0, k_y=1.0), observed=["C1", "K"],
        strategies={"none": _S("Không hiệu chỉnh", []), 
                    "C1": _S("{C1}", ["C1"], valid=True),
                    "K": _S("{K}", ["K"], "hiệu chỉnh nhầm collider", valid=True),
                    "C1+K": _S("{C1, K}", ["C1", "K"], "điều kiện hóa trên collider")},
    ),
    "m_bias": dict(
        title="M-bias (V1 -> A, V2 -> Y, cả hai -> K0 đo được; không có confounding)", role="collider tiền can thiệp",
        params=dict(g_v1=1.0, b_v2=1.0, k0_v1=1.0, k0_v2=1.0), observed=["K0"],
        strategies={"none": _S("Không hiệu chỉnh", [], "đúng: không có backdoor mở", valid=True),
                    "V1": _S("{V1}", ["V1"], "hiệu chỉnh nhầm V1", valid=True),
                    "V2": _S("{V2}", ["V2"], "hiệu chỉnh nhầm V2", valid=True),
                    "K0": _S("{K0}", ["K0"], "hiệu chỉnh nhầm collider", valid=True),
                    "V1+K0": _S("{V1,K0}", ["V1", "K0"], "hiệu chỉnh nhầm V1 + collider", valid=True),
                    "V2+K0": _S("{V2,K0}", ["V2", "K0"], "hiệu chỉnh nhầm V2 + collider", valid=True),
                    "V1+V2": _S("{V1,V2}", ["V1", "V2"], "hiệu chỉnh nhầm V1 + V2", valid=True),                    
                    "V1+V2+K0": _S("{K0, V1, V2}", ["K0", "V1", "V2"])},
    ),
    "amplification": dict(
        title="Bias amplification (Z -> A là instrument, U ẩn là confounder)", role="instrument + confounder ẩn",
        params=dict(g_z=1.5, g_u=0.5, b_u=1.0), observed=["Z"],
        strategies={"none": _S("Không hiệu chỉnh", [], "vẫn chệch do U"),
                    "Z": _S("{Z}", ["Z"], "hiệu chỉnh instrument")},
    ),
    "proxy": dict(
        title="Proxy của confounder (C1 ẩn, chỉ đo được W = C1 + nhiễu)", role="proxy của confounder",
        params=dict(g_c1=1.0, b_c1=1.0, w_noise=1.0), observed=["W"],
        strategies={"none": _S("Không hiệu chỉnh", []),
                    "W": _S("{W}", ["W"], "giảm một phần confounding")},
    ),
    "all": dict(
        title="Kịch bản tổng hợp (mọi vai trò cùng xuất hiện)", role="tất cả",
        params=dict(g_c1=0.7, b_c1=0.7, g_c2=0.5, b_c2=0.5, g_z=0.8, b_p=1.0, tau_d=1.0, a_m=1.0, b_m=1.0,
                    k_a=1.0, k_y=1.0, g_v1=0.5, b_v2=0.5, k0_v1=0.8, k0_v2=0.8),
        observed=["C1", "C2", "Z", "P", "K0", "M", "K"],
        strategies={
            "none": _S("Không hiệu chỉnh", []),
            "conf": _S("Chỉ confounder", ["C1", "C2"], "tập tối thiểu theo backdoor", valid=True, ml=False),
            "conf+P": _S("+ precision", ["C1", "C2", "P"], "tập khuyến nghị", valid=True),
            "conf+P+Z": _S("+ instrument", ["C1", "C2", "P", "Z"], valid=True, ml=False),
            "pre-all": _S("Mọi biến trước can thiệp", ["C1", "C2", "P", "Z", "K0"], "kể cả collider M-bias"),
            "conf+M": _S("confounder + mediator", ["C1", "C2", "M"], ml=False),
            "conf+K": _S("confounder + collider", ["C1", "C2", "K"], ml=False),
            "all": _S("Tất cả", ["C1", "C2", "P", "Z", "K0", "M", "K"], "'cứ có biến là đưa vào'"),
        },
    ),
}
SCENARIOS = list(ROLES)

# Quét độ nhạy: vai trò -> (nhãn trục x, [(giá trị trục x, ghi đè tham số)])
SWEEPS = {
    "confounder": ("g_c1 (C1 -> A)", [(g, {"g_c1": g, "b_c1": b}) for g in (0.5, 1.0, 1.5, 2.0) for b in (0.5, 1.0, 1.5, 2.0)]),
    "multiple_confounder": ("q = hệ số biến yếu / hệ số biến mạnh",
                            [(q, {f"{k}_c{j}": q * strong for k, strong in (("g", 0.45), ("b", 1.0)) for j in range(6, 11)})
                             for q in (0.1, 0.2, 0.3, 0.45)]),
    "correlated_confounder": ("rho (tương quan C1, C2)", [(v, {"rho": v}) for v in (0.0, 0.3, 0.6, 0.9)]),
    "opposite_confounder": ("b_c2 (C2 -> Y)", [(v, {"b_c2": v}) for v in (0.0, -0.35, -0.7, -1.05)]),
    "instrument": ("g_z (độ mạnh Z -> A)", [(v, {"g_z": v}) for v in (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0)]),
    "precision": ("b_p (độ mạnh P -> Y)", [(v, {"b_p": v}) for v in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0)]),
    "mediator": ("a_m (A -> M, với b_m = 1)", [(v, {"a_m": v}) for v in (0.0, 0.5, 1.0, 1.5, 2.0)]),
    "collider": ("s = k_a = k_y (độ mạnh collider)", [(v, {"k_a": v, "k_y": v}) for v in (0.0, 0.25, 0.5, 1.0, 1.5, 2.0)]),
    "m_bias": ("s = k0_v1 = k0_v2 (độ mạnh M-bias)", [(v, {"k0_v1": v, "k0_v2": v}) for v in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0)]),
    "amplification": ("g_z (độ mạnh instrument)", [(v, {"g_z": v}) for v in (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0)]),
    "proxy": ("w_noise (sai số đo; reliability = 1/(1+w_noise²))", [(v, {"w_noise": v}) for v in (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)]),
}


# ---------------------------------------------------------------- tên kịch bản và tham số
def key(role: str, **overrides) -> str:
    """Tên kịch bản: vai trò, cộng phần ghi đè tham số nếu có (ví dụ 'collider__k_a=2,k_y=2')."""
    if not overrides:
        return role
    return role + "__" + ",".join(f"{k}={v:g}" for k, v in sorted(overrides.items()))


def parse(scenario: str) -> Tuple[str, dict]:
    role, _, rest = scenario.partition("__")
    if role not in ROLES:
        raise KeyError(f"Vai trò '{role}' không tồn tại. Chọn: {SCENARIOS}")
    overrides = {k: float(v) for k, v in (kv.split("=") for kv in rest.split(","))} if rest else {}
    unknown = set(overrides) - set(BASE_PARAMS)
    if unknown:
        raise ValueError(f"Tham số không hợp lệ: {sorted(unknown)}")
    return role, overrides


def params(scenario: str) -> dict:
    role, overrides = parse(scenario)
    return {**BASE_PARAMS, **ROLES[role]["params"], **overrides}


def observed(scenario: str) -> List[str]:
    return list(ROLES[parse(scenario)[0]]["observed"])


def strategies(scenario: str) -> Dict[str, dict]:
    return ROLES[parse(scenario)[0]]["strategies"]


def truth(scenario: str) -> float:
    """Hiệu ứng TỔNG của A lên Y = trực tiếp + gián tiếp qua M."""
    p = params(scenario)
    return float(p["tau_d"] + p["a_m"] * p["b_m"])


def direct_effect(scenario: str) -> float:
    return float(params(scenario)["tau_d"])


def variables(scenario: str) -> List[str]:
    """Biến có mặt (kể cả biến ẩn), thứ tự sinh cố định; biến quan sát luôn có mặt (để quét tham số về 0 vẫn còn cột)."""
    p, obs = params(scenario), set(observed(scenario))
    used = {
        **{f"C{j}": bool(p[f"g_c{j}"] or p[f"b_c{j}"]) for j in range(1, 11)},
        "Z": bool(p["g_z"]), "P": bool(p["b_p"]), "U": bool(p["g_u"] or p["b_u"]),
        "V1": bool(p["g_v1"] or p["k0_v1"]), "V2": bool(p["b_v2"] or p["k0_v2"]),
        "W": p["w_noise"] is not None, "K0": bool(p["k0_v1"] or p["k0_v2"]),
        "M": bool(p["a_m"] or p["b_m"]), "K": bool(p["k_a"] or p["k_y"]),
    }
    used["C1"] |= used["W"]
    return [v for v in (*EXOGENOUS, "W", "K0", "M", "K") if used[v] or v in obs]


def latent(scenario: str) -> List[str]:
    obs = set(observed(scenario))
    return [v for v in variables(scenario) if v not in obs]


# ---------------------------------------------------------------- sinh dữ liệu
def generate(scenario: str, n: int, seed) -> pd.DataFrame:
    """Một bộ dữ liệu đầy đủ (kể cả biến ẩn) + cột sự thật e, mu0, tau. Phân tích chỉ dùng biến quan sát."""
    p, rng = params(scenario), np.random.default_rng(seed)
    present = variables(scenario)
    d: Dict[str, np.ndarray] = {}
    for v in EXOGENOUS:
        if v in present:
            d[v] = rng.normal(size=n)
    if p["rho"]:
        d["C2"] = p["rho"] * d["C1"] + np.sqrt(1 - p["rho"] ** 2) * d["C2"]
    zero = np.zeros(n)
    g = lambda k: d.get(k, zero)
    confounding = lambda k: sum(p[f"{k}_c{j}"] * g(f"C{j}") for j in range(1, 11))
    if p["w_noise"] is not None:
        d["W"] = d["C1"] + p["w_noise"] * rng.normal(size=n)
    if "K0" in present:
        d["K0"] = p["k0_v1"] * g("V1") + p["k0_v2"] * g("V2") + p["k0_noise"] * rng.normal(size=n)
    e = sigmoid(p["g0"] + confounding("g") + p["g_z"] * g("Z") + p["g_u"] * g("U") + p["g_v1"] * g("V1"))
    a = rng.binomial(1, e)
    if "M" in present:
        d["M"] = p["a_m"] * a + p["m_noise"] * rng.normal(size=n)
    mu0 = confounding("b") + p["b_p"] * g("P") + p["b_u"] * g("U") + p["b_v2"] * g("V2")     # E[M | A = 0] = 0 nên không có b_m
    y = p["tau_d"] * a + mu0 + p["b_m"] * g("M") + p["sigma"] * rng.normal(size=n)
    if "K" in present:
        d["K"] = p["k_a"] * a + p["k_y"] * y + p["k_noise"] * rng.normal(size=n)
    d.update(A=a, Y=y, e=e, mu0=mu0, tau=np.full(n, truth(scenario)))
    return pd.DataFrame(d)


def analyses(scenario: str) -> Dict[str, List[str]]:
    """Chiến lược hiệu chỉnh -> tập biến (dùng chung cho PS và outcome)."""
    return {k: v["adjust"] for k, v in strategies(scenario).items()}


def valid_sets(scenario: str) -> List[str]:
    """Các tập hiệu chỉnh thỏa tiêu chuẩn backdoor."""
    return [k for k, v in strategies(scenario).items() if v["valid"]]


def learner_sets(scenario: str) -> List[str]:
    """Các tập hiệu chỉnh chạy với mọi learner."""
    return [k for k, v in strategies(scenario).items() if v["ml"]]


def has_all_causes(scenario: str, analysis: str) -> bool:
    """Tập chứa đủ biến tác động đến A, Y và không có biến sau can thiệp: chỉ khi đó e, mu0 trong dữ liệu mới là đích của ê, μ̂."""
    s, e2 = set(analyses(scenario)[analysis]), [(a, b) for a, b, _ in edges(scenario)]
    return {a for a, b in e2 if b in ("A", "Y")} - {"A", "M"} <= s and not s & descendants(e2, "A")


def design(df: pd.DataFrame, scenario: str, analysis: str) -> np.ndarray:
    """
    Có cột chặn; tập rỗng => chỉ cột chặn (PS hằng số, IPTW trùng naive). Ngoài các tập của analyses() còn nhận
    OMIT_SETS và "oracle" = mọi biến ngoại sinh, kể cả biến ẩn (đi với learner oracle).
    """
    cols = {**OMIT_SETS, **analyses(scenario), "oracle": [v for v in variables(scenario) if v in EXOGENOUS]}[analysis]
    return np.column_stack([np.ones(len(df))] + [df[c].to_numpy(float) for c in cols])


def covariates(df: pd.DataFrame, scenario: str, analysis: str | None = None) -> pd.DataFrame:
    """Balance luôn kiểm tra MỌI biến quan sát, để thấy biến bị bỏ khỏi PS có cân bằng hay không."""
    return df[observed(scenario)]


# ---------------------------------------------------------------- DAG
def edges(scenario: str) -> List[Tuple[str, str, float]]:
    """Cạnh (cha, con, hệ số) có hệ số khác 0."""
    p = params(scenario)
    cand = [
        *[(f"C{j}", v, p[f"{k}_c{j}"]) for k, v in (("g", "A"), ("b", "Y")) for j in range(1, 11)], ("C1", "C2", p["rho"]),
        ("Z", "A", p["g_z"]), ("U", "A", p["g_u"]), ("V1", "A", p["g_v1"]), ("P", "Y", p["b_p"]), ("U", "Y", p["b_u"]),
        ("V2", "Y", p["b_v2"]), ("A", "Y", p["tau_d"]), ("A", "M", p["a_m"]), ("M", "Y", p["b_m"]),
        ("V1", "K0", p["k0_v1"]), ("V2", "K0", p["k0_v2"]), ("A", "K", p["k_a"]), ("Y", "K", p["k_y"]),
    ]
    out = [(s, d, float(c)) for s, d, c in cand if c]
    if p["w_noise"] is not None:
        out.append(("C1", "W", 1.0))
    return out


def dag(scenario: str) -> dict:
    lat = set(latent(scenario))
    nodes = ["A", "Y"] + variables(scenario)
    pos = {**NODE_POS, **ROLES[parse(scenario)[0]].get("pos", {})}
    return {"nodes": {v: {"pos": pos[v], "latent": v in lat, "label": VAR_LABELS[v]} for v in nodes},
            "edges": edges(scenario), "roles": classify_roles(edges(scenario))}


def _children(edge_list: Iterable[Tuple[str, str]]) -> Dict[str, Set[str]]:
    ch: Dict[str, Set[str]] = {}
    for s, d in edge_list:
        ch.setdefault(s, set()).add(d)
        ch.setdefault(d, set())
    return ch


def descendants(edge_list: Iterable[Tuple[str, str]], node: str) -> Set[str]:
    """Hậu duệ: mọi nút có đường có hướng từ node tới."""
    ch, seen, stack = _children(edge_list), set(), [node]
    while stack:
        for c in ch.get(stack.pop(), ()):
            if c not in seen:
                seen.add(c)
                stack.append(c)
    return seen


def ancestors(edge_list: Iterable[Tuple[str, str]], node: str) -> Set[str]:
    return descendants([(d, s) for s, d in edge_list], node)


def classify_roles(edge_list: Sequence[Tuple], treatment: str = "A", outcome: str = "Y") -> Dict[str, str]:
    """
    Vai trò từng biến theo DAG.
    Hậu can thiệp (hậu duệ của A): mediator (nằm trên đường A -> Y), collider (hậu quả của cả A và Y), descendant.
    Tiền can thiệp: confounder, instrument (chỉ tổ tiên của A), precision (chỉ tổ tiên của Y),
    collider (M-bias), proxy của confounder, nhiễu.
    """
    e2 = [(x[0], x[1]) for x in edge_list]
    nodes = {v for s, d in e2 for v in (s, d)}
    desc_A = descendants(e2, treatment)
    anc_A = ancestors(e2, treatment)
    anc_Y_noA = ancestors([(s, d) for s, d in e2 if treatment not in (s, d)], outcome)
    parents = {v: {s for s, d in e2 if d == v} for v in nodes}
    roles: Dict[str, str] = {treatment: "treatment", outcome: "outcome"}
    for v in nodes - {treatment, outcome}:
        if v in desc_A:
            if outcome in descendants(e2, v):
                roles[v] = "mediator"
            elif {treatment, outcome} <= parents[v] | ancestors(e2, v):
                roles[v] = "collider (hậu can thiệp)"
            else:
                roles[v] = "descendant của A"
            continue
        a_, y_ = v in anc_A, v in anc_Y_noA
        if a_ and y_:
            roles[v] = "confounder"
        elif a_:
            roles[v] = "instrument"
        elif y_:
            roles[v] = "precision"
        else:
            pa = parents[v]
            if any(q in anc_A and q not in anc_Y_noA for q in pa) and any(q in anc_Y_noA and q not in anc_A for q in pa):
                roles[v] = "collider (M-bias)"
            elif any(q in anc_A and q in anc_Y_noA for q in pa):
                roles[v] = "proxy của confounder"
            else:
                roles[v] = "nhiễu"
    return roles


def recommended_adjustment_set(scenario: str) -> List[str]:
    """Confounder + precision quan sát được (không instrument, mediator, collider)."""
    roles = classify_roles(edges(scenario))
    return [v for v in observed(scenario) if roles.get(v) in ("confounder", "precision")]


def list_scenarios() -> pd.DataFrame:
    return pd.DataFrame([{"kịch bản": k, "vai trò khảo sát": v["role"], "ATE tổng": truth(k),
                          "quan sát": ", ".join(observed(k)), "ẩn": ", ".join(latent(k)) or "-",
                          "tham số khác 0": ", ".join(f"{a}={b:g}" for a, b in v["params"].items())}
                         for k, v in ROLES.items()])
