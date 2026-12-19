import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from ml_scenario import balance, config, metrics, plots
from ml_scenario.simulate import role


def _raw(R=50):
    rng = np.random.default_rng(0)
    rows = []
    for n in (200, 800):
        for m in ("naive", "ols", "aipw", "matching"):
            for rep in range(R):
                est = 2 + (0.5 if m == "naive" else 0) + rng.normal(0, 1 / np.sqrt(n))
                rows.append(dict(scenario="s", n=n, rep=rep, analysis="a", learner="glm", balance="none", estimator=m,
                                 est=est, se=np.nan if m == "matching" else 1 / np.sqrt(n), truth=2.0,
                                 status="ok" if rep else "ps_at_boundary", ess_ratio=0.9))
    return pd.DataFrame(rows)


def test_summarize():
    s = metrics.summarize(_raw()).set_index(["n", "estimator"])
    assert s.loc[(800, "ols"), "valid_reps"] == 49 and np.isclose(s.loc[(800, "ols"), "failure_rate"], 1 / 50)
    assert abs(s.loc[(800, "naive"), "bias"] - 0.5) < 0.05
    assert 0.8 < s.loc[(800, "ols"), "coverage"] <= 1 and np.isnan(s.loc[(800, "matching"), "coverage"])
    assert s.loc[(800, "ols"), "ess_ratio"] == 0.9
    assert metrics.failure_table(_raw())["count"].sum() == 2 * 4


def test_true_value():
    df = pd.DataFrame({"e": [0.1, 0.5, 0.9], "tau": [1.0, 2.0, 3.0]})
    assert metrics.true_value(df, "ATE", None, 2.5) == 2.5
    assert metrics.true_value(df, "ATE", {"keep": np.array([True, True, False])}, 2.5) == 1.5
    assert np.isclose(metrics.true_value(df, "ATO", None, 0), (0.09 * 1 + 0.25 * 2 + 0.09 * 3) / 0.43)
    assert metrics.true_value(df, "ATO", None, 0, ato=7.0) == 7.0
    assert metrics.true_value(df, "ATO", {"keep": np.array([True, True, False])}, 0, ato=7.0) != 7.0     # trim thì đích đổi theo


def test_ratio_table():
    s = metrics.summarize(_raw())
    rt = metrics.ratio_table(s, "estimator", ["aipw", "naive"], "ols").set_index(["n", "estimator"])
    t = s.set_index(["n", "estimator"])
    assert set(rt.index.get_level_values("estimator")) == {"aipw", "naive"}
    assert np.isclose(rt.loc[(800, "aipw"), "rmse_ratio"], t.loc[(800, "aipw"), "rmse"] / t.loc[(800, "ols"), "rmse"])


