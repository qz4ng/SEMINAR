import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scenario_v2 import balance, config, metrics, plots
from scenario_v2.simulate import role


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


def test_plots_render_and_save(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    plots.apply_style()
    s = metrics.summarize(_raw())
    figs = [plots.metric_vs_n(s, "coverage", R=50), plots.box_estimates(_raw()),
            plots.heatmap(s.pivot_table(index="n", columns="estimator", values="bias"), "bias")]
    rng = np.random.default_rng(1)
    x = rng.normal(size=300)
    e = 1 / (1 + np.exp(-x))
    a = rng.binomial(1, e)
    b, table = balance.rebalance(a, e, pd.DataFrame({"x": x, "z": rng.normal(size=300)}))
    figs += [plots.love_plot(table), plots.ps_overlap(a, e), plots.draw_dag(role.dag("all"))]
    for i, fig in enumerate(figs):
        assert plots.save_fig(fig, "g", f"f{i}").exists()
        plt.close(fig)
