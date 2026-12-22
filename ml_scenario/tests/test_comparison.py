"""Kịch bản so sánh: DGP, vòng chạy theo đợt, quy tắc chọn ứng viên. Không chạy learner học máy nặng."""
import numpy as np
import pandas as pd
import pytest

from ml_scenario import config, learners, metrics, runner, selection
from ml_scenario.learners import tuning
from ml_scenario.simulate import comparison as sim
from ml_scenario.simulate import role

BIG = {s: sim.generate(s, 200_000, 1) for s in ("S1", "S2", "S3", "S6", "S7")}


# ------------------------------------------------------------------ DGP
def test_shapes_follow_the_spec():
    x = np.array([[0.4, -0.5, -0.2, 0.8]])
    assert np.allclose(sim.terms("linear", x), [[0.4, -0.5, -0.2, 0.8]])
    assert np.allclose(sim.terms("v", x), [[0.4, -0.5, -0.6, 0.6]])
    assert np.allclose(sim.terms("interaction", x), [[-0.4, 0.0, -0.2, 0.6]])


@pytest.mark.parametrize("s", ["S1", "S2", "S3"])
def test_scenarios_differ_only_in_shape(s):
    """T1..T4 độc lập, Uniform(-1, 1); e, mu0, độ gây nhiễu giống nhau ở ba kịch bản; overlap bị chặn chắc chắn."""
    df = BIG[s]
    t = sim.terms(sim.SCENARIOS[s]["shape"], df[["X1", "X2", "X3", "X4"]].to_numpy())
    assert np.allclose(np.quantile(t, [0.1, 0.5, 0.9], axis=0), np.array([[-0.8], [0], [0.8]]), atol=0.02)
    assert np.abs(np.corrcoef(t.T) - np.eye(4)).max() < 0.01
    assert 1 / (1 + np.exp(2)) < df.e.min() and df.e.max() < 1 / (1 + np.exp(-2))
    assert df.A.mean() == pytest.approx(0.5, abs=0.005) and df.mu0.var() == pytest.approx(4 / 3, rel=0.02)
    naive = df.Y[df.A == 1].mean() - df.Y[df.A == 0].mean()
    assert naive - sim.ATE == pytest.approx(0.62, abs=0.02)


def test_s6_is_s2_with_poor_overlap():
    """S6 chỉ khác S2 ở kappa; e thật vẫn nằm trong ngưỡng chặn của runner nên bước chặn không đổi đích ước lượng."""
    diff = {k for k, v in sim.SCENARIOS["S6"].items() if v != sim.SCENARIOS["S2"][k]}
    assert diff == {"kappa", "label"}
    df = BIG["S6"]
    assert runner.CLIP < 1 / (1 + np.exp(4)) < df.e.min() and df.e.max() < 1 / (1 + np.exp(-4)) < 1 - runner.CLIP
    naive = df.Y[df.A == 1].mean() - df.Y[df.A == 0].mean()
    assert naive - sim.ATE == pytest.approx(1.06, abs=0.02)


@pytest.mark.parametrize("s, base, changed", [("S4", "S2", {"p": 20}), ("S4L", "S1", {"p": 100}), ("S5", "S2", {"sigma": 2.0}),
                                              ("S6", "S2", {"kappa": 1.0}), ("S7", "S2", {"delta": 1.0}),
                                              ("S4b", "S2", {"p": 12}), ("S8", "S2", {"p": 12, "kappa": 1.0})])
def test_scenario_changes_only_its_difficulties(s, base, changed):
    assert {k: v for k, v in sim.SCENARIOS[s].items() if k != "label" and v != sim.SCENARIOS[base][k]} == changed
    assert sim.design(sim.generate(s, 50, 0), s).shape == (50, 1 + sim.SCENARIOS[s]["p"])


