"""
plots.py - Hình dùng chung cho mọi notebook (matplotlib, ảnh tĩnh). Mỗi hàm trả fig; save_fig ghi
results/<nhóm>/figures/<tên>.png. Bảng summary.csv là bản số của mọi hình.

Quy ước chung:
- Màu theo thực thể, cố định: estimator luôn cùng màu ở mọi hình (ols xanh, iptw cam, aipw ngọc, ...);
  naive là mốc tham chiếu xám, nét đứt. Nhóm khác (analysis, chiến lược, kịch bản) lấy màu theo vị trí trong
  danh sách đầy đủ truyền vào (hue_order), nên lọc bớt series không đổi màu các series còn lại.
- Mỗi series có thêm marker (và nét khi cần) nên không phụ thuộc màu; chữ luôn màu mực, không mang màu series.
- Đường tham chiếu (0, 0.95, 1, ngưỡng 0.1, giá trị thật) nét đứt xám; lưới là đường mảnh liền màu nhạt.

Nhóm hàm:
  dữ liệu một mẫu  dist_by_group, ps_overlap, ps_grid, ps_lines, overview_grid, weighted_density, love_plot,
                   love_grid, smd_dots, forest, forest_grid, role_scatter, draw_dag, dag_grid
  Monte Carlo      metric_grid (metric theo n hoặc theo tham số quét), dot_grid (so sánh kịch bản/chiến lược),
                   box_grid, hist_grid, heatmap, heatmap_grid, dumbbell, quadrant, grouped_bars
"""

from __future__ import annotations

import textwrap

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm, Normalize, TwoSlopeNorm, to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Patch
from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator

from . import config
from .balance.check import E_CUT
from .metrics import mc_band

# ------------------------------------------------------------------ màu và chữ
SURFACE, INK, INK_2, INK_3 = "#ffffff", "#191919", "#666666", "#9a9a9a"
GRID, AXIS, SHADE, LINK = "#e7e7e7", "#c2c2c2", "#f1f1f1", "#d4d4d4"
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]
LINESTYLES = ["-", (0, (5, 2)), (0, (1.2, 1.6)), (0, (6, 2, 1.2, 2))]
ORDINAL = ["#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e", "#0a2c5c"]      # thứ bậc (ít -> nhiều)
SEQUENTIAL = LinearSegmentedColormap.from_list("seq", ["#f3f8fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be",
                                                       "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list("bias", ["#ec4647", "#efefef", "#257de0"])        # âm đỏ, dương xanh
COVERAGE = LinearSegmentedColormap.from_list("coverage", ["#ec4647", "#efefef", "#9dc8f7"])    # dưới 0.95 đỏ
TREAT = {1: CATEGORICAL[0], 0: CATEGORICAL[1]}
BEFORE, AFTER = INK_3, CATEGORICAL[0]

ESTIMATOR_ORDER = ["naive", "ols", "ra", "iptw", "iptw_ht", "iptw_plugin", "aipw", "ow", "matching"]
_EST_SLOT = {"ols": 0, "iptw": 1, "aipw": 2, "ra": 3, "iptw_ht": 4, "matching": 5, "ow": 6, "iptw_plugin": 7}
LABELS = {"naive": "Naive", "ols": "OLS", "ra": "RA", "iptw": "IPTW", "iptw_ht": "IPTW (HT)",
          "iptw_plugin": "IPTW, SE plug-in", "aipw": "AIPW", "ow": "OW (ATO)", "matching": "Matching",
          "none": "không xử lý"}
ROLE_COLOR = {"confounder": CATEGORICAL[1], "instrument": CATEGORICAL[0], "precision": CATEGORICAL[5],
              "mediator": CATEGORICAL[6], "collider (hậu can thiệp)": CATEGORICAL[7],
              "collider (M-bias)": CATEGORICAL[4], "proxy của confounder": CATEGORICAL[2],
              "treatment": INK, "outcome": INK, "nhiễu": INK_3, "descendant của A": INK_3}

METRICS = {
    "bias": dict(label="Bias ± 1.96·MC-SE", ref=0.0, err="mc_se_bias"),
    "abs_bias": dict(label="|Bias|", ref=0.0),
    "emp_sd": dict(label="SD thực nghiệm", log=True, sqrt_n=True),
    "rmse": dict(label="RMSE", log=True, sqrt_n=True),
    "mean_se": dict(label="SE trung bình", log=True, sqrt_n=True),
    "se_sd_ratio": dict(label="SE / SD thực nghiệm", ref=1.0),
    "coverage": dict(label="Coverage CI 95%", ref=1 - config.ALPHA, band=True, top=1.005),
    "mean_ci_width": dict(label="Độ rộng CI 95%", log=True, sqrt_n=True),
    "failure_rate": dict(label="Tỉ lệ rep lỗi", lim=(-0.02, 1.02)),
    "treated_rate": dict(label="P(A = 1)", lim=(0, 1)),
    "e_outside": dict(label=f"Tỉ lệ ê ngoài [{E_CUT:g}, {1 - E_CUT:g}]", lim=(-0.02, None)),
    "e_min": dict(label="ê nhỏ nhất (TB)"),
    "e_max": dict(label="ê lớn nhất (TB)"),
    "max_weight": dict(label="Trọng số IPW lớn nhất", log=True),
    "ess_ratio": dict(label="ESS / n", lim=(0, 1.02)),
    "trim_drop": dict(label="Tỉ lệ bị trim", lim=(-0.02, None)),
    "kept": dict(label="Tỉ lệ quan sát giữ lại", lim=(0, 1.02)),
    "max_abs_smd_before": dict(label="max |SMD| trước", ref=0.1),
    "max_abs_smd_after": dict(label="max |SMD| sau IPW", ref=0.1),
    "omitted_smd_after": dict(label="|SMD| biến bị bỏ, sau IPW", ref=0.1),
    "empty_cell": dict(label="Tỉ lệ rep có ô rỗng", lim=(-0.02, 1.02)),
    "min_cell_count": dict(label="Ô nhỏ nhất (TB)", log=True),
    "bias_large": dict(label="Bias mẫu lớn", ref=0.0),
}


def apply_style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 160, "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.facecolor": SURFACE, "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK_2, "axes.labelsize": 9,
        "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 7,
        "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
        "xtick.color": INK_2, "ytick.color": INK_2, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
        "xtick.major.size": 3, "xtick.major.width": 0.8, "ytick.major.size": 0, "ytick.minor.size": 0,
        "legend.frameon": False, "legend.fontsize": 8.5, "legend.labelcolor": INK_2, "legend.handlelength": 2.2,
        "legend.columnspacing": 1.6, "lines.linewidth": 1.8, "lines.markersize": 6,
        "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round", "errorbar.capsize": 0,
        "figure.titlesize": 12, "figure.titleweight": "bold", "figure.constrained_layout.use": True,
        "figure.constrained_layout.h_pad": 0.06, "figure.constrained_layout.w_pad": 0.06,
        "image.cmap": "Blues",
    })