def test_plots_render_and_save(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    plots.apply_style()
    raw = _raw()
    s = metrics.summarize(raw)
    limits = pd.DataFrame({"estimator": ["ols"], "value": [0.1]})
    marks = pd.DataFrame({"estimator": ["ols", "aipw"], "n": [200, 800], "value": [0.0, 0.05]})
    figs = [plots.metric_grid(s, R=50, limits=limits),
            plots.metric_grid(s, metrics="rmse", col="estimator", marks=marks),
            plots.dot_grid(s, x="estimator", col="n", metrics=("bias", "coverage"), marks=marks),
            plots.box_grid(raw, x="n", hue="estimator"),
            plots.box_grid(raw, x="estimator", hue="estimator", facet="n", centered=False, lines={200: [(2.5, "mốc")]}),
            plots.hist_grid(raw),
            plots.heatmap(s.pivot_table(index="n", columns="estimator", values="bias"), "bias"),
            plots.heatmap_grid(s, "rmse", index="estimator", columns="n", panel="analysis", log=True)]
    rng = np.random.default_rng(1)
    x = rng.normal(size=300)
    e = 1 / (1 + np.exp(-x))
    a = rng.binomial(1, e)
    b, table = balance.rebalance(a, e, pd.DataFrame({"x": x, "z": rng.normal(size=300)}))
    df = pd.DataFrame({"X2": x, "A": a, "e": e})
    est = pd.DataFrame({"estimator": ["ols", "ow"], "est": [2.0, 2.1], "se": [0.1, 0.2], "truth": [2.0, 2.05]})
    two = pd.DataFrame({"k": ["u", "v"], "a": [0.3, 0.2], "b": [0.05, 0.01], "g": ["p", "q"]})
    figs += [plots.love_plot(table), plots.love_grid({"t1": table, "t2": table}), plots.ps_overlap(a, e),
             plots.ps_grid({(1, "c"): (a, e), (2, "c"): (a, None)}, rows=[1, 2], cols=["c"]),
             plots.ps_lines({"p": e, "q": 1 - e}), plots.overview_grid({"p": df, "q": df}),
             plots.dist_by_group(x, a), plots.dist_by_group(x, name="X1"), plots.weighted_density(x, {"tổng thể": None, "w": e}),
             plots.smd_dots(table[["smd_before", "smd_after"]], before="smd_before"),
             plots.forest(est, truth=2.0),
             plots.dumbbell(two, "k", "a", "b", ref=0.1), plots.quadrant(two, "a", "b", "k", xcut=0.25),
             plots.grouped_bars(two, x="k", hue="g", value="a"),
             plots.role_scatter(balance.role_diagnostics(role.generate("all", 500, 0), role.observed("all")),
                                role.classify_roles(role.edges("all"))),
             plots.draw_dag(role.dag("all")), plots.dag_grid({"a": role.dag("confounder"), "b": role.dag("all")})]
    for i, fig in enumerate(figs):
        assert plots.save_fig(fig, "g", f"f{i}").exists()
        plt.close(fig)


def test_save_fig_wraps_long_title(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    fig, _ = plt.subplots(figsize=(6.4, 3))
    fig.suptitle("tiêu đề " * 20 + "\ndòng hai")
    plots.save_fig(fig, "g", "t")
    lines = fig._suptitle.get_text().split("\n")
    assert len(lines) > 2 and lines[-1] == "dòng hai" and max(map(len, lines)) <= 64
    plt.close(fig)


def test_grid_rejects_ambiguous_points():
    """Hai learner chung một điểm (n, estimator) mà không tách hàng/cột thì báo lỗi thay vì vẽ đường zigzag."""
    raw = pd.concat([_raw(), _raw().assign(learner="rf")])
    with pytest.raises(ValueError):
        plots.metric_grid(metrics.summarize(raw))


def test_shared_y_axis_shows_every_panel():
    """Các ô chung trục y: giới hạn trục phải chứa điểm của mọi ô, không chỉ ô vẽ sau cùng."""
    s = pd.DataFrame({"n": [200, 800] * 2, "analysis": ["bỏ X3"] * 2 + ["đủ"] * 2, "estimator": "ols", "R": 50,
                      "coverage": [0.3, 0.05, 0.95, 0.94], "trim_drop": [0.4, 0.5, 0.0, 0.01]})
    for fig in (plots.metric_grid(s, metrics=("coverage", "trim_drop"), row="analysis"),
                plots.dot_grid(s, x="n", metrics=("coverage", "trim_drop"), col="analysis")):
        fig.canvas.draw()
        for ax in fig.axes:
            lo, hi = ax.get_ylim()
            y = np.concatenate([ln.get_ydata() for ln in ax.lines if ln.get_marker() == "o"])
            assert lo < y.min() and y.max() < hi
        plt.close(fig)


def test_density_integrates_to_one():
    """Đường mật độ: diện tích 1 kể cả khi dữ liệu dồn sát biên, và phần overlap không vượt quá 1."""
    e = np.random.default_rng(0).beta(0.5, 0.5, 5000)
    for x in (e, np.repeat([0.2, 0.7], 500)):
        grid, dens = plots._density(x, 0, 1)
        assert np.isclose(dens.sum() * (grid[1] - grid[0]), 1, atol=1e-6) and dens.min() >= 0