def test_s7_has_one_target_for_every_estimator():
    """tau(X) trải từ 0 đến 2 nhưng đích vẫn là 1 cho mọi estimator; ATO của từng mẫu dao động nên không được dùng làm giá trị thật."""
    df = BIG["S7"]
    assert df.tau.min() < 0.01 and df.tau.max() > 1.99 and df.mu0.equals(sim.generate("S2", 200_000, 1).mu0)
    d = pd.DataFrame(runner.one_rep(sim, "S7", 300, 0, ["glm", "oracle"], ["ra", "aipw", "dml_plr"])[0])
    assert d.truth.eq(1).all() and d.sate.nunique() == 1 and d.sate[0] != 1
    o = d[d.learner.eq("oracle")]
    assert o.sd_cate.iloc[0] == pytest.approx(1 / np.sqrt(3), abs=0.05) and o.est.iloc[0] == pytest.approx(d.sate[0])


@pytest.mark.parametrize("delta", [0.0, 1.0])
def test_ate_equals_ato_and_se_reference(delta, monkeypatch):
    monkeypatch.setitem(sim.SCENARIOS, "T", dict(sim.SCENARIOS["S2"], delta=delta, sigma=2.0, kappa=1.0, p=6))
    df = sim.generate("T", 400_000, 2)
    w = df.e * (1 - df.e)
    assert df.tau.mean() == pytest.approx(1, abs=0.01) and (w @ df.tau) / w.sum() == pytest.approx(1, abs=0.01)
    v = 4 * (1 / df.e + 1 / (1 - df.e)).mean() + df.tau.var()
    assert sim.se_reference("T", 1000) == pytest.approx(np.sqrt(v / 1000), rel=0.01)
    assert sim.design(df, "T").shape[1] == 7          # cột chặn + 6 biến gốc, gồm 2 biến thừa


# ------------------------------------------------------------------ tune dùng lại
def test_super_learner_reuses_base_tuning(monkeypatch):
    monkeypatch.setattr(tuning, "SL_BASE", ("glm", "rf"))
    monkeypatch.setattr(tuning, "_TUNED", {})
    made = []
    monkeypatch.setattr(learners, "make", lambda *a, _make=learners.make, **k: made.append(a[0]) or _make(*a, **k))
    df = sim.generate("S2", 120, 0)
    X, a = sim.covariates(df, "S2").to_numpy(), df.A.to_numpy()
    alone = tuning.tune("rf", "clf", X, a, seed=3, n_iter=2, cv=2)
    n_fit = len(made)
    assert tuning.tune("sl", "clf", X, a, seed=3, n_iter=2, cv=2)["base"]["rf"] == alone and len(made) == n_fit == 4
    tuning.tune("rf", "clf", X, 1 - a, seed=3, n_iter=2, cv=2)      # dữ liệu khác thì phải tune lại
    assert len(made) == 8


def test_sl_base_reaches_the_super_learner(monkeypatch):
    """sl_base đi từ runner tới tune; không truyền thì vẫn là SL_BASE của vòng 1."""
    seen = []
    monkeypatch.setattr("ml_scenario.learners.nuisance.make", lambda name, task, device, seed, base: seen.append(tuple(base)) or
                        learners.make("glm", task))
    monkeypatch.setattr(tuning, "SPACES", {})                      # không tune thật
    for base in (("glm", "lasso", "gbm"), None):
        rows, _ = runner.one_rep(sim, "S2", 200, 0, ["sl"], ["aipw"], sl_base=base)
        assert rows[0]["status"] == "ok"
    assert set(seen[:15]) == {("glm", "lasso", "gbm")} and set(seen[15:]) == {tuning.SL_BASE} and len(seen) == 30


# ------------------------------------------------------------------ runner
METHODS = ["ra", "iptw", "aipw", "tmle", "dml_plr", "bcf"]


def test_one_rep_contract():
    rows, params = runner.one_rep(sim, "S2", 300, 0, ["glm", "oracle"], METHODS)
    d = pd.DataFrame(rows)
    assert len(d) == 12 and d.status.eq("ok").all() and np.allclose(d.truth, 1) and d.clipped.eq(0).all() and params == []
    o = d[d.learner.eq("oracle")].iloc[0]
    assert o.rmse_e == 0 and o.rmse_mu == pytest.approx(0, abs=1e-12) and 0 < o.r2_y < 1
    assert np.isfinite(d[d.learner.eq("glm") & d.estimator.eq("ra")].se).all()     # glm giữ SE riêng