# ------------------------------------------------------------------ tiện ích
def label(v) -> str:
    """Nhãn hiển thị: tên estimator đẹp hơn; balance 'trim:0.05' -> 'trim 0.05'; số lớn có dấu phẩy."""
    if isinstance(v, str):
        return LABELS.get(v, v.replace(":", " "))
    if isinstance(v, (int, np.integer)) and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def style(value, order=None) -> dict:
    """Màu/marker cố định: estimator theo bảng cố định; giá trị khác theo vị trí trong order (danh sách đầy đủ)."""
    if value == "naive":
        return dict(color=INK_3, ls="--", marker="x")
    fixed = value in _EST_SLOT and (order is None or all(v in _EST_SLOT or v == "naive" for v in order))
    if fixed:
        i = _EST_SLOT[value]
    else:
        rest = [v for v in (order if order is not None else [value]) if v != "naive"]
        i = rest.index(value) % len(CATEGORICAL)
    return dict(color=CATEGORICAL[i], ls="-", marker=MARKERS[i])


def order_of(values, preferred=ESTIMATOR_ORDER) -> list:
    values = list(dict.fromkeys(values))
    return [v for v in preferred if v in values] + [v for v in values if v not in preferred]


def _labeler(names):
    """Nhãn hiển thị: names (nếu có giá trị đó) rồi mới tới label()."""
    return lambda v: names[v] if names and v in names else label(v)


def _subplots(*args, **kw):
    return plt.subplots(*args, layout="constrained", **kw)


def save_fig(fig, group: str, name: str):
    t = fig._suptitle   # tiêu đề dài thì xuống dòng (≈10 ký tự/inch), để không kéo rộng hình một cột
    if t is not None:
        t.set_text("\n".join(textwrap.fill(line, int(fig.get_figwidth() * 10)) for line in t.get_text().split("\n")))
    path = config.RESULTS_DIR / group / "figures" / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    return path


def _kw(st: dict, ms: float = 6) -> dict:
    """Tham số vẽ đường + marker; marker đặc có viền trắng 1px để tách khỏi đường khác."""
    m = st.get("marker", "o")
    hollow = m in ("x", "+", "_", "|", "1", "2", "3", "4")
    return dict(color=st["color"], ls=st.get("ls", "-"), marker=m, ms=ms, mfc=st["color"],
                mec=st["color"] if hollow else SURFACE, mew=1.5 if hollow else 1.0)


def _handle(text, st) -> Line2D:
    return Line2D([], [], label=text, **_kw(st))


def _spec(metric: str, labels=None) -> dict:
    spec = dict(METRICS.get(metric, {}))
    if not spec and metric.endswith("_ratio"):
        base = METRICS.get(metric[:-6], {}).get("label", metric[:-6]).split(" ±")[0]
        spec = dict(label=f"{base}: tỉ số", ref=1.0, log=True)
    spec.setdefault("label", metric)
    if labels and metric in labels:
        spec["label"] = labels[metric]
    return spec


def _n_axis(ax, ns):
    ns = sorted({int(v) for v in ns})
    ax.set_xscale("log")
    ax.set_xticks(ns, [f"{v:,}" for v in ns])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(min(ns) / 1.3, max(ns) * 1.3)


def _log_y(ax):
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5), numticks=12))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))


def _log_x(ax):
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(LogLocator(subs=(1, 2, 5), numticks=12))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))


def _ref(ax, value, vertical=False):
    kw = dict(color=INK_2, lw=0.9, ls=(0, (4, 3)), zorder=1.5)
    (ax.axvline if vertical else ax.axhline)(value, **kw)


