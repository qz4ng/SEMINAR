"""
runner.py - Vòng Monte Carlo learner x estimator cho notebook so sánh.

one_rep   một mẫu: mỗi learner fit nuisance một lần, mọi estimator dùng chung kết quả đó.
run_jobs  chia R rep thành từng đợt, xong đợt nào ghi ngay đợt đó vào results/<nhóm>/raw/. Đợt đã có thì đọc lại; sắp hết
          giờ thì dừng và trả về các rep đã xong. Muốn chạy tiếp trên Kaggle: gắn output của lần trước làm Input.
          Đổi code learner/estimator thì phải xóa results/<nhóm>/raw/, vì đợt đã có không được tính lại.
run       run_jobs cho nhóm chỉ có một tập hiệu chỉnh mỗi kịch bản: mọi learner x mọi estimator.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from . import balance, config, metrics
from .estimator import estimate_all, needs
from .learners import fit_nuisance

CLIP = 0.01                       # ê của mọi learner bị chặn vào [CLIP, 1 - CLIP]
INPUT = Path("/kaggle/input")     # output của phiên trước, nếu được gắn vào


def one_rep(sim, scenario: str, n: int, rep: int, learners, methods, device: str = "cpu", sl_base=None,
            analysis: str | None = None, clip: float = CLIP, tune_once: bool = False) -> tuple:
    """
    Trả (rows, params): mỗi (learner, estimator) một dòng; params là siêu tham số được chọn.
    analysis: tập hiệu chỉnh (nhóm role), ghi vào cột analysis; None = kịch bản chỉ có một tập, không có cột này.
    clip: ngưỡng chặn ê, 0 = không chặn. tune_once: xem fit_nuisance.
    """
    df = sim.generate(scenario, n, config.seed_for(sim.GROUP, scenario, n, rep))
    a, y = df["A"].to_numpy(), df["Y"].to_numpy(float)
    X = sim.design(df, scenario) if analysis is None else sim.design(df, scenario, analysis)
    covs = sim.covariates(df, scenario)
    rows, params = [], []
    for learner in learners:
        t0 = time.perf_counter()
        nu = fit_nuisance(X, a, y, learner, seed=config.seed_for(sim.GROUP, scenario, n, rep, 1), device=device,
                          need=needs(methods), truth=df, sl_base=sl_base, tune_once=tune_once)
        e = nu["e"]
        clipped = np.nan if e is None else float(np.mean((e < clip) | (e > 1 - clip)))
        # không có gì phải chặn thì để "none": glm giữ được công thức SE riêng, kết quả các learner khác không đổi
        b = balance.apply(a, e, f"clip_ps:{clip}" if clipped > 0 else "none")
        est = estimate_all(a, y, X, nu, methods, b)
        key = dict(scenario=scenario, n=n, rep=rep, learner=learner, **({} if analysis is None else {"analysis": analysis}))
        info = {"clipped": clipped, **metrics.nuisance_quality(df, {**nu, "e": b["e"]}), **balance.diagnostics(a, b, covs),
                "sate": float(df["tau"].mean()), "sec": time.perf_counter() - t0}
        rows += [{**key, **r, "truth": metrics.true_value(df, r["estimand"], b, sim.truth(scenario), getattr(sim, "ATO", None)), **info}
                 for r in est]
        params += [{**key, **p} for p in nu["params"]]
    return rows, params


def _load(sim, name: str, want: set, reps) -> pd.DataFrame | None:
    """Đợt đã chạy (ở results/ hoặc Input của Kaggle) có đủ rep và đủ (kịch bản, tập, learner, estimator); không thì None."""
    for path in [config.RESULTS_DIR / sim.GROUP / "raw" / name, *INPUT.rglob(f"{sim.GROUP}/raw/{name}")]:
        if path.exists():
            raw = pd.read_parquet(path)
            sets = raw.analysis if "analysis" in raw else [None] * len(raw)
            have = list(zip(raw.scenario, sets, raw.learner, raw.estimator))
            if want <= set(have) and set(raw.rep) == set(reps):
                return raw[[k in want for k in have]]
    return None


def _save(table: pd.DataFrame, path: Path) -> None:
    """Ghi ra file tạm rồi đổi tên, để phiên bị ngắt không để lại file dở dang."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    table.to_parquet(tmp)
    tmp.replace(path)


def run_jobs(sim, jobs, n: int, R: int, device: str = "cpu", hours: float = 11.0, batch: int = 12,
             n_jobs: int = config.N_JOBS, sl_base=None, tag: str = "", clip: float = CLIP, tune_once: bool = False) -> pd.DataFrame:
    """
    jobs: danh sách (kịch bản, tập hiệu chỉnh hoặc None, learners, estimators). Trả raw của mọi (job, rep).
    Mỗi đợt gồm batch rep của mọi job, nên khi dừng giữa chừng các job vẫn có cùng số rep. hours: không bắt đầu đợt mới nếu
    dự kiến vượt quá số giờ này (luôn chạy ít nhất một đợt).
    tag: đứng đầu tên file. Hai lần chạy cùng n nhưng khác jobs, sl_base, clip hoặc tune_once phải có tag khác nhau (hoặc xóa raw),
    vì đợt đã có không ghi lại các lựa chọn này.
    """
    out = config.RESULTS_DIR / sim.GROUP
    want = {(s, k, l, m) for s, k, learners, methods in jobs for l in learners for m in methods}
    start, last, parts = time.time(), 0.0, []
    for lo in range(0, R, batch):
        reps, name = range(lo, min(lo + batch, R)), f"{tag}n{n}_rep{lo:04d}.parquet"
        raw = _load(sim, name, want, reps)
        if raw is not None:
            if not (out / "raw" / name).exists():      # lấy từ Input: chép lại để output của phiên này đầy đủ
                _save(raw, out / "raw" / name)
        else:
            if last and time.time() - start + 1.2 * last > hours * 3600:
                print(f"Dừng ở {lo}/{R} rep: đợt kế tiếp sẽ vượt {hours:g} giờ.")
                break
            t0 = time.time()
            res = Parallel(n_jobs=n_jobs)(delayed(one_rep)(sim, s, n, r, learners, methods, device, sl_base, k, clip, tune_once)
                                          for r in reps for s, k, learners, methods in jobs)
            raw = pd.DataFrame([row for rows, _ in res for row in rows])
            _save(raw, out / "raw" / name)
            _save(pd.DataFrame([p for _, ps in res for p in ps]), out / "params" / name)
            last = time.time() - t0
            print(f"rep {reps[0]:>3}-{reps[-1]:>3} / {R}: {last / 60:.1f} phút, đã chạy {(time.time() - start) / 3600:.1f} giờ",
                  flush=True)
        parts.append(raw)
    return pd.concat(parts, ignore_index=True)


def run(sim, scenarios, n: int, R: int, learners, methods, device: str = "cpu", hours: float = 11.0, batch: int = 12,
        n_jobs: int = config.N_JOBS, sl_base=None) -> pd.DataFrame:
    """Raw của mọi (kịch bản, rep, learner, estimator). Đổi sl_base mà giữ nguyên n thì phải xóa raw."""
    return run_jobs(sim, [(s, None, learners, methods) for s in scenarios], n, R, device, hours, batch, n_jobs, sl_base)