@pytest.mark.parametrize("scenario, learner, expected", [
    ("S2", "glm", {"ra": 1.295728, "iptw": 1.293544, "aipw": 1.300160, "tmle": 1.300163, "dml_plr": 1.291622}),
    ("S6", "glm", {"ra": 1.554365, "iptw": 1.541379, "aipw": 1.557739, "tmle": 1.557744, "dml_plr": 1.548302}),
    ("S6", "lasso", {"ra": 1.575926, "iptw": 1.657307, "aipw": 1.573583, "tmle": 1.573744, "dml_plr": 1.561857})])
def test_one_rep_keeps_numbers_of_finished_runs(scenario, learner, expected):
    """Số của code trước khi thêm tập hiệu chỉnh: đổi thì các đợt đã chạy của SO_SANH_* không ghép được với đợt mới."""
    d = pd.DataFrame(runner.one_rep(sim, scenario, 300, 0, [learner], list(expected))[0])
    assert dict(zip(d.estimator, d.est)) == pytest.approx(expected, abs=2e-4) and "analysis" not in d


def test_one_rep_with_adjustment_sets_shares_the_sample():
    args = ("instrument", 400, 0)
    c1, c1z, orc = (pd.DataFrame(runner.one_rep(role, *args, [l], ["ra", "iptw", "aipw"], analysis=k, clip=c)[0])
                    for l, k, c in (("glm", "C1", 0), ("glm", "C1+Z", 0), ("oracle", "oracle", 0.01)))
    assert c1.analysis.eq("C1").all() and c1.truth.eq(2).all() and c1.treated_rate.equals(c1z.treated_rate)
    assert c1.ess_ratio[0] > c1z.ess_ratio[0] and c1z.clipped.eq(0).all() and np.isfinite(c1z.se).all()
    assert orc.est[0] == pytest.approx(2) and orc.clipped[0] > 0 and orc.e_min[0] == 0.01
    clipped = pd.DataFrame(runner.one_rep(role, *args, ["glm"], ["ra", "iptw"], analysis="C1+Z", clip=0.1)[0])
    assert clipped.clipped.gt(0).all() and clipped.est[0] == c1z.est[0] and clipped.se[0] == c1z.se[0]    # RA không dùng ê