def _legend(fig, handles, ncol=None):
    if handles:
        # hình một cột khá hẹp: số cột chú thích theo nhãn dài nhất, để chú thích không kéo rộng hình
        fit = int(fig.get_figwidth() * 11 // (max(len(h.get_label()) for h in handles) + 6))
        fig.legend(handles=handles, loc="outside lower center", ncol=max(1, min(ncol or 7, len(handles), fit)))


def _title(fig, title):
    if title:
        fig.suptitle(title, x=0.01, ha="left")


def _R(summary, R):
    if R:
        return int(R)
    return int(summary["R"].max()) if "R" in summary and len(summary) else None


def _decorate(ax, spec, R, values, vertical=False):
    """Đường tham chiếu, dải MC của coverage, thang log và giới hạn trục cho một metric."""
    if spec.get("band") and R:
        lo, hi = mc_band(spec["ref"], R)
        (ax.axvspan if vertical else ax.axhspan)(lo, hi, color=SHADE, lw=0, zorder=0)
    if "ref" in spec:
        _ref(ax, spec["ref"], vertical)
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if spec.get("log") and len(v) and (v > 0).all() and v.max() / v.min() > 3:
        (_log_x if vertical else _log_y)(ax)
    lim = spec.get("lim")
    if spec.get("top") and len(v):
        lim = (min(spec["ref"] - 0.08, v.min() - 0.03), spec["top"])
    if lim:
        (ax.set_xlim if vertical else ax.set_ylim)(*lim)


def _unique(d, keys):
    keys = [k for k in keys if k]
    if d.duplicated(keys).any():
        raise ValueError(f"Nhiều dòng cho cùng một điểm {keys}: lọc thêm (learner, balance, analysis...) hoặc dùng row/col.")


def _column(n, panel_size, extra=0.9):
    """n ô xếp dọc thành một cột: mỗi biểu đồ một hàng, đủ rộng, không ghép ngang."""
    w, h = max(panel_size[0], 6.4), panel_size[1]
    fig, axes = _subplots(n, 1, figsize=(w, h * n + extra), squeeze=False)
    return fig, list(axes[:, 0])


def _tag(row, rv, lab):
    """Nhãn giá trị của row, ghép vào đầu tiêu đề ô."""
    return f"n = {rv:,}" if row == "n" else lab(rv)


def _colspec(metrics, col, d, col_order):
    metrics = [metrics] if isinstance(metrics, str) else list(metrics)
    if col:
        if len(metrics) != 1:
            raise ValueError("col chỉ dùng với một metric.")
        return [(metrics[0], c) for c in (col_order or list(dict.fromkeys(d[col])))]
    return [(m, None) for m in metrics]


# ------------------------------------------------------------------ Monte Carlo: đường theo n / tham số
def metric_grid(summary: pd.DataFrame, metrics=("bias", "rmse", "coverage", "se_sd_ratio"), x: str = "n",
                hue: str = "estimator", row: str | None = None, col: str | None = None, hue_order=None,
                row_order=None, col_order=None, style_by: str | None = None, style_order=None, styles=None,
                R: int | None = None, limits: pd.DataFrame | None = None, marks: pd.DataFrame | None = None,
                labels=None, title: str = "", xlabel: str | None = None, panel_size=(3.3, 2.5),
                limit_label: str = "giới hạn mẫu lớn", mark_label: str = "bias mẫu lớn", names=None):
    """
    Lưới small multiples: hàng = giá trị của row, cột = metric (hoặc giá trị của col khi chỉ có một metric);
    mỗi đường một giá trị hue (màu + marker), style_by (nếu có) đổi nét. x = "n" dùng trục log với vạch đúng
    các n đã chạy; x khác (tham số quét) dùng trục tuyến tính.
    Bias có thanh ±1.96·MC-SE; RMSE/SD có đường tham chiếu ∝ 1/√n; coverage có dải 0.95 ± 2 MC-SE.
    limits: DataFrame [hue, (row), (col), value] -> đường ngang cùng màu hue trên ô bias (giới hạn mẫu lớn).
    marks:  DataFrame [hue, (row), (col), x, value] -> vạch ngắn trên ô bias tại từng x (bias tiệm cận).
    """
    lab = _labeler(names)
    d0 = summary
    hue_order = hue_order or order_of(d0[hue])
    rows = row_order or (list(dict.fromkeys(d0[row])) if row else [None])
    colspec = _colspec(metrics, col, d0, col_order)
    svals = (style_order or list(dict.fromkeys(d0[style_by]))) if style_by else [None]
    R = _R(d0, R)
    _unique(d0, [x, hue, row, col, style_by])
    fig, axes = _column(len(rows) * len(colspec), panel_size)
    share = {}   # cùng metric ở các hàng (hoặc mọi ô khi có col) dùng chung trục y để so sánh
    used = set()
    for i, rv in enumerate(rows):
        for j, (m, cv) in enumerate(colspec):
            ax, spec = axes[i * len(colspec) + j], _spec(m, labels)
            if len(rows) > 1 or col:
                key = "all" if col else m
                if key in share:
                    ax.sharey(share[key])
                else:
                    share[key] = ax
            d = d0 if rv is None else d0[d0[row] == rv]
            d = d if cv is None else d[d[col] == cv]
            for h in hue_order:
                st = (styles or {}).get(h) or style(h, hue_order)
                for k, sv in enumerate(svals):
                    g = d[d[hue] == h] if sv is None else d[(d[hue] == h) & (d[style_by] == sv)]
                    g = g.dropna(subset=[m]).sort_values(x)
                    if g.empty:
                        continue
                    kw = _kw(st)
                    if sv is not None:
                        kw["ls"] = LINESTYLES[k % len(LINESTYLES)]
                    err = spec.get("err")
                    if err and err in g and g[err].notna().any():
                        ax.errorbar(g[x], g[m], yerr=config.Z * g[err], elinewidth=1.1, **kw)
                    else:
                        ax.plot(g[x], g[m], **kw)
            if spec.get("sqrt_n") and x == "n" and len(d):
                first = d[d[x] == d[x].min()][m]
                first = first[np.isfinite(first) & (first > 0)]
                if len(first):
                    grid = np.array(sorted(d[x].unique()), float)
                    ax.plot(grid, first.min() * np.sqrt(grid[0] / grid), color=INK_3, ls=":", lw=1.3, zorder=1)
                    used.add("sqrt")
            for extra, kind in ((limits, "limit"), (marks, "mark")):
                if extra is None or m not in ("bias", "abs_bias"):
                    continue
                e = extra
                if row and row in e:
                    e = e[e[row] == rv]
                if col and col in e:
                    e = e[e[col] == cv]
                for h in hue_order:
                    eh = e[e[hue] == h] if hue in e else e.iloc[0:0]
                    if eh.empty:
                        continue
                    c = ((styles or {}).get(h) or style(h, hue_order))["color"]
                    if kind == "limit":
                        ax.axhline(float(eh["value"].iloc[0]), color=c, lw=1.2, ls=(0, (6, 2)), alpha=0.9, zorder=1.4)
                    else:
                        ax.plot(eh[x], eh["value"], ls="", marker="_", ms=13, mew=2.2, color=c, zorder=4)
                    used.add(kind)
            _decorate(ax, spec, R, d[m] if m in d else [])
            if x == "n":
                _n_axis(ax, d0[x])
            else:
                xs = sorted(d0[x].dropna().unique())
                if len(xs) <= 9:
                    ax.set_xticks(xs, [f"{v:g}" for v in xs])
            head = spec["label"] if cv is None else f"{spec['label']} · {lab(cv)}"
            ax.set_title(head if rv is None else f"{_tag(row, rv, lab)} · {head}")
            ax.set_xlabel(xlabel or ("n" if x == "n" else x))
    handles = [_handle(lab(h), (styles or {}).get(h) or style(h, hue_order)) for h in hue_order
               if (d0[hue] == h).any()]
    if style_by:
        handles += [Line2D([], [], color=INK_2, ls=LINESTYLES[k % len(LINESTYLES)], label=lab(sv))
                    for k, sv in enumerate(svals)]
    if "sqrt" in used:
        handles.append(Line2D([], [], color=INK_3, ls=":", lw=1.3, label="∝ 1/√n"))
    if any(_spec(m).get("band") for m, _ in colspec) and R:
        handles.append(Patch(color=SHADE, label=f"0.95 ± 2 MC-SE (R = {R:,})"))
    if "limit" in used:
        handles.append(Line2D([], [], color=INK_2, ls=(0, (6, 2)), lw=1.2, label=limit_label))
    if "mark" in used:
        handles.append(Line2D([], [], color=INK_2, ls="", marker="_", ms=13, mew=2.2, label=mark_label))
    _legend(fig, handles)
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ Monte Carlo: so sánh theo hàng (dot plot)
def dot_grid(summary: pd.DataFrame, y: str = "scenario", metrics=("bias", "emp_sd", "rmse"), hue: str = "estimator",
             row: str | None = None, col: str | None = None, y_order=None, hue_order=None, row_order=None,
             col_order=None, styles=None, R: int | None = None, marks: pd.DataFrame | None = None, labels=None,
             y_labels=None, title: str = "", width: float = 3.4, mark_label: str = "bias mẫu lớn", names=None):
    """
    Dot plot Cleveland: mỗi hàng của trục dọc là một giá trị y (kịch bản, chiến lược...), mỗi chấm một hue,
    các hue xếp lệch nhẹ để không chồng nhau. Bias có thanh ngang ±1.96·MC-SE; coverage có dải MC.
    Cột = metric (hoặc giá trị của col khi một metric); hàng = giá trị của row (ví dụ n).
    marks: DataFrame [y, hue, (row), (col), value] -> vạch dọc ngắn màu mực (bias tiệm cận).
    """
    lab = _labeler(names)
    d0 = summary
    hue_order = hue_order or order_of(d0[hue])
    y_order = y_order or list(dict.fromkeys(d0[y]))
    rows = row_order or (list(dict.fromkeys(d0[row])) if row else [None])
    colspec = _colspec(metrics, col, d0, col_order)
    hues = [h for h in hue_order if (d0[hue] == h).any()]
    band = 0.7 / max(len(hues), 1)
    height = max(1.6, len(y_order) * max(0.34, 0.12 * len(hues) + 0.16) + 0.7)
    R = _R(d0, R)
    _unique(d0, [y, hue, row, col])
    fig, axes = _column(len(rows) * len(colspec), (width, height))
    pos = {v: i for i, v in enumerate(y_order)}
    used = set()
    for i, rv in enumerate(rows):
        for j, (m, cv) in enumerate(colspec):
            ax, spec = axes[i * len(colspec) + j], _spec(m, labels)
            ax.grid(axis="y", visible=False)
            ax.grid(axis="x", visible=True)
            for k in range(len(y_order)):
                if k % 2 == 0:
                    ax.axhspan(k - 0.5, k + 0.5, color="#fafafa", lw=0, zorder=0)
            d = d0 if rv is None else d0[d0[row] == rv]
            d = d if cv is None else d[d[col] == cv]
            for k, h in enumerate(hues):
                st = (styles or {}).get(h) or style(h, hue_order)
                g = d[(d[hue] == h) & d[y].isin(list(pos))].dropna(subset=[m])
                if g.empty:
                    continue
                yy = g[y].map(pos).to_numpy(float) + (k - (len(hues) - 1) / 2) * band
                kw = _kw(st, ms=6.5)
                kw["ls"] = ""
                err = spec.get("err")
                if err and err in g and g[err].notna().any():
                    ax.errorbar(g[m], yy, xerr=config.Z * g[err], elinewidth=1.1, zorder=3, **kw)
                else:
                    ax.plot(g[m], yy, zorder=3, **kw)
                if marks is not None and m in ("bias", "abs_bias"):
                    e = marks[(marks[hue] == h) & marks[y].isin(list(pos))]
                    if row and row in e:
                        e = e[e[row] == rv]
                    if col and col in e:
                        e = e[e[col] == cv]
                    if len(e):
                        ye = e[y].map(pos).to_numpy(float) + (k - (len(hues) - 1) / 2) * band
                        ax.plot(e["value"], ye, ls="", marker="|", ms=11, mew=2, color=INK, zorder=4)
                        used.add("mark")
            _decorate(ax, spec, R, d[m] if m in d else [], vertical=True)
            ax.set_yticks(range(len(y_order)), [(y_labels or {}).get(v, lab(v)) for v in y_order])
            ax.set_ylim(len(y_order) - 0.5, -0.5)
            ax.spines["left"].set_visible(False)
            ax.tick_params(axis="y", length=0)
            head = spec["label"] if cv is None else f"{spec['label']} · {lab(cv)}"
            ax.set_title(head if rv is None else f"{_tag(row, rv, lab)} · {head}")
    handles = [_handle(lab(h), (styles or {}).get(h) or style(h, hue_order)) for h in hues]
    if any(_spec(m).get("band") for m, _ in colspec) and R:
        handles.append(Patch(color=SHADE, label=f"0.95 ± 2 MC-SE (R = {R:,})"))
    if "mark" in used:
        handles.append(Line2D([], [], color=INK, ls="", marker="|", ms=11, mew=2, label=mark_label))
    _legend(fig, handles)
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ Monte Carlo: phân phối ước lượng
def box_grid(raw: pd.DataFrame, x: str = "n", hue: str = "estimator", facet: str | None = None, x_order=None,
             hue_order=None, facet_order=None, ncols: int = 1, centered: bool = True, lines=None, styles=None,
             title: str = "", whis=(2.5, 97.5), panel_size=(4.2, 2.9), sharey: bool = True, names=None):
    """
    Boxplot ước lượng qua các rep hợp lệ (râu: phân vị 2.5-97.5%, chấm = trung bình). Trục x = giá trị của x,
    các hộp trong một nhóm = các hue; mỗi ô một giá trị facet.
    centered=True vẽ (ước lượng − giá trị thật của dòng) nên đúng cả khi estimand khác nhau (ATE/ATO/trim);
    centered=False vẽ ước lượng và đường giá trị thật trung bình của ô. lines: {facet: [(y, nhãn), ...]}.
    """
    lab = _labeler(names)
    ok = raw[raw["status"].eq("ok") & np.isfinite(raw["est"])].copy()
    ok["_v"] = ok["est"] - ok["truth"] if centered else ok["est"]
    hue_order = hue_order or order_of(ok[hue])
    hues = [h for h in hue_order if (ok[hue] == h).any()]
    x_order = x_order or sorted(ok[x].unique()) if x == "n" else (x_order or list(dict.fromkeys(ok[x])))
    panels = facet_order or (list(dict.fromkeys(ok[facet])) if facet else [None])
    ncols = min(ncols, len(panels))
    nrows = int(np.ceil(len(panels) / ncols))
    w, h = panel_size
    same = x == hue   # mỗi nhóm chỉ có một hộp: không dịch vị trí
    w = max(w, 6.4 if ncols == 1 else 0, 0.32 * len(x_order) * (1 if same else len(hues)) + 1.0)
    fig, axes = _subplots(nrows, ncols, figsize=(w * ncols, h * nrows + 0.9), squeeze=False, sharey=sharey)
    width = 0.6 if same else 0.8 / len(hues)
    for ax, p in zip(axes.flat, panels):
        d = ok if p is None else ok[ok[facet] == p]
        for k, hv in enumerate(hues):
            st = (styles or {}).get(hv) or style(hv, hue_order)
            c = st["color"]
            data, posn = [], []
            for i, xv in enumerate(x_order):
                v = d.loc[(d[hue] == hv) & (d[x] == xv), "_v"].to_numpy()
                if len(v):
                    data.append(v)
                    posn.append(i if same else i + (k - (len(hues) - 1) / 2) * width)
            if not data:
                continue
            ax.boxplot(data, positions=posn, widths=width * 0.78, whis=whis, showfliers=False, patch_artist=True,
                       manage_ticks=False,
                       boxprops=dict(facecolor=to_rgba(c, 0.16), edgecolor=c, lw=1.2),
                       medianprops=dict(color=c, lw=2), whiskerprops=dict(color=c, lw=1.1),
                       capprops=dict(color=c, lw=1.1))
            ax.plot(posn, [v.mean() for v in data], ls="", marker="o", ms=4.5, mfc=SURFACE, mec=c, mew=1.3, zorder=4)
        if centered:
            _ref(ax, 0.0)
        else:
            _ref(ax, float(d["truth"].mean()))
        for yv, txt in (lines or {}).get(p, []):   # nhãn nằm ở legend: chữ trong ô đè lên râu hộp
            ax.axhline(yv, color=INK_2, lw=1, ls=":")
        ax.set_xticks(range(len(x_order)), [lab(v) if not isinstance(v, (int, np.integer)) else f"{v:,}"
                                             for v in x_order])
        ax.set_xlim(-0.6, len(x_order) - 0.4)
        ax.grid(axis="x", visible=False)
        ax.set_title("" if p is None else f"{facet} = {p:,}" if isinstance(p, (int, np.integer)) else lab(p))
        ax.set_xlabel("n" if x == "n" else "")
    for ax in axes.flat[len(panels):]:
        ax.set_visible(False)
    for ax in axes[:, 0]:
        ax.set_ylabel("ước lượng − giá trị thật" if centered else "ước lượng")
    handles = [Patch(facecolor=to_rgba(((styles or {}).get(hv) or style(hv, hue_order))["color"], 0.16),
                     edgecolor=((styles or {}).get(hv) or style(hv, hue_order))["color"], label=lab(hv))
               for hv in hues]
    handles.append(Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3)),
                          label="0 = giá trị thật" if centered else "giá trị thật"))
    handles.append(Line2D([], [], ls="", marker="o", ms=4.5, mfc=SURFACE, mec=INK_2, label="trung bình"))
    for txt in dict.fromkeys(t for v in (lines or {}).values() for _, t in v):
        handles.append(Line2D([], [], color=INK_2, lw=1, ls=":", label=txt))
    _legend(fig, handles)
    _title(fig, title)
    return fig


