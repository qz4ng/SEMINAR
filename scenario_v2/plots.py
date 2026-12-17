"""
plots.py - Hình dùng chung cho mọi notebook. Mỗi hàm trả fig; save_fig ghi results/<nhóm>/figures/<tên>.png.
Màu theo thực thể, thứ tự cố định (không đổi khi lọc bớt series); naive là mốc tham chiếu xám, nét đứt.
Mỗi series có thêm marker riêng để không phụ thuộc màu; bảng summary.csv là bản số của mọi hình.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import NullLocator

from . import config
from .metrics import mc_band

INK, INK_2, INK_3, GRID = "#191919", "#666666", "#8a8986", "#e9e8e4"
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
MARKERS = "os^DvP*X"
ESTIMATOR_ORDER = ["ols", "ra", "iptw", "iptw_ht", "aipw", "ow", "matching"]
DIVERGING = LinearSegmentedColormap.from_list("bias", ["#ec4647", "#f0efec", "#257de0"])
COVERAGE = LinearSegmentedColormap.from_list("coverage", ["#ec4647", "#f0efec", "#9ec5f4"])
REF = {"bias": 0.0, "coverage": 1 - config.ALPHA, "se_sd_ratio": 1.0}


def apply_style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 150, "font.size": 9,
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c3c2b7",
        "axes.labelcolor": INK_2, "text.color": INK, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.titlesize": 10, "axes.titleweight": "semibold", "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": .6, "legend.frameon": False, "lines.linewidth": 2, "lines.markersize": 6,
        "figure.facecolor": "white", "savefig.facecolor": "white",
    })


def style(value, order) -> dict:
    """Màu/marker cố định theo vị trí của value trong order; 'naive' luôn là mốc xám nét đứt."""
    if value == "naive":
        return dict(color=INK_3, ls="--", marker="x")
    i = list(order).index(value) % len(CATEGORICAL)
    return dict(color=CATEGORICAL[i], ls="-", marker=MARKERS[i])


def order_of(values, preferred=ESTIMATOR_ORDER) -> list:
    values = list(dict.fromkeys(values))
    return [v for v in preferred if v in values] + [v for v in values if v not in preferred]


def save_fig(fig, group: str, name: str):
    path = config.RESULTS_DIR / group / "figures" / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    return path


def style_n_axis(ax, ns):
    ns = sorted(set(int(v) for v in ns))
    ax.set_xscale("log")
    ax.set_xticks(ns)
    ax.set_xticklabels([f"{v:,}" for v in ns])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(min(ns) / 1.25, max(ns) * 1.25)


def metric_vs_n(summary: pd.DataFrame, metric: str, hue: str = "estimator", facet: str = "scenario",
                order=None, ncols: int = 4, R: int | None = None):
    """Small multiples: metric theo n, mỗi ô một giá trị của facet, mỗi đường một giá trị của hue."""
    order = order or order_of(summary[hue])
    panels = list(dict.fromkeys(summary[facet])) if facet else [None]
    ncols = min(ncols, len(panels))
    nrows = int(np.ceil(len(panels) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.4 * ncols, 2.7 * nrows), squeeze=False, sharey=True)
    for ax, p in zip(axes.flat, panels):
        d = summary if p is None else summary[summary[facet] == p]
        for h in order:
            g = d[d[hue] == h].sort_values("n")
            if len(g):
                ax.plot(g["n"], g[metric], label=str(h), **style(h, order))
        if metric in REF:
            ax.axhline(REF[metric], color=INK_2, lw=.8)
        if metric == "coverage" and R:
            ax.axhspan(*mc_band(1 - config.ALPHA, R), color=GRID, zorder=0)
        style_n_axis(ax, d["n"])
        ax.set_title("" if p is None else str(p))
        ax.set_xlabel("n")
    for ax in axes.flat[len(panels):]:
        ax.set_visible(False)
    axes[0, 0].set_ylabel(metric)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=min(len(labels), 8), bbox_to_anchor=(.5, 1.04))
    fig.tight_layout()
    return fig


def box_estimates(raw: pd.DataFrame, by: str = "estimator", facet: str = "n", order=None):
    """Phân phối est - truth qua các rep (dòng hợp lệ), mỗi ô một giá trị facet."""
    ok = raw[raw["status"].eq("ok") & np.isfinite(raw["est"])]
    order = order or order_of(ok[by])
    panels = list(dict.fromkeys(ok[facet]))
    fig, axes = plt.subplots(1, len(panels), figsize=(max(3.2, .55 * len(order)) * len(panels), 3), squeeze=False,
                             sharey=True)
    for ax, p in zip(axes.flat, panels):
        d = ok[ok[facet] == p]
        data = [(d.loc[d[by] == h, "est"] - d.loc[d[by] == h, "truth"]).to_numpy() for h in order]
        bp = ax.boxplot(data, widths=.55, patch_artist=True, showfliers=False)
        for patch, h in zip(bp["boxes"], order):
            patch.set(facecolor=style(h, order)["color"], alpha=.35, edgecolor=style(h, order)["color"])
        ax.set_xticks(range(1, len(order) + 1), [str(h) for h in order], rotation=45, ha="right")
        ax.axhline(0, color=INK_2, lw=.8)
        ax.set_title(f"{facet} = {p}")
    axes[0, 0].set_ylabel("est − truth")
    fig.tight_layout()
    return fig


def love_plot(table: pd.DataFrame, threshold: float = 0.1, ax=None):
    """|SMD| trước và sau gán trọng số (bảng từ balance.balance_table)."""
    t = table.iloc[::-1]
    fig, ax = (ax.figure, ax) if ax is not None else plt.subplots(figsize=(4.5, .3 * len(t) + 1))
    y = np.arange(len(t))
    ax.scatter(t["smd_before"].astype(float).abs(), y, marker="o", facecolors="none", edgecolors=INK_3,
               s=40, label="trước")
    if "smd_after" in t:
        ax.scatter(t["smd_after"].astype(float).abs(), y, marker="o", color=CATEGORICAL[0], s=40, label="sau")
    ax.axvline(threshold, color=INK_2, lw=.8, ls="--")
    ax.set_yticks(y, t.index)
    ax.set_xlabel("|SMD|")
    ax.legend(loc="lower right")
    return fig


def ps_overlap(a, e, ax=None, bins: int = 40, title: str = ""):
    """Phân phối e theo nhóm điều trị."""
    fig, ax = (ax.figure, ax) if ax is not None else plt.subplots(figsize=(4.2, 2.8))
    edges = np.linspace(0, 1, bins + 1)
    for t, c, lab in ((1, CATEGORICAL[0], "A = 1"), (0, CATEGORICAL[1], "A = 0")):
        ax.hist(e[a == t], bins=edges, density=True, histtype="step", color=c, lw=2, label=lab)
    ax.set_xlabel("e(X)")
    ax.set_ylabel("mật độ")
    ax.set_title(title)
    ax.legend()
    return fig


def heatmap(pivot: pd.DataFrame, metric: str = "bias", ax=None, fmt: str = "{:.2f}"):
    """Bảng màu: bias dùng thang phân kỳ quanh 0, coverage dùng thang quanh 0.95; ô có ghi số."""
    fig, ax = (ax.figure, ax) if ax is not None else plt.subplots(
        figsize=(.8 * pivot.shape[1] + 2, .4 * pivot.shape[0] + 1))
    v = pivot.to_numpy(float)
    if metric == "coverage":
        norm, cmap = TwoSlopeNorm(REF["coverage"], vmin=min(np.nanmin(v), .5), vmax=1.0), COVERAGE
    else:
        lim = np.nanmax(np.abs(v - REF.get(metric, 0))) or 1.0
        c = REF.get(metric, 0)
        norm, cmap = TwoSlopeNorm(c, vmin=c - lim, vmax=c + lim), DIVERGING
    ax.imshow(v, cmap=cmap, norm=norm, aspect="auto")
    for (i, j), x in np.ndenumerate(v):
        if np.isfinite(x):
            ax.text(j, i, fmt.format(x), ha="center", va="center", fontsize=8, color=INK)
    ax.set_xticks(range(v.shape[1]), [str(c) for c in pivot.columns], rotation=45, ha="right")
    ax.set_yticks(range(v.shape[0]), [str(r) for r in pivot.index])
    ax.grid(False)
    ax.set_title(metric)
    return fig


def draw_dag(dag: dict, ax=None, title: str = ""):
    """DAG từ simulate.role.dag(): biến ẩn viền đứt, cạnh ghi hệ số."""
    fig, ax = (ax.figure, ax) if ax is not None else plt.subplots(figsize=(6.5, 5))
    nodes = dag["nodes"]
    for s, d, c in dag["edges"]:
        (x0, y0), (x1, y1) = nodes[s]["pos"], nodes[d]["pos"]
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="-|>", color=INK_2, lw=1.2, shrinkA=22, shrinkB=22))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, f"{c:g}", fontsize=7, color=INK_2, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=.15", fc="white", ec="none"))
    for v, info in nodes.items():
        x, y = info["pos"]
        main = v in ("A", "Y")
        ax.text(x, y, info["label"] if not main else v, ha="center", va="center", fontsize=8,
                bbox=dict(boxstyle="round,pad=.4", fc="white",
                          ec=CATEGORICAL[0] if main else INK_2, lw=1.5 if main else 1,
                          ls="--" if info["latent"] else "-"))
    ax.set_axis_off()
    ax.set_title(title)
    ax.margins(.15)
    return fig