def test_run_jobs_keeps_tags_and_sets_apart(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(runner, "INPUT", tmp_path / "none")
    jobs = [("confounder", "none", ["glm"], ["naive"]), ("confounder", "C1", ["glm"], ["naive", "aipw"]),
            ("multiple_confounder", "3-5", ["glm"], ["aipw"]), ("confounder", "oracle", ["oracle"], ["aipw"])]
    a = runner.run_jobs(role, jobs, 100, 3, batch=2, n_jobs=1, tag="a_")
    b = runner.run_jobs(role, jobs[:2], 100, 3, batch=2, n_jobs=1, tag="b_")
    assert len(a) == 3 * 5 and len(b) == 3 * 3 and len(list((tmp_path / "role" / "raw").iterdir())) == 4
    monkeypatch.setattr(runner, "one_rep", None)                        # từ đây tính lại là lỗi
    pd.testing.assert_frame_equal(runner.run_jobs(role, jobs, 100, 3, batch=2, n_jobs=1, tag="a_"), a)
    with pytest.raises(TypeError):                                      # thêm một tập thì đợt cũ không đủ
        runner.run_jobs(role, [*jobs, ("confounder", "C1", ["glm"], ["ols"])], 100, 3, batch=2, n_jobs=1, tag="a_")


def test_one_rep_clips_extreme_ps(monkeypatch):
    def fake(X, a, y, learner, **kw):
        e = np.full(len(a), 0.5)
        e[:30] = 0.0
        return {"e": e, "mu0": 0 * e, "mu1": 0 * e + 1, "status": {}, "parametric": False, "params": [], "seed": 0}
    monkeypatch.setattr(runner, "fit_nuisance", fake)
    d = pd.DataFrame(runner.one_rep(sim, "S1", 300, 0, ["rf"], METHODS)[0])
    assert d.status.eq("ok").all() and d.clipped.eq(0.1).all() and d.e_min.eq(0.01).all() and np.isfinite(d.loss_e).all()


def test_one_rep_records_failed_nuisance(monkeypatch):
    monkeypatch.setattr(runner, "fit_nuisance", lambda X, a, y, learner, **kw: {
        "e": None, "mu0": None, "mu1": None, "status": {"e": "x", "mu": "x"}, "parametric": False, "params": [], "seed": 0})
    d = pd.DataFrame(runner.one_rep(sim, "S1", 100, 0, ["rf"], METHODS)[0])
    assert len(d) == 6 and d.status.eq("x").all() and d.est.isna().all()


def test_run_resumes_and_respects_time_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path / "out")
    monkeypatch.setattr(runner, "INPUT", tmp_path / "input")
    args = (sim, ["S1", "S3"], 100, 5, ["glm"], ["iptw", "aipw"])
    raw = runner.run(*args, batch=2, n_jobs=2)
    files = tmp_path / "out" / "comparison" / "raw"
    assert len(raw) == 5 * 2 * 2 and sorted(f.name for f in files.iterdir()) == [f"n100_rep000{k}.parquet" for k in (0, 2, 4)]

    monkeypatch.setattr(runner, "one_rep", None)                        # từ đây tính lại là lỗi
    pd.testing.assert_frame_equal(runner.run(*args, batch=2, n_jobs=1), raw)
    (tmp_path / "out").rename(tmp_path / "input")                       # output phiên trước gắn làm Input
    pd.testing.assert_frame_equal(runner.run(*args, batch=2, n_jobs=1), raw)
    assert len(list(files.iterdir())) == 3