def hist_grid(raw: pd.DataFrame, by: str = "estimator", row: str | None = "n", order=None, row_order=None,
              bins: int = 40, title: str = "", panel_size=(2.9, 2.1)):
    """Histogram ước lượng qua các rep, mỗi ô một estimator (cột) và một n (hàng); ghi bias và SD trong ô."""
    ok = raw[raw["status"].eq("ok") & np.isfinite(raw["est"])]
    order = order or order_of(ok[by])
    rows = row_order or (sorted(ok[row].unique()) if row else [None])
    fig, axes = _column(len(rows) * len(order), panel_size, extra=0.8)
    for i, rv in enumerate(rows):
        d = ok if rv is None else ok[ok[row] == rv]
        lo, hi = np.nanpercentile(d["est"], [0.5, 99.5]) if len(d) else (0, 1)
        edges = np.linspace(lo, hi, bins + 1)
        for j, h in enumerate(order):
            ax = axes[i * len(order) + j]
            if j:   # cùng n: chung trục x, y
                ax.sharex(axes[i * len(order)])
                ax.sharey(axes[i * len(order)])
            g = d[d[by] == h]
            c = style(h, order)["color"]
            if len(g):
                cnt, _ = np.histogram(g["est"], edges)   # ngoài phân vị 0.5-99.5% của hàng thì không vẽ
                ax.stairs(cnt, edges, fill=True, color=to_rgba(c, 0.18))
                ax.stairs(cnt, edges, color=c, lw=1.4)
                truth = float(g["truth"].mean())
                ax.axvline(truth, color=INK, lw=1, ls=(0, (4, 3)))
                err = g["est"] - g["truth"]
                ax.text(0.03, 0.95, f"bias {err.mean():+.3f}\nSD {g['est'].std(ddof=1):.3f}", transform=ax.transAxes,
                        va="top", fontsize=7.5, color=INK_2)
            ax.set_title(label(h) if rv is None else f"{_tag(row, rv, label)} · {label(h)}")
            ax.grid(axis="y", visible=False)
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
    _legend(fig, [Line2D([], [], color=INK, lw=1, ls=(0, (4, 3)), label="giá trị thật")])
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ bảng màu
def _norm(metric, v, log=False, center=None):
    v = v[np.isfinite(v)]
    if not len(v):
        return Normalize(0, 1), SEQUENTIAL
    if metric == "coverage":
        return TwoSlopeNorm(1 - config.ALPHA, vmin=min(v.min(), 0.5), vmax=1.0), COVERAGE
    if metric in ("bias", "bias_large") or center is not None:
        c = 0.0 if center is None else center
        lim = np.nanmax(np.abs(v - c)) or 1.0
        return TwoSlopeNorm(c, vmin=c - lim, vmax=c + lim), DIVERGING
    if log and (v > 0).all():
        return LogNorm(v.min(), v.max()), SEQUENTIAL
    return Normalize(min(0.0, v.min()), v.max()), SEQUENTIAL


