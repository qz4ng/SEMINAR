"""
selection.py - Chọn ứng viên từ kết quả Monte Carlo và viết nhận xét ngắn theo số liệu
(quy tắc: mục 4.4, 6 và 7.2 của notebook/SO_SANH_Y_TUONG.md).

check        một cặp (estimator, learner) "đạt" khi ít lỗi, chệch nhỏ so với dao động, và bao phủ không thấp (nếu có SE)
pick         trong một nhóm cặp: ưu tiên cặp đạt, lấy RMSE nhỏ nhất; hòa thì lấy learner đơn giản hơn
candidates   bước 1: learner tốt nhất của từng estimator, trong từng kịch bản
winners      bước 2: so các ứng viên với nhau trong từng kịch bản
regret       RMSE của mọi cặp chia cho RMSE nhỏ nhất của kịch bản; cột "xấu nhất" là giá trị lớn nhất qua các kịch bản
Learner oracle không bao giờ là ứng viên.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .plots import label

MAX_FAIL = 0.05        # tỉ lệ lỗi tối đa
MAX_BIAS_SD = 0.5      # |bias| / SD tối đa: ở mức này CI 95% còn bao phủ khoảng 92%
TOO_EASY = 1.1         # RMSE lớn nhất / nhỏ nhất không quá mức này thì coi như chưa phân biệt được
SIMPLE = ("glm", "lasso", "rf", "gbm", "sl")      # đơn giản -> phức tạp
PAIR = ["estimator", "learner"]


def check(summary: pd.DataFrame) -> pd.DataFrame:
    """Bỏ oracle; thêm bias_sd, why (các điều kiện không đạt, "" nếu đạt) và passed."""
    s = summary[summary.learner != "oracle"].copy()
    s["bias_sd"] = s.bias.abs() / s.emp_sd
    cov_min = 1 - config.ALPHA - 2 * np.sqrt(config.ALPHA * (1 - config.ALPHA) / s.valid_reps.clip(lower=1))

    def why(r):
        out = []
        if not r.failure_rate <= MAX_FAIL:
            out.append(f"lỗi {r.failure_rate:.0%}")
        if r.valid_reps and not r.bias_sd <= MAX_BIAS_SD:
            out.append(f"chệch {r.bias_sd:.2f} SD")
        if r.coverage < cov_min[r.name]:          # NaN (RA với learner học máy): không xét
            out.append(f"bao phủ {r.coverage:.2f}")
        return ", ".join(out)

    s["why"] = s.apply(why, axis=1)
    s["passed"] = s.why.eq("")
    return s


def pick(raw: pd.DataFrame, checked: pd.DataFrame) -> dict:
    """
    raw, checked: cùng một (kịch bản, n). Trả dict của dòng được chọn, thêm tied = các cặp hòa với cặp có RMSE nhỏ nhất.
    Hòa: hiệu sai số bình phương theo từng rep (chỉ các rep cả hai cùng chạy được) có trung bình <= 2 SE của nó.
    """
    pool = checked[checked.passed] if checked.passed.any() else checked
    pool = pool.dropna(subset=["rmse"]).sort_values("rmse")
    if pool.empty:
        raise ValueError("Không cặp nào có ước lượng hợp lệ")
    ok = raw[raw.status.eq("ok")]
    err = ((ok.est - ok.truth) ** 2).groupby([ok.rep, ok.estimator, ok.learner]).first().unstack(PAIR)
    best = err[tuple(pool.iloc[0][PAIR])]

    def ties(r):
        d = (err[(r.estimator, r.learner)] - best).dropna()
        return not d.mean() > 2 * d.std(ddof=1) / np.sqrt(len(d))

    tied = pool[pool.apply(ties, axis=1)]
    row = tied.loc[min(tied.index, key=lambda i: (SIMPLE.index(tied.learner[i]), tied.rmse[i]))]
    return {**row, "tied": [tuple(t) for t in tied[PAIR].to_numpy() if tuple(t) != (row.estimator, row.learner)]}


def candidates(raw: pd.DataFrame, summary: pd.DataFrame) -> pd.DataFrame:
    """Mỗi (kịch bản, estimator) một dòng: learner được chọn, đạt hay không, và các learner hòa với nó."""
    s = check(summary)
    return pd.DataFrame([pick(raw[raw.scenario.eq(sc) & raw.estimator.eq(m)], g)
                         for (sc, m), g in s.groupby(["scenario", "estimator"], sort=False)])


def winners(raw: pd.DataFrame, cand: pd.DataFrame) -> pd.DataFrame:
    """Mỗi kịch bản một dòng: cặp tốt nhất trong các ứng viên, số ứng viên đạt, RMSE lớn nhất / nhỏ nhất, kết luận độ khó."""
    out = []
    for sc, g in cand.groupby("scenario", sort=False):
        spread = g.rmse.max() / g.rmse.min()
        verdict = ("quá khó: không ứng viên nào đạt" if not g.passed.any() else
                   "chưa phân biệt được các phương pháp" if g.passed.all() and spread <= TOO_EASY else
                   "phân biệt được các phương pháp")
        out.append({**pick(raw[raw.scenario.eq(sc)], g), "n_passed": int(g.passed.sum()), "n_methods": len(g),
                    "spread": spread, "verdict": verdict})
    return pd.DataFrame(out)


def regret(summary: pd.DataFrame) -> pd.DataFrame:
    """Hàng = cặp, cột = kịch bản: RMSE / RMSE nhỏ nhất của kịch bản; xếp theo cột "xấu nhất" tăng dần."""
    t = summary[summary.learner != "oracle"].pivot_table(index=PAIR, columns="scenario", values="rmse", sort=False)
    t = t / t.min()
    return t.assign(**{"xấu nhất": t.max(axis=1, skipna=False)}).sort_values("xấu nhất")


# ------------------------------------------------------------------ nhận xét (Markdown) sinh từ số liệu
def _name(pair) -> str:
    return f"{label(pair[0])} + `{pair[1]}`"


def say_candidates(summary: pd.DataFrame, cand: pd.DataFrame, estimator: str) -> str:
    """Mỗi kịch bản một gạch đầu dòng: learner được chọn của một estimator, learner hòa, learner không đạt và lý do."""
    s = check(summary)
    lines = []
    for r in cand[cand.estimator.eq(estimator)].itertuples():
        text = f"- **{r.scenario}:** chọn `{r.learner}`, RMSE {r.rmse:.3f}, bias {r.bias:+.3f}"
        text += f" (**không đạt**: {r.why})." if not r.passed else "."
        if r.tied:
            text += " Hòa với " + ", ".join(f"`{l}`" for _, l in r.tied) + "."
        bad = s[s.scenario.eq(r.scenario) & s.estimator.eq(estimator) & ~s.passed & s.learner.ne(r.learner)]
        if len(bad):
            text += " Không đạt: " + "; ".join(f"`{b.learner}` ({b.why})" for b in bad.itertuples()) + "."
        lines.append(text)
    return "**Nhận xét.**\n" + "\n".join(lines)


def say_winners(win: pd.DataFrame) -> str:
    lines = []
    for r in win.itertuples():
        text = f"- **{r.scenario}:** {_name((r.estimator, r.learner))}, RMSE {r.rmse:.3f}"
        text += "." if r.passed else f" (**không đạt**: {r.why})."
        if r.tied:
            text += " Hòa với " + ", ".join(map(_name, r.tied)) + "."
        text += f" {r.n_passed}/{r.n_methods} phương pháp có learner đạt; RMSE lớn nhất gấp {r.spread:.2f} lần nhỏ nhất → {r.verdict}."
        lines.append(text)
    return "**Nhận xét.**\n" + "\n".join(lines)