def test_run_stops_before_the_limit(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    monkeypatch.setattr(runner, "INPUT", tmp_path / "none")
    raw = runner.run(sim, ["S1"], 100, 6, ["glm"], ["iptw"], batch=2, n_jobs=1, hours=0)
    assert sorted(raw.rep.unique()) == [0, 1] and "Dừng ở 2/6" in capsys.readouterr().out
    bigger = runner.run(sim, ["S1"], 100, 2, ["glm", "oracle"], ["iptw"], batch=2, n_jobs=1)   # thêm learner: tính lại
    assert set(bigger.learner) == {"glm", "oracle"}
    assert set(pd.read_parquet(tmp_path / "comparison" / "raw" / "n100_rep0000.parquet").learner) == {"glm", "oracle"}


# ------------------------------------------------------------------ chọn ứng viên
def _fake(spec, R=300, scenario="S1", seed=0):
    """spec: {(estimator, learner): (bias, sd, se)}; nhiễu chung giữa các cặp nên so theo từng rep mới thấy khác biệt."""
    rng = np.random.default_rng(seed)
    z = rng.normal(size=R)
    raw = pd.concat([pd.DataFrame({"scenario": scenario, "n": 1000, "rep": range(R), "learner": l, "estimator": m,
                                   "est": 1 + b + sd * (0.95 * z + 0.31 * rng.normal(size=R)), "se": se, "truth": 1.0,
                                   "status": "ok"}) for (m, l), (b, sd, se) in spec.items()], ignore_index=True)
    return raw, metrics.summarize(raw)


def test_pick_prefers_passing_then_rmse_then_simpler():
    raw, s = _fake({("aipw", "glm"): (0.30, 0.07, 0.07), ("aipw", "rf"): (0.0, 0.070, 0.07),
                    ("aipw", "gbm"): (0.0, 0.069, 0.07), ("aipw", "sl"): (0.0, 0.12, 0.12),
                    ("aipw", "oracle"): (0.0, 0.01, 0.01)})
    c = selection.candidates(raw, s).iloc[0]
    assert c.learner == "rf" and c.passed and c.tied == [("aipw", "gbm")]          # hòa với gbm, chọn rf vì đơn giản hơn
    chk = selection.check(s).set_index("learner")
    assert "oracle" not in chk.index and "chệch" in chk.why["glm"] and "bao phủ" in chk.why["glm"]


def test_pick_flags_when_nothing_passes_and_skips_missing_coverage():
    raw, s = _fake({("ra", "rf"): (0.2, 0.05, np.nan), ("ra", "gbm"): (0.1, 0.05, np.nan)})
    c = selection.candidates(raw, s).iloc[0]
    assert c.learner == "gbm" and not c.passed and "bao phủ" not in c.why
    raw, s = _fake({("ra", "rf"): (0.0, 0.05, np.nan)})
    assert selection.candidates(raw, s).iloc[0].passed


def test_add_net_removes_the_luck_of_the_draw():
    """Mọi cặp cùng lệch 0.04 do các mẫu rút được: bias cũ loại cặp gbm, bias_net thì không; glm chệch thật nên vẫn bị loại."""
    raw, s = _fake({("aipw", "oracle"): (0.0, 0.07, 0.07), ("aipw", "gbm"): (0.01, 0.07, 0.08), ("aipw", "glm"): (0.08, 0.07, 0.08)})
    raw["est"] += 0.04 - (raw.est[raw.learner.eq("oracle")].mean() - 1)
    s = metrics.summarize(raw)
    net = selection.add_net(s, raw)
    v = net.set_index("learner")
    assert v.bias_net["oracle"] == 0 and v.bias_net["gbm"] == pytest.approx(0.01, abs=0.01) and v.bias["gbm"] == pytest.approx(0.05, abs=0.01)
    assert v.se_net["gbm"] < v.mc_se_bias["gbm"] and v.rmse_net["gbm"] < v.rmse["gbm"]
    old, new = (selection.check(t).set_index("learner") for t in (s, net))
    assert "chệch" in old.why["gbm"] and "chệch" not in new.why["gbm"] and "chệch" in new.why["glm"]
    assert old.bias_max.eq(0.5).all() and new.bias_max["gbm"] == pytest.approx(0.5 + 2 * v.se_net["gbm"] / v.emp_sd["gbm"])
    assert "trừ oracle" in selection.say_candidates(net, selection.candidates(raw, net), "aipw")


def test_failures_disqualify():
    raw, s = _fake({("iptw", "glm"): (0, 0.07, 0.07), ("iptw", "rf"): (0, 0.05, 0.05)})
    raw.loc[raw.learner.eq("rf") & raw.rep.lt(30), ["est", "status"]] = [np.nan, "x"]
    s = metrics.summarize(raw)
    c = selection.candidates(raw, s).iloc[0]
    assert c.learner == "glm"
    raw.loc[raw.learner.eq("rf"), ["est", "status"]] = [np.nan, "x"]             # lỗi ở mọi rep
    assert selection.check(metrics.summarize(raw)).set_index("learner").why["rf"] == "lỗi 100%"


def test_winners_regret_and_remarks():
    a, sa = _fake({("aipw", "glm"): (0, 0.07, 0.07), ("iptw", "glm"): (0, 0.14, 0.14), ("ra", "glm"): (0, 0.07, 0.07)})
    b, sb = _fake({("aipw", "glm"): (0.5, 0.07, 0.07), ("iptw", "glm"): (0.5, 0.07, 0.07), ("ra", "glm"): (0.9, 0.07, 0.07)},
                  scenario="S2")
    raw, s = pd.concat([a, b], ignore_index=True), pd.concat([sa, sb], ignore_index=True)
    cand = selection.candidates(raw, s)
    win = selection.winners(raw, cand).set_index("scenario")
    assert win.n_passed.tolist() == [3, 0] and "phân biệt được" in win.verdict["S1"] and "quá khó" in win.verdict["S2"]
    reg = selection.regret(s)
    assert reg[["S1", "S2"]].min().eq(1).all() and reg["xấu nhất"].is_monotonic_increasing
    text = selection.say_candidates(s, cand, "aipw")
    assert text.count("\n- ") == 2 and "**không đạt**" in text
    assert selection.say_winners(win.reset_index()).count("\n- ") == 2


def test_easy_scenario_is_reported_as_undecided():
    raw, s = _fake({("aipw", "glm"): (0, 0.07, 0.07), ("ra", "glm"): (0, 0.071, 0.071)})
    assert "chưa phân biệt" in selection.winners(raw, selection.candidates(raw, s)).verdict[0]


def test_versus_finds_the_better_estimator_and_skips_failed_ones():
    raw, _ = _fake({("aipw", "gbm"): (0, 0.07, 0.07), ("tmle", "gbm"): (0, 0.07, 0.07), ("dml_plr", "gbm"): (0.2, 0.07, 0.07),
                    ("aipw", "glm"): (0, 0.07, 0.07), ("tmle", "glm"): (0, 0.07, 0.07)})
    raw.loc[raw.estimator.eq("tmle") & raw.learner.eq("glm"), ["est", "status"]] = [np.nan, "x"]
    v = selection.versus(raw, ["aipw", "tmle", "dml_plr"])
    assert v.learner.eq("gbm").all() and list(zip(v.a, v.b, v.better)) == [
        ("aipw", "tmle", ""), ("aipw", "dml_plr", "aipw"), ("tmle", "dml_plr", "tmle")]
    assert v.distance[0] < 0.05 < 0.15 < v.distance[1]


def test_versus_can_compare_learners_within_an_estimator():
    raw, _ = _fake({("aipw", "glm"): (0.2, 0.07, 0.07), ("aipw", "lasso"): (0, 0.07, 0.07), ("ra", "glm"): (0, 0.07, 0.07),
                    ("ra", "lasso"): (0, 0.07, 0.07)})
    v = selection.versus(raw, ["glm", "lasso"], vary="learner").set_index("estimator")
    assert v.better.to_dict() == {"aipw": "lasso", "ra": ""}


def test_set_effect_is_paired_by_sample():
    rng = np.random.default_rng(0)
    z = 5 * rng.normal(size=50)                                         # dao động giữa các mẫu lớn hơn nhiều so với tác động của tập biến
    raw = pd.concat([pd.DataFrame({"scenario": "s", "n": 100, "learner": "glm", "estimator": "aipw", "rep": range(50), "analysis": k,
                                   "est": z + shift + 0.01 * rng.normal(size=50), "status": "ok"})
                     for k, shift in (("a", 0.0), ("b", 0.1), ("c", 0.0))], ignore_index=True)
    raw.loc[raw.analysis.eq("b") & raw.rep.eq(3), ["est", "status"]] = [np.nan, "x"]
    t = selection.set_effect(raw, "a").set_index("analysis")
    assert t.reps.to_dict() == {"b": 49, "c": 50} and t.delta["b"] == pytest.approx(0.1, abs=0.01)
    assert t.clear["b"] and abs(t.delta["c"]) < 0.01 and t.band["c"] == pytest.approx(2 * 0.0141 / 50 ** 0.5, rel=0.4)


def test_shift_reports_only_changes_beyond_monte_carlo_error():
    _, a = _fake({("aipw", "gbm"): (0.10, 0.07, 0.07), ("ra", "glm"): (-0.30, 0.07, 0.07), ("ra", "gbm"): (0.05, 0.07, 0.07)})
    _, b = _fake({("aipw", "gbm"): (0.02, 0.05, 0.05), ("ra", "glm"): (-0.30, 0.05, 0.05), ("ra", "gbm"): (-0.20, 0.05, 0.05)}, seed=1)
    t = selection.shift(a, b, ["scenario", "estimator", "learner"]).set_index(["estimator", "learner"])
    assert t.trend.to_dict() == {("aipw", "gbm"): "giảm", ("ra", "glm"): "không rõ", ("ra", "gbm"): "tăng"}
    assert t.rmse_ratio[("aipw", "gbm")] < 0.6 and t.rmse_ratio[("ra", "glm")] == pytest.approx(1, abs=0.05)