def _cell_text(ax, v, norm, cmap, fmt):
    for (i, j), x in np.ndenumerate(v):
        if np.isfinite(x):
            r, g, b, _ = cmap(norm(x))
            dark = 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55
            ax.text(j, i, fmt.format(x), ha="center", va="center", fontsize=7.5, color=SURFACE if dark else INK)


def heatmap(pivot: pd.DataFrame, metric: str = "bias", ax=None, title: str = "", fmt: str | None = None,
            log: bool = False, norm=None, cmap=None, row_groups=None, cbar: bool = True):
    """
    Bảng màu có ghi số. bias: thang phân kỳ quanh 0 (âm đỏ, dương xanh); coverage: đỏ dưới 0.95, xanh nhạt trên;
    metric khác: thang một màu (log=True cho RMSE trải nhiều bậc). row_groups: số hàng mỗi nhóm (vạch trắng ngăn).
    """
    v = pivot.to_numpy(float)
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(0.85 * v.shape[1] + 2.6, 0.34 * v.shape[0] + 1.3))
    fig = ax.figure
    if norm is None:
        norm, cmap = _norm(metric, v, log)
    im = ax.imshow(np.ma.masked_invalid(v), cmap=cmap, norm=norm, aspect="auto")
    _cell_text(ax, v, norm, cmap, fmt or ("{:+.3f}" if metric in ("bias", "bias_large") else "{:.3f}"))
    ax.set_xticks(range(v.shape[1]), [label(c) for c in pivot.columns], rotation=30 if v.shape[1] > 5 else 0,
                  ha="right" if v.shape[1] > 5 else "center")
    ax.set_yticks(range(v.shape[0]), [label(r) if not isinstance(r, tuple) else " · ".join(map(label, r))
                                      for r in pivot.index])
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    for b in np.cumsum(row_groups or [])[:-1]:
        ax.axhline(b - 0.5, color=SURFACE, lw=2.5)
    ax.set_title(title or _spec(metric)["label"].split(" ±")[0])
    if own and cbar:
        fig.colorbar(im, ax=ax, shrink=0.8, pad=0.02).outline.set_visible(False)
    return fig


def heatmap_grid(summary: pd.DataFrame, value: str, index, columns: str, panel: str, index_order=None,
                 columns_order=None, panel_order=None, title: str = "", fmt: str | None = None, log: bool = False,
                 row_groups=None):
    """Một heatmap cho mỗi giá trị panel (cùng thang màu, một colorbar); hàng = index (một hoặc nhiều cột), cột = columns."""
    panels = panel_order or list(dict.fromkeys(summary[panel]))
    idx = [index] if isinstance(index, str) else list(index)
    piv = {}
    for p in panels:
        t = summary[summary[panel] == p].pivot_table(index=idx, columns=columns, values=value, sort=False)
        if index_order is not None:
            t = t.reindex(index_order)
        if columns_order is not None:
            t = t.reindex(columns=columns_order)
        piv[p] = t
    allv = np.concatenate([t.to_numpy(float).ravel() for t in piv.values()])
    norm, cmap = _norm(value, allv, log)
    nrow, ncol = max(t.shape[0] for t in piv.values()), max(t.shape[1] for t in piv.values())
    fig, axes = _subplots(len(panels), 1, figsize=(0.8 * ncol + 4.0, (0.3 * nrow + 1.1) * len(panels) + 0.6),
                             squeeze=False)
    for ax, p in zip(axes.flat, panels):
        heatmap(piv[p], value, ax=ax, title=label(p), fmt=fmt, norm=norm, cmap=cmap, row_groups=row_groups, cbar=False)
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    fig.colorbar(sm, ax=axes, shrink=0.7, pad=0.01).outline.set_visible(False)
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ so sánh hai trạng thái, phân tán, cột
def dumbbell(df: pd.DataFrame, y: str, a: str, b: str, labels=("trước", "sau"), ax=None, color=AFTER,
             ref=None, title: str = "", xlabel: str = "", y_labels=None):
    """Mỗi hàng một y: chấm rỗng = a, chấm đặc = b, nối bằng đoạn xám (ví dụ SMD trước/sau, tập cơ sở/sau khi thêm biến)."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(5.2, 0.38 * len(df) + 1.2))
    yy = np.arange(len(df))
    ax.hlines(yy, df[a], df[b], color=LINK, lw=2.4, zorder=1)
    ax.plot(df[a], yy, ls="", marker="o", ms=7, mfc=SURFACE, mec=BEFORE, mew=1.6, zorder=3, label=labels[0])
    ax.plot(df[b], yy, ls="", marker="o", ms=7, mfc=color, mec=SURFACE, mew=1, zorder=4, label=labels[1])
    if ref is not None:
        _ref(ax, ref, vertical=True)
    ax.set_yticks(yy, [(y_labels or {}).get(v, label(v)) for v in df[y]])
    ax.set_ylim(len(df) - 0.5, -0.5)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    if own:
        ax.legend(loc="best")
    return ax.figure


def quadrant(df: pd.DataFrame, x: str, y: str, text: str, xcut=None, ycut=None, notes=None, ax=None,
             xlabel: str = "", ylabel: str = "", title: str = ""):
    """Phân tán có nhãn trực tiếp và đường chia góc phần tư; notes: {(x_frac, y_frac): chú thích}."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(6.4, 4.2))
    ax.grid(axis="x", visible=True)
    ax.plot(df[x], df[y], ls="", marker="o", ms=9, mfc=CATEGORICAL[0], mec=SURFACE, mew=1.5, zorder=3)
    for _, r in df.iterrows():
        ax.annotate(label(r[text]), (r[x], r[y]), xytext=(7, 4), textcoords="offset points", fontsize=8, color=INK)
    if xcut is not None:
        _ref(ax, xcut, vertical=True)
    if ycut is not None:
        _ref(ax, ycut)
    for (fx, fy), note in (notes or {}).items():
        ax.text(fx, fy, note, transform=ax.transAxes, fontsize=8, color=INK_2,
                ha="left" if fx < 0.5 else "right", va="top" if fy > 0.5 else "bottom")
    if notes:
        ax.margins(0.2)   # chừa trống bốn góc cho chú thích góc phần tư
    ax.set_xlabel(xlabel or _spec(x)["label"])
    ax.set_ylabel(ylabel or _spec(y)["label"])
    ax.set_title(title)
    return ax.figure


