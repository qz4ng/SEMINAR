"""
selection.py - Chọn ứng viên từ kết quả Monte Carlo và viết nhận xét ngắn theo số liệu
(quy tắc: mục 4.4, 6 và 7.2 của notebook/SO_SANH_Y_TUONG.md).

add_net      bias đo so với AIPW + oracle trên cùng các mẫu: bỏ phần lệch do các mẫu rút được
check        một cặp (estimator, learner) "đạt" khi ít lỗi, chệch nhỏ so với dao động, và bao phủ không thấp (nếu có SE)
pick         trong một nhóm cặp: ưu tiên cặp đạt, lấy RMSE nhỏ nhất; hòa thì lấy learner đơn giản hơn
candidates   bước 1: learner tốt nhất của từng estimator, trong từng kịch bản
winners      bước 2: so các ứng viên với nhau trong từng kịch bản
versus       cùng learner: so từng đôi estimator theo từng rep (AIPW, TMLE, DML-PLR có khác nhau không), hoặc ngược lại
shift        cùng cặp ở hai điều kiện (n = 1000 và 2000, S2 và S6): bias, RMSE đổi bao nhiêu
set_effect   cùng cặp, cùng các mẫu, hai tập hiệu chỉnh (nhóm role): ước lượng đổi bao nhiêu
regret       RMSE của mọi cặp chia cho RMSE nhỏ nhất của kịch bản; cột "xấu nhất" là giá trị lớn nhất qua các kịch bản
Learner oracle không bao giờ là ứng viên.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from . import config
from .plots import label

MAX_FAIL = 0.05        # tỉ lệ lỗi tối đa
MAX_BIAS_SD = 0.5      # |bias| / SD tối đa, chưa kể dung sai Monte Carlo: ở mức này CI 95% còn bao phủ khoảng 92%
TOO_EASY = 1.1         # RMSE lớn nhất / nhỏ nhất không quá mức này thì coi như chưa phân biệt được
SIMPLE = ("glm", "lasso", "rf", "gbm", "sl")      # đơn giản -> phức tạp
PAIR = ["estimator", "learner"]


def add_net(summary: pd.DataFrame, raw: pd.DataFrame) -> pd.DataFrame:
    """
    Thêm bias_net = trung bình theo rep của ước lượng trừ AIPW + oracle trên cùng mẫu, se_net = SE Monte Carlo của nó, và
    rmse_net = sqrt(bias_net^2 + SD^2). AIPW dùng e, mu thật có kỳ vọng đúng bằng ATE, nên bias_net có cùng kỳ vọng với bias nhưng
    ít dao động hơn. Chỉ đúng khi mọi estimator cùng đích là ATE (nhóm comparison).
    """
    by = ["scenario", "n"]
    ok = raw[raw.status.eq("ok")]
    ref = ok[ok.learner.eq("oracle") & ok.estimator.eq("aipw")].set_index([*by, "rep"]).est.rename("ref")
    ok = ok.join(ref, on=[*by, "rep"])
    t = ok.assign(net=ok.est - ok.ref).groupby([*by, *PAIR]).net.agg(bias_net="mean", sd="std", k="count")
    t["se_net"] = t.sd / np.sqrt(t.k)
    out = summary.join(t[["bias_net", "se_net"]], on=[*by, *PAIR])
    return out.assign(rmse_net=np.sqrt(out.bias_net ** 2 + out.emp_sd ** 2))


def check(summary: pd.DataFrame) -> pd.DataFrame:
    """
    Bỏ oracle; thêm bias_sd, bias_max (ngưỡng của bias_sd), why (các điều kiện không đạt, "" nếu đạt) và passed.
    Bảng đã qua add_net: bias_sd tính từ bias_net và ngưỡng được nới 2 SE Monte Carlo; chưa qua thì dùng bias và ngưỡng MAX_BIAS_SD.
    """
    s = summary[summary.learner != "oracle"].copy()
    net = "bias_net" in s
    s["bias_sd"] = (s.bias_net if net else s.bias).abs() / s.emp_sd
    s["bias_max"] = MAX_BIAS_SD + (2 * s.se_net / s.emp_sd if net else 0)
    cov_min = 1 - config.ALPHA - 2 * np.sqrt(config.ALPHA * (1 - config.ALPHA) / s.valid_reps.clip(lower=1))

    def why(r):
        out = []
        if not r.failure_rate <= MAX_FAIL:
            out.append(f"lỗi {r.failure_rate:.0%}")
        if r.valid_reps and not r.bias_sd <= r.bias_max:
            out.append(f"chệch {r.bias_sd:.2f} SD")
        if r.coverage < cov_min[r.name]:          # NaN (RA với learner học máy): không xét
            out.append(f"bao phủ {r.coverage:.2f}")
        return ", ".join(out)

    s["why"] = s.apply(why, axis=1)
    s["passed"] = s.why.eq("")
    return s


def _errors(raw: pd.DataFrame) -> pd.DataFrame:
    """Sai số bình phương: hàng = rep, cột = (estimator, learner). Rep lỗi là NaN; cặp lỗi ở mọi rep không có cột."""
    ok = raw[raw.status.eq("ok")]
    return ((ok.est - ok.truth) ** 2).groupby([ok.rep, ok.estimator, ok.learner]).first().unstack(PAIR)


def _gap(err: pd.DataFrame, a, b) -> tuple:
    """Trung bình và 2 SE của hiệu sai số bình phương a - b, chỉ trên các rep cả hai cùng chạy được."""
    d = (err[a] - err[b]).dropna()
    return d.mean(), 2 * d.std(ddof=1) / np.sqrt(len(d))


def pick(raw: pd.DataFrame, checked: pd.DataFrame) -> dict:
    """
    raw, checked: cùng một (kịch bản, n). Trả dict của dòng được chọn, thêm tied = các cặp hòa với cặp có RMSE nhỏ nhất.
    Hòa: hiệu sai số bình phương theo từng rep (chỉ các rep cả hai cùng chạy được) có trung bình <= 2 SE của nó.
    """
    pool = checked[checked.passed] if checked.passed.any() else checked
    pool = pool.dropna(subset=["rmse"]).sort_values("rmse")
    if pool.empty:
        raise ValueError("Không cặp nào có ước lượng hợp lệ")
    err, best = _errors(raw), tuple(pool.iloc[0][PAIR])

    def ties(r):
        mean, band = _gap(err, (r.estimator, r.learner), best)
        return not mean > band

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


def versus(raw: pd.DataFrame, items, vary: str = "estimator") -> pd.DataFrame:
    """
    items: các estimator (vary="estimator", so trong cùng learner) hoặc các learner (vary="learner", so trong cùng estimator).
    Mỗi (kịch bản, learner hoặc estimator giữ cố định, đôi a-b) một dòng. distance: hai ước lượng trên cùng một mẫu thường cách nhau
    bao nhiêu (căn của trung bình bình phương). better: bên có sai số nhỏ hơn rõ rệt, "" nếu hòa (cùng quy tắc với pick).
    """
    fixed = {"estimator": "learner", "learner": "estimator"}[vary]
    out = []
    for (sc, f), g in raw[raw[vary].isin(items)].groupby(["scenario", fixed], sort=False):
        err = _errors(g).xs(f, axis=1, level=fixed)
        est = g[g.status.eq("ok")].pivot(index="rep", columns=vary, values="est")
        for a, b in combinations([v for v in items if v in est], 2):
            mean, band = _gap(err, a, b)
            out.append({"scenario": sc, fixed: f, "a": a, "b": b, "distance": float(np.sqrt(((est[a] - est[b]) ** 2).mean())),
                        "better": a if mean < -band else b if mean > band else ""})
    return pd.DataFrame(out, columns=["scenario", fixed, "a", "b", "distance", "better"])


def shift(before: pd.DataFrame, after: pd.DataFrame, on) -> pd.DataFrame:
    """
    Ghép hai bảng summarize theo on; hai bảng phải lấy từ các mẫu độc lập. rmse_ratio = RMSE sau / trước.
    trend: |bias| "giảm" hoặc "tăng" khi đổi quá 2 SE Monte Carlo, còn lại "không rõ".
    """
    cols = ["bias", "emp_sd", "rmse", "coverage", "valid_reps"]
    t = before[[*on, *cols]].merge(after[[*on, *cols]], on=list(on), suffixes=("_before", "_after"))
    change = t.bias_after.abs() - t.bias_before.abs()
    band = 2 * np.sqrt(t.emp_sd_before ** 2 / t.valid_reps_before + t.emp_sd_after ** 2 / t.valid_reps_after)
    t["trend"] = np.select([change < -band, change > band], ["giảm", "tăng"], "không rõ")
    t["rmse_ratio"] = t.rmse_after / t.rmse_before
    return t


def set_effect(raw: pd.DataFrame, base: str) -> pd.DataFrame:
    """
    Đổi tập hiệu chỉnh từ base sang từng tập khác, mỗi (kịch bản, n, learner, estimator, analysis) một dòng.
    delta: trung bình theo rep của ước lượng(analysis) - ước lượng(base); band = 2 SE của delta; clear = |delta| > band.
    """
    by = ["scenario", "n", "learner", "estimator"]
    est = raw[raw.status.eq("ok")].set_index([*by, "rep", "analysis"]).est.unstack("analysis")
    d = est.drop(columns=base).sub(est[base], axis=0).melt(ignore_index=False, value_name="d").dropna()
    out = d.groupby([*by, "analysis"], sort=False).d.agg(delta="mean", sd="std", reps="count").reset_index()
    out["band"] = 2 * out.sd / np.sqrt(out.reps)
    return out.assign(clear=out.delta.abs() > out.band).drop(columns="sd")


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
        text += f" (trừ oracle {r.bias_net:+.3f})" if "bias_net" in cand else ""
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