def grouped_bars(df: pd.DataFrame, x: str, hue: str, value: str, ax=None, x_order=None, hue_order=None, colors=None,
                 fmt: str = "{:.3f}", title: str = "", ylabel: str = "", annotate: bool = True):
    """Cột nhóm, cột mảnh có khe trắng; số ghi trên đầu cột (ít cột nên ghi đủ)."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(5, 3.2))
    x_order = x_order or list(dict.fromkeys(df[x]))
    hue_order = hue_order or list(dict.fromkeys(df[hue]))
    width = min(0.36, 0.8 / len(hue_order))
    for k, h in enumerate(hue_order):
        c = (colors or {}).get(h) or style(h, hue_order)["color"]
        g = df[df[hue] == h].set_index(x).reindex(x_order)[value]
        xs = np.arange(len(x_order)) + (k - (len(hue_order) - 1) / 2) * width
        ax.bar(xs, g, width, color=c, edgecolor=SURFACE, lw=1.5, label=label(h), zorder=2)
        if annotate:
            for xi, v in zip(xs, g):
                if np.isfinite(v):
                    ax.annotate(fmt.format(v), (xi, v), xytext=(0, 3), textcoords="offset points", ha="center",
                                va="bottom", fontsize=7.5, color=INK)
    ax.set_xticks(range(len(x_order)), [label(v) for v in x_order])
    ax.grid(axis="x", visible=False)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.margins(y=0.12)
    if own:
        ax.legend(loc="best")
    return ax.figure


# ------------------------------------------------------------------ dữ liệu một mẫu
def _kde(x, grid):
    """KDE Gauss, băng thông Silverman với thước đo bền min(SD, IQR/1.34) để không phình khi đuôi dày."""
    x = np.asarray(x, float)
    q75, q25 = np.percentile(x, [75, 25])
    scale = min(x.std(ddof=1), (q75 - q25) / 1.34) or x.std(ddof=1) or 1.0
    h = 0.9 * scale * len(x) ** (-1 / 5)
    out = np.zeros_like(grid)
    for i in range(0, len(grid), 200):
        z = (grid[i:i + 200, None] - x[None, :]) / h
        out[i:i + 200] = np.exp(-0.5 * z ** 2).sum(1)
    return out / (len(x) * h * np.sqrt(2 * np.pi))


def dist_by_group(x, a=None, ax=None, bins: int = 50, title: str = "", xlabel: str = "", kde: bool = True,
                  clip=(0.5, 99.5), edges=None):
    """Mật độ một biến: không có a -> một histogram + KDE; có a -> hai histogram chồng (A=1 xanh, A=0 cam)."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(4, 2.6))
    x = np.asarray(x, float)
    if edges is None:
        lo, hi = np.percentile(x, clip)
        edges = np.linspace(lo, hi, bins + 1)
    groups = [(None, CATEGORICAL[0])] if a is None else [(1, TREAT[1]), (0, TREAT[0])]
    for t, c in groups:
        v = x if t is None else x[np.asarray(a) == t]
        dens, _ = np.histogram(v, edges, density=True)
        ax.stairs(dens, edges, fill=True, color=to_rgba(c, 0.16))
        ax.stairs(dens, edges, color=c, lw=1.3 if t is None and kde else 1.6,
                  label=None if t is None else f"A = {t}")
        if kde and t is None:
            grid = np.linspace(edges[0], edges[-1], 300)
            ax.plot(grid, _kde(v, grid), color=INK, lw=1.2)
    ax.set_xlim(edges[0], edges[-1])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    return ax.figure


PS_HANDLES = [Patch(facecolor=to_rgba(TREAT[1], 0.55), edgecolor=TREAT[1], label="A = 1 (phía trên)"),
              Patch(facecolor=to_rgba(TREAT[0], 0.55), edgecolor=TREAT[0], label="A = 0 (phía dưới)"),
              Patch(color=SHADE, label=f"ê < {E_CUT:g} hoặc ê > {1 - E_CUT:g}")]


def ps_overlap(a, e, ax=None, title: str = "", bins: int = 40, stats: bool = True, xlabel: str = "ê(X)"):
    """Histogram mật độ của e đối xứng: A=1 phía trên, A=0 phía dưới; tô xám vùng e cực đoan; ghi ESS/n và max w."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(4.4, 2.8))
    ax.axvspan(0, E_CUT, color=SHADE, lw=0, zorder=0)
    ax.axvspan(1 - E_CUT, 1, color=SHADE, lw=0, zorder=0)
    ax.grid(False)
    if e is None:
        ax.text(0.5, 0.5, "PS lỗi", transform=ax.transAxes, ha="center", va="center", color=INK_2)
        ax.set_yticks([])
    else:
        a, e = np.asarray(a), np.asarray(e, float)
        edges = np.linspace(0, 1, bins + 1)
        for t, sign in ((1, 1), (0, -1)):
            dens, _ = np.histogram(e[a == t], edges, density=True)
            ax.bar(edges[:-1], sign * dens, width=np.diff(edges), align="edge", color=to_rgba(TREAT[t], 0.55),
                   edgecolor=SURFACE, lw=0.6, zorder=2)
            ax.stairs(sign * dens, edges, baseline=0, color=TREAT[t], lw=1.1, zorder=3)
        ax.axhline(0, color=INK_2, lw=0.8, zorder=4)
        top = np.abs(ax.get_ylim()).max()
        ax.set_ylim(-top, top)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{abs(v):g}"))
        if stats and np.all((e > 0) & (e < 1)):
            w = a / e + (1 - a) / (1 - e)
            ess = w.sum() ** 2 / (w @ w) / len(w)
            ax.text(0.03, 0.96, f"ESS/n = {ess:.0%}\nmax w = {w.max():,.0f}", transform=ax.transAxes, va="top",
                    fontsize=7.5, color=INK_2)
    ax.set_xlim(0, 1)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    if own:
        ax.legend(handles=PS_HANDLES, loc="upper right", fontsize=7.5)
    return ax.figure


def ps_grid(fits: dict, rows, cols, row_label=None, col_label=None, title: str = "", panel_size=(3.0, 2.0),
            xlabel: str = "ê(X)"):
    """fits[(row, col)] = (a, e). Lưới ps_overlap: hàng = rows (ví dụ n), cột = cols (ví dụ analysis)."""
    fig, axes = _column(len(rows) * len(cols), panel_size)
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            a, e = fits.get((r, c), (None, None))
            ps_overlap(a, e, ax=axes[i * len(cols) + j], title=f"{(row_label or label)(r)} · {(col_label or label)(c)}",
                       xlabel=xlabel)
    _legend(fig, PS_HANDLES, ncol=3)
    _title(fig, title)
    return fig


def ps_lines(es: dict, ax=None, title: str = "", ordinal: bool = True, bins: int = 40, xlabel: str = "e(X)"):
    """Mật độ e của nhiều kịch bản trên cùng trục (đường bậc thang); ordinal=True dùng thang một màu theo thứ tự."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(5, 3))
    edges = np.linspace(0, 1, bins + 1)
    keys = list(es)
    for k, name in enumerate(keys):
        c = ORDINAL[k % len(ORDINAL)] if ordinal else style(name, keys)["color"]
        dens, _ = np.histogram(es[name], edges, density=True)
        ax.stairs(dens, edges, color=c, lw=1.6, label=label(name))
    ax.set_xlim(0, 1)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    if own:
        ax.legend(loc="best")
    return ax.figure


def overview_grid(dfs: dict, covariate: str = "X2", e_col: str = "e", title: str = "", panel_size=(2.7, 1.9)):
    """Hai hàng cho mỗi kịch bản (cột): phân phối covariate theo nhóm điều trị và e(X) thật theo nhóm."""
    names = list(dfs)
    allx = np.concatenate([d[covariate].to_numpy(float) for d in dfs.values()])
    lo, hi = np.percentile(allx, [0.5, 99.5])
    edges = np.linspace(lo, hi, 50)
    fig, axes = _column(2 * len(names), panel_size, extra=1.0)
    k = len(names)   # nửa trên: phân phối covariate của mọi kịch bản; nửa dưới: e(X) thật
    for j, name in enumerate(names):
        d = dfs[name]
        dist_by_group(d[covariate], d["A"], ax=axes[j], edges=edges, kde=False, xlabel=covariate,
                      title=f"{label(name)} · phân phối {covariate} theo nhóm")
        ps_overlap(d["A"], d[e_col], ax=axes[k + j], stats=False, xlabel="e(X) thật",
                   title=f"{label(name)} · e(X) thật theo nhóm")
        if j:
            axes[j].sharex(axes[0])
    _legend(fig, [Patch(facecolor=to_rgba(TREAT[1], 0.3), edgecolor=TREAT[1], label="A = 1"),
                  Patch(facecolor=to_rgba(TREAT[0], 0.3), edgecolor=TREAT[0], label="A = 0"),
                  PS_HANDLES[2]], ncol=3)
    _title(fig, title)
    return fig


def weighted_density(x, weights: dict, ax=None, bins=None, title: str = "", xlabel: str = "", colors=None):
    """Mật độ của x dưới nhiều bộ trọng số: khóa đầu tiên (thường là tổng thể, w=None) tô nền, các khóa sau là đường."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(4.6, 3))
    x = np.asarray(x, float)
    if bins is None:
        lo, hi = np.percentile(x, [0.5, 99.5])
        bins = np.linspace(lo, hi, 60)
    for k, (name, w) in enumerate(weights.items()):
        dens, _ = np.histogram(x, bins, weights=w, density=True)
        if k == 0:
            ax.stairs(dens, bins, fill=True, color="#dcdcdc", label=name)
        else:
            ax.stairs(dens, bins, color=(colors or {}).get(name, CATEGORICAL[k - 1]), lw=2, label=name)
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    ax.grid(axis="y", visible=False)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    if own:
        ax.legend(loc="best")
    return ax.figure


LOVE_HANDLES = [Line2D([], [], ls="", marker="o", ms=7, mfc=SURFACE, mec=BEFORE, mew=1.6, label="trước gán trọng số"),
                Line2D([], [], ls="", marker="o", ms=7, mfc=AFTER, mec=SURFACE, label="sau IPW"),
                Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3)), label="ngưỡng 0.1")]


def love_plot(table: pd.DataFrame, ax=None, title: str = "", threshold: float = 0.1, xmax=None):
    """
    |SMD| từng biến trước (rỗng) và sau IPW (đặc), sắp theo |SMD| trước. Cột in_model (nếu có) = False
    đánh dấu biến không có trong mô hình PS (chỉ mô phỏng mới đo được).
    """
    t = table.copy()
    t["_b"] = t["smd_before"].astype(float).abs()
    t = t.sort_values("_b", ascending=False)
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(4.8, 0.36 * len(t) + 1.3))
    yy = np.arange(len(t))
    after = t["smd_after"].astype(float).abs() if "smd_after" in t else None
    if after is not None:
        ax.hlines(yy, t["_b"], after, color=LINK, lw=2.4, zorder=1)
    ax.plot(t["_b"], yy, ls="", marker="o", ms=7, mfc=SURFACE, mec=BEFORE, mew=1.6, zorder=3)
    if after is not None:
        ax.plot(after, yy, ls="", marker="o", ms=7, mfc=AFTER, mec=SURFACE, mew=1, zorder=4)
    _ref(ax, threshold, vertical=True)
    names = [f"{c} (không ở mô hình)" if ("in_model" in t and not t.loc[c, "in_model"]) else str(c) for c in t.index]
    ax.set_yticks(yy, names)
    ax.set_ylim(len(t) - 0.5, -0.5)
    hi = np.nanmax(np.r_[t["_b"].to_numpy(), after.to_numpy() if after is not None else [], threshold * 1.5])
    ax.set_xlim(0, xmax or hi * 1.1)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("|SMD|")
    ax.set_title(title)
    if own:
        ax.legend(handles=LOVE_HANDLES, loc="lower right", fontsize=7.5)
    return ax.figure


def love_grid(tables: dict, ncols: int = 1, title: str = "", panel_width: float = 6.0, sharex: bool = True):
    """Nhiều love plot (ví dụ mỗi kịch bản hoặc mỗi analysis một ô) cùng trục |SMD|."""
    keys = list(tables)
    ncols = min(ncols, len(keys))
    nrows = int(np.ceil(len(keys) / ncols))
    nvar = max(len(t) for t in tables.values())
    xmax = None
    if sharex:
        xmax = 1.1 * max(np.nanmax(np.abs(t[[c for c in ("smd_before", "smd_after") if c in t]].to_numpy(float)))
                         for t in tables.values())
        xmax = max(xmax, 0.15)
    fig, axes = _subplots(nrows, ncols, figsize=(panel_width * ncols, (0.34 * nvar + 0.9) * nrows + 0.8),
                             squeeze=False)
    for ax, k in zip(axes.flat, keys):
        love_plot(tables[k], ax=ax, title=label(k), xmax=xmax)
    for ax in axes.flat[len(keys):]:
        ax.set_visible(False)
    _legend(fig, LOVE_HANDLES, ncol=3)
    _title(fig, title)
    return fig


def smd_dots(smd: pd.DataFrame, ax=None, title: str = "", threshold: float = 0.1, order=None, before: str | None = None):
    """
    |SMD| của từng biến (hàng) dưới nhiều cách gán trọng số (cột của smd). Cột before (nếu có) vẽ chấm rỗng xám;
    các cột còn lại theo màu của order (danh sách đầy đủ).
    """
    cols = [c for c in smd.columns if c != before]
    order = order or cols
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(6.2, 0.42 * len(smd) * max(1, len(cols) / 3) + 1.4))
    series = ([before] if before else []) + cols
    band = 0.72 / len(series)
    for k, c in enumerate(series):
        yy = np.arange(len(smd)) + (k - (len(series) - 1) / 2) * band
        v = smd[c].astype(float).abs()
        if c == before:
            ax.plot(v, yy, ls="", marker="o", ms=6.5, mfc=SURFACE, mec=BEFORE, mew=1.5, label=label(c), zorder=3)
        else:
            kw = _kw(style(c, order), ms=6.5)
            kw["ls"] = ""
            ax.plot(v, yy, label=label(c), zorder=3, **kw)
    _ref(ax, threshold, vertical=True)
    ax.set_yticks(range(len(smd)), [str(i) for i in smd.index])
    ax.set_ylim(len(smd) - 0.5, -0.5)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("|SMD|")
    ax.set_title(title)
    if own:
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=7.5)   # ngoài ô: trong ô đè lên điểm
    return ax.figure


def forest(est: pd.DataFrame, ax=None, truth: float | None = None, title: str = "", order=None):
    """Ước lượng ± 1.96·SE trên một mẫu, mỗi hàng một estimator; vạch đen = giá trị thật của estimand từng hàng."""
    order = order or order_of(est["estimator"])
    t = est.set_index("estimator").reindex(order)
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(4.6, 0.36 * len(t) + 1.2))
    for i, (m, r) in enumerate(t.iterrows()):
        st = style(m, order)
        if np.isfinite(r.get("se", np.nan)):
            ax.hlines(i, r["est"] - config.Z * r["se"], r["est"] + config.Z * r["se"], color=st["color"], lw=2.2)
        kw = _kw(st, ms=7)
        kw["ls"] = ""
        ax.plot([r["est"]], [i], zorder=3, **kw)
        if "truth" in r and np.isfinite(r["truth"]) and (truth is None or abs(r["truth"] - truth) > 1e-9):
            ax.plot([r["truth"]], [i], ls="", marker="|", ms=12, mew=2, color=INK, zorder=4)
    if truth is not None:
        _ref(ax, truth, vertical=True)
    ax.set_yticks(range(len(t)), [label(m) for m in t.index])
    ax.set_ylim(len(t) - 0.5, -0.5)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("ước lượng ± 1.96·SE")
    ax.set_title(title)
    return ax.figure


def forest_grid(ests: dict, truth: float | None = None, ncols: int = 1, title: str = "", order=None,
                panel_width: float = 6.0):
    """ests[tên ô] = DataFrame estimator, est, se, truth. Mỗi ô một forest; cùng trục x."""
    keys = list(ests)
    ncols = min(ncols, len(keys))
    nrows = int(np.ceil(len(keys) / ncols))
    nest = max(len(e) for e in ests.values())
    fig, axes = _subplots(nrows, ncols, figsize=(panel_width * ncols, (0.3 * nest + 0.9) * nrows + 0.8),
                             squeeze=False, sharex=True)
    for ax, k in zip(axes.flat, keys):
        forest(ests[k], ax=ax, truth=truth, title=label(k), order=order)
    for ax in axes.flat[len(keys):]:
        ax.set_visible(False)
    handles = [Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3)), label="ATE thật")]
    if any(("truth" in e) and truth is not None and (e["truth"] - truth).abs().max() > 1e-9 for e in ests.values()):
        handles.append(Line2D([], [], color=INK, ls="", marker="|", ms=12, mew=2, label="giá trị thật của estimand (OW: ATO)"))
    _legend(fig, handles, ncol=2)
    _title(fig, title)
    return fig


def role_scatter(table: pd.DataFrame, roles: dict, ax=None, title: str = "", x: str = "smd_A", y: str = "corr_XY_A"):
    """Mỗi biến quan sát một chấm: liên quan với A (SMD) và với Y sau khi bỏ A (tương quan riêng); màu = vai trò thật."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(6.4, 4.4))
    ax.grid(axis="x", visible=True)
    for v in (-0.1, 0.1):
        _ref(ax, v, vertical=True)
        _ref(ax, v)
    seen = {}
    for name, r in table.iterrows():
        role = roles.get(name, "nhiễu")
        c = ROLE_COLOR.get(role, INK_3)
        ax.plot(r[x], r[y], ls="", marker="o", ms=10, mfc=c, mec=SURFACE, mew=1.5, zorder=3)
        ax.annotate(name, (r[x], r[y]), xytext=(8, 5), textcoords="offset points", fontsize=8.5, color=INK)
        seen[role] = c
    ax.set_xlabel("SMD của X giữa A = 1 và A = 0 (liên quan A)")
    ax.set_ylabel("tương quan riêng X–Y sau khi bỏ A (liên quan Y)")
    ax.set_title(title)
    ax.legend(handles=[Line2D([], [], ls="", marker="o", ms=8, mfc=c, mec=SURFACE, label=r) for r, c in seen.items()],
              loc="best", fontsize=7.5)
    return ax.figure


def draw_dag(dag: dict, ax=None, title: str = "", show_roles: bool = True):
    """DAG từ simulate.role.dag(): màu nút = vai trò (classify_roles), viền đứt = không quan sát, số trên cạnh = hệ số."""
    own = ax is None
    if own:
        fig, ax = _subplots(figsize=(6, 5))
    nodes, roles = dag["nodes"], dag.get("roles", {})
    pos = {k: v["pos"] for k, v in nodes.items()}
    for s, d, c in dag["edges"]:
        (x0, y0), (x1, y1) = pos[s], pos[d]
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=11, lw=1.2, color=INK_2,
                                     shrinkA=17, shrinkB=17, connectionstyle="arc3,rad=0.06", zorder=1))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, f"{c:g}", fontsize=7, color=INK_2, ha="center", va="center", zorder=2,
                bbox=dict(boxstyle="round,pad=0.15", fc=SURFACE, ec="none"))
    for k, v in nodes.items():
        c = ROLE_COLOR.get(roles.get(k, ""), INK_3) if show_roles else INK_2
        ax.scatter(*pos[k], s=950, color=to_rgba(c, 0.14), edgecolor=c, lw=1.6, ls="--" if v["latent"] else "-",
                   zorder=3)
        ax.text(*pos[k], k, ha="center", va="center", fontsize=9, fontweight="bold", color=INK, zorder=4)
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    ax.set_xlim(min(xs) - 0.9, max(xs) + 0.9)
    ax.set_ylim(min(ys) - 0.9, max(ys) + 0.9)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(textwrap.fill(title, 42), fontsize=9, loc="center")
    return ax.figure


def dag_grid(dags: dict, ncols: int = 1, title: str = "", panel=(6.0, 4.6)):
    """dags[tiêu đề] = role.dag(...). Lưới DAG kèm chú giải màu vai trò."""
    keys = list(dags)
    ncols = min(ncols, len(keys))
    nrows = int(np.ceil(len(keys) / ncols))
    fig, axes = _subplots(nrows, ncols, figsize=(panel[0] * ncols, panel[1] * nrows + 0.8), squeeze=False)
    seen = {}
    for ax, k in zip(axes.flat, keys):
        draw_dag(dags[k], ax=ax, title=k)
        for v, r in dags[k].get("roles", {}).items():
            if r not in ("treatment", "outcome"):
                seen[r] = ROLE_COLOR.get(r, INK_3)
    for ax in axes.flat[len(keys):]:
        ax.set_visible(False)
    handles = [Line2D([], [], ls="", marker="o", ms=10, mfc=to_rgba(c, 0.14), mec=c, mew=1.6, label=r)
               for r, c in seen.items()]
    handles.append(Line2D([], [], ls="", marker="o", ms=10, mfc=SURFACE, mec=INK_3, mew=1.6, label="không quan sát (viền đứt)"))
    _legend(fig, handles, ncol=min(len(handles), 5))
    _title(fig, title)
    return fig
