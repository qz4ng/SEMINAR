"""
plots.py - Hình dùng chung cho mọi notebook (matplotlib, ảnh tĩnh). Mỗi hàm trả fig; save_fig ghi
results/<nhóm>/figures/<tên>.png. Bảng summary.csv là bản số của mọi hình.

Quy ước chung:
- Màu theo thực thể, cố định: estimator luôn cùng màu ở mọi hình (ols xanh, iptw cam, aipw ngọc, ...); naive là mốc
  tham chiếu xám, nét đứt. Nhóm khác (analysis, chiến lược, kịch bản) lấy màu theo vị trí trong danh sách đầy đủ
  truyền vào (hue_order), nên lọc bớt series không đổi màu các series còn lại.
- Mọi series dùng chung chấm tròn, phân biệt bằng màu. A = 1 xanh lá, A = 0 cam; trước cân bằng xanh dương, sau đỏ.
- Tiêu đề căn giữa; tên trục đậm, chữ trên trục màu đen; chữ không mang màu series.
- Đường tham chiếu (0, 0.95, 1, ngưỡng 0.1, giá trị thật) nét đứt xám; lưới là đường mảnh màu nhạt.

Nhóm hàm (hàm có tham số ax vẽ được vào ô có sẵn; không truyền ax thì tự tạo hình riêng kèm chú thích):
  dữ liệu một mẫu  dist_by_group, ps_overlap, ps_grid, ps_lines, overview_grid, weighted_density, love_plot,
                   love_grid, smd_dots, forest, role_scatter, draw_dag, dag_grid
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
from scipy.ndimage import gaussian_filter1d

from . import config
from .balance.check import E_CUT
from .metrics import mc_band

# ------------------------------------------------------------------ màu và chữ
SURFACE, INK, INK_2, INK_3 = "#ffffff", "#000000", "#4d4d4d", "#9a9a9a"
GRID, AXIS, SHADE, LINK = "#e7e7e7", "#c2c2c2", "#f1f1f1", "#d4d4d4"
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
               "#7a3b12", "#13294b", "#b0189a", "#12c4e8"]
LINESTYLES = ["-", (0, (5, 2)), (0, (1.2, 1.6)), (0, (6, 2, 1.2, 2))]
ORDINAL = ["#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e", "#0a2c5c"]      # thứ bậc (ít -> nhiều)
SEQUENTIAL = LinearSegmentedColormap.from_list("seq", ["#f3f8fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be",
                                                       "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list("bias", ["#ec4647", "#efefef", "#257de0"])        # âm đỏ, dương xanh
COVERAGE = LinearSegmentedColormap.from_list("coverage", ["#ec4647", "#efefef", "#9dc8f7"])    # dưới 0.95 đỏ
TREAT, OVERLAP = {1: CATEGORICAL[5], 0: CATEGORICAL[1]}, "#aaa352"    # A = 1 xanh lá, A = 0 cam, phần chung màu ô liu
BEFORE, AFTER = CATEGORICAL[0], CATEGORICAL[7]                        # trước cân bằng xanh dương, sau đỏ
HIST, RED = "#87ceeb", "#d62728"                                      # cột histogram một biến, đường mật độ

ESTIMATOR_ORDER = ["naive", "ols", "ra", "iptw", "iptw_ht", "iptw_plugin", "aipw", "tmle", "dml_plr", "causal_forest",
                   "bcf", "ow", "matching"]
_EST_SLOT = {"ols": 0, "iptw": 1, "aipw": 2, "ra": 3, "iptw_ht": 4, "matching": 5, "ow": 6, "iptw_plugin": 7,
             "tmle": 8, "dml_plr": 9, "causal_forest": 10, "bcf": 11}
LABELS = {"naive": "Naive", "ols": "OLS", "ra": "RA", "iptw": "IPTW", "iptw_ht": "IPTW (HT)",
          "iptw_plugin": "IPTW, SE plug-in", "aipw": "AIPW", "ow": "OW (ATO)", "matching": "Matching",
          "tmle": "TMLE", "dml_plr": "DML-PLR", "causal_forest": "Causal Forest", "bcf": "BCF",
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
    "rmse_e": dict(label="RMSE của ê so với e thật"),
    "rmse_mu": dict(label="RMSE của μ̂ so với μ thật"),
    "bias_large": dict(label="Bias mẫu lớn", ref=0.0),
}


def apply_style():
    """
    Đặt style matplotlib chung cho mọi hình: nền trắng, tiêu đề đậm căn giữa, tên trục đậm, chữ và số trên trục màu đen.
    Gọi một lần ở ô cài đặt của notebook, trước khi vẽ.
    """
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 160, "figure.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.facecolor": SURFACE, "font.family": "DejaVu Sans", "font.size": 9, "text.color": INK,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK, "axes.labelsize": 9,
        "axes.labelweight": "bold",
        "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "center", "axes.titlepad": 7,
        "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
        "xtick.color": INK, "ytick.color": INK, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
        "xtick.major.size": 3, "xtick.major.width": 0.8, "ytick.major.size": 0, "ytick.minor.size": 0,
        "legend.frameon": False, "legend.fontsize": 8.5, "legend.labelcolor": INK, "legend.handlelength": 2.2,
        "legend.columnspacing": 1.6, "lines.linewidth": 1.8, "lines.markersize": 6,
        "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round", "errorbar.capsize": 0,
        "figure.titlesize": 12, "figure.titleweight": "bold", "figure.constrained_layout.use": True,
        "figure.constrained_layout.h_pad": 0.06, "figure.constrained_layout.w_pad": 0.06,
        "image.cmap": "Blues",
    })


# ------------------------------------------------------------------ tiện ích
def label(v) -> str:
    """
    Nhãn hiển thị của một giá trị: estimator theo LABELS ("iptw_ht" -> "IPTW (HT)"), balance "trim:0.05" -> "trim 0.05",
    số nguyên từ 1000 trở lên có dấu phẩy.
    """
    if isinstance(v, str):
        return LABELS.get(v, v.replace(":", " "))
    if isinstance(v, (int, np.integer)) and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def style(value, order=None) -> dict:
    """
    Màu và kiểu đường cố định của một series; mọi series dùng chung chấm tròn nên chỉ phân biệt bằng màu.

    Tham số:
        value: tên series (estimator, analysis, kịch bản...). "naive" luôn xám, nét đứt.
        order: danh sách đầy đủ các series; series không phải estimator lấy màu theo vị trí trong danh sách này.
    Trả về: dict(color, ls).
    """
    if value == "naive":
        return dict(color=INK_3, ls="--")
    if value in _EST_SLOT and (order is None or all(v in _EST_SLOT or v == "naive" for v in order)):
        i = _EST_SLOT[value]
    else:
        rest = [v for v in (order if order is not None else [value]) if v != "naive"]
        i = rest.index(value) % len(CATEGORICAL)
    return dict(color=CATEGORICAL[i], ls="-")


def order_of(values, preferred=ESTIMATOR_ORDER) -> list:
    """Các giá trị khác nhau của values: theo thứ tự preferred trước, phần còn lại theo thứ tự xuất hiện."""
    values = list(dict.fromkeys(values))
    return [v for v in preferred if v in values] + [v for v in values if v not in preferred]


def _labeler(names):
    """Trả hàm tạo nhãn: ưu tiên dict names, không có thì dùng label()."""
    return lambda v: names[v] if names and v in names else label(v)


def _subplots(*args, **kw):
    """plt.subplots với constrained layout, để chú thích và tiêu đề không đè lên ô."""
    return plt.subplots(*args, layout="constrained", **kw)


def save_fig(fig, group: str, name: str):
    """
    Ghi hình vào results/<group>/figures/<name>.png; tiêu đề chung dài thì tự xuống dòng để không kéo rộng hình.

    Tham số:
        group: tên nhóm kịch bản (thư mục con của results/); name: tên file, không có đuôi.
    Trả về: Path của file đã ghi.
    """
    t = fig._suptitle   # tiêu đề dài thì xuống dòng (≈10 ký tự/inch), để không kéo rộng hình một cột
    if t is not None:
        t.set_text("\n".join(textwrap.fill(line, int(fig.get_figwidth() * 10)) for line in t.get_text().split("\n")))
    path = config.RESULTS_DIR / group / "figures" / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")
    return path


def _kw(st: dict, ms: float = 6) -> dict:
    """Tham số vẽ đường và chấm tròn từ style(); chấm viền trắng mảnh để tách khỏi đường khác."""
    return dict(color=st["color"], ls=st.get("ls", "-"), marker="o", ms=ms, mfc=st["color"], mec=SURFACE, mew=1.0)


def _handle(text, st) -> Line2D:
    """Một mục chú thích (đường + chấm tròn) cho series có style st."""
    return Line2D([], [], label=text, **_kw(st))


def _spec(metric: str, labels=None) -> dict:
    """Cách vẽ của một metric lấy từ METRICS (nhãn, đường tham chiếu, thang log...); metric "<m>_ratio" là tỉ số quanh 1."""
    spec = dict(METRICS.get(metric, {}))
    if not spec and metric.endswith("_ratio"):
        base = METRICS.get(metric[:-6], {}).get("label", metric[:-6]).split(" ±")[0]
        spec = dict(label=f"{base}: tỉ số", ref=1.0, log=True)
    spec.setdefault("label", metric)
    if labels and metric in labels:
        spec["label"] = labels[metric]
    return spec


def _n_axis(ax, ns):
    """Trục n thang log, vạch đúng các n đã chạy."""
    ns = sorted({int(v) for v in ns})
    ax.set_xscale("log")
    ax.set_xticks(ns, [f"{v:,}" for v in ns])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlim(min(ns) / 1.3, max(ns) * 1.3)


def _log_y(ax):
    """Trục y thang log, vạch tại 1, 2, 5 × 10^k và ghi số thường."""
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5), numticks=12))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))


def _ref(ax, value, vertical=False):
    """Đường tham chiếu đứt xám tại value: ngang, hoặc dọc khi vertical=True."""
    kw = dict(color=INK_2, lw=0.9, ls=(0, (4, 3)), zorder=1.5)
    (ax.axvline if vertical else ax.axhline)(value, **kw)


def _legend(fig, handles, ncol=None):
    """Chú thích chung đặt dưới hình; số cột tự tính theo bề rộng hình và nhãn dài nhất."""
    if handles:
        # hình một cột khá hẹp: số cột chú thích theo nhãn dài nhất, để chú thích không kéo rộng hình
        fit = int(fig.get_figwidth() * 11 // (max(len(h.get_label()) for h in handles) + 6))
        fig.legend(handles=handles, loc="outside lower center", ncol=max(1, min(ncol or 7, len(handles), fit)))


def _title(fig, title):
    """Tiêu đề chung, căn giữa; chuỗi rỗng thì bỏ qua."""
    if title:
        fig.suptitle(title)


def _R(summary, R):
    """Số lần lặp: tham số R nếu có, không thì lấy cột R của summary."""
    if R:
        return int(R)
    return int(summary["R"].max()) if "R" in summary and len(summary) else None


def _decorate(ax, spec, R, values):
    """
    Đường tham chiếu, dải MC của coverage, thang log và giới hạn trục y cho một metric.
    values là giá trị của mọi ô dùng chung trục y, để ô vẽ sau không cắt mất điểm của ô vẽ trước.
    """
    if spec.get("band") and R:
        lo, hi = mc_band(spec["ref"], R)
        ax.axhspan(lo, hi, color=SHADE, lw=0, zorder=0)
    if "ref" in spec:
        _ref(ax, spec["ref"])
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if not len(v):
        return
    if spec.get("log") and (v > 0).all() and v.max() / v.min() > 3:
        _log_y(ax)
    lo, hi = spec.get("lim", (None, None))
    if spec.get("top"):
        lo, hi = min(spec["ref"] - 0.08, v.min() - 0.03), spec["top"]
    if lo is not None:
        ax.set_ylim(lo, max(1.05 * v.max(), 0.02) if hi is None else hi)


def _cat_axis(ax, names, width):
    """Tên từng nhóm trên trục x, viết ngang và tự xuống dòng; chỉ xoay 30° khi có từ dài hơn bề rộng một nhóm (inch)."""
    fit = max(int(width * 11), 1)   # khoảng 11 ký tự mỗi inch ở cỡ chữ 8.5
    names = [str(t) for t in names]
    turn = max(len(w) for t in names for w in t.split()) > fit
    if not turn:
        names = ["\n".join(textwrap.fill(line, fit) for line in t.split("\n")) for t in names]
    ax.set_xticks(range(len(names)), names, rotation=30 if turn else 0, ha="right" if turn else "center")


def _rows_axis(ax, names):
    """Trục y là danh sách tên, đọc từ trên xuống; lưới dọc thay cho lưới ngang."""
    ax.set_yticks(range(len(names)), names)
    ax.set_ylim(len(names) - 0.5, -0.5)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.tick_params(axis="y", length=0)


def _bold_ticks(ax):
    """In đậm giá trị trên hai trục (tên trục đã đậm theo apply_style)."""
    for t in ax.get_xticklabels() + ax.get_yticklabels():
        t.set_fontweight("bold")


def _hist_bars(ax, heights, edges, color, alpha=1.0, name=None):
    """Cột histogram có viền đen giữa các cột."""
    ax.bar(edges[:-1], heights, np.diff(edges), align="edge", color=to_rgba(color, alpha), edgecolor="black", lw=0.6,
           label=name, zorder=2)


def _unique(d, keys):
    """Báo lỗi nếu nhiều dòng của d cùng rơi vào một điểm vẽ (thiếu lọc learner, balance, analysis...)."""
    keys = [k for k in keys if k]
    if d.duplicated(keys).any():
        raise ValueError(f"Nhiều dòng cho cùng một điểm {keys}: lọc thêm (learner, balance, analysis...) hoặc dùng row/col.")


def _column(n, panel_size, extra=0.9):
    """Hình gồm n ô xếp dọc thành một cột, mỗi ô rộng ít nhất 6.4 inch. Trả (fig, danh sách ô)."""
    w, h = max(panel_size[0], 6.4), panel_size[1]
    fig, axes = _subplots(n, 1, figsize=(w, h * n + extra), squeeze=False)
    return fig, list(axes[:, 0])


def _tag(row, rv, lab):
    """Nhãn giá trị của một cột phân ô, dùng trong tiêu đề ô: "n = 500" hoặc nhãn thường."""
    return f"n = {rv:,}" if row == "n" else lab(rv)


def _colspec(metrics, col, d, col_order):
    """Danh sách (metric, giá trị của col) cho các ô của metric_grid; col chỉ đi với một metric."""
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
    Metric theo n (hoặc theo tham số quét x): mỗi đường một hue, mỗi ô một metric của một giá trị row; các ô xếp dọc.
    Các ô cùng metric chung trục y để so sánh. Bias có thanh ±1.96·MC-SE; RMSE/SD có đường tham chiếu ∝ 1/√n; coverage có
    dải 0.95 ± 2 MC-SE.

    Tham số:
        summary: bảng metrics.summarize, mỗi (x, hue, row, col, style_by) đúng một dòng.
        metrics: một hoặc nhiều metric (xem METRICS).
        x: "n" (trục log, vạch đúng các n đã chạy) hoặc tên tham số quét (trục tuyến tính); xlabel là tên trục.
        hue: cột quyết định màu; row: cột tách nhóm ô; col: cột tách ô khi chỉ có một metric.
        style_by: cột quyết định kiểu nét của đường.
        hue_order, row_order, col_order, style_order: thứ tự hiển thị; hue_order cũng quyết định màu.
        styles: {hue: dict(color, ls)} thay cho style().
        R: số lần lặp để vẽ dải MC của coverage (mặc định lấy cột R của summary).
        limits: DataFrame [hue, (row), (col), value], đường ngang cùng màu hue trên ô bias (giới hạn mẫu lớn);
            limit_label là chú thích.
        marks: DataFrame [hue, (row), (col), x, value], vạch ngắn trên ô bias tại từng x (bias tiệm cận); mark_label là
            chú thích.
        labels, names: nhãn thay thế cho metric và cho các giá trị còn lại.
        panel_size: (rộng, cao) mỗi ô, inch.
    Trả về: Figure.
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
            _decorate(ax, spec, R, d0[m])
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
def dot_grid(summary: pd.DataFrame, x: str = "scenario", metrics=("bias",), hue: str = "estimator",
             row: str | None = None, col: str | None = None, x_order=None, hue_order=None, row_order=None,
             col_order=None, styles=None, R: int | None = None, marks: pd.DataFrame | None = None, labels=None,
             x_labels=None, title: str = "", height: float = 3.0, mark_label: str = "bias mẫu lớn", names=None):
    """
    So sánh các nhóm (kịch bản, chiến lược...): trục x = tên nhóm, trục y = giá trị của metric, mỗi chấm tròn một hue.
    Các giá trị của col nằm ngang nhau và chung trục y (ví dụ n = 500 và n = 2000); row và metric xếp xuống dòng.
    Bias có thanh ±1.96·MC-SE; coverage có dải 0.95 ± 2 MC-SE.

    Tham số:
        summary: bảng metrics.summarize, mỗi (x, hue, row, col) đúng một dòng.
        x, hue, row, col: tên cột dùng cho trục x, màu, hàng và cột của lưới.
        metrics: một hoặc nhiều metric (xem METRICS).
        x_order, hue_order, row_order, col_order: thứ tự hiển thị; hue_order cũng quyết định màu.
        styles: {hue: dict(color, ls)} thay cho style().
        R: số lần lặp để vẽ dải MC của coverage (mặc định lấy cột R của summary).
        marks: DataFrame [x, hue, (row), (col), value], vạch ngang ngắn trên ô bias (bias tiệm cận); mark_label là chú thích.
        labels, x_labels, names: nhãn thay thế cho metric, cho giá trị trục x, cho các giá trị còn lại.
        height: chiều cao mỗi hàng (inch).
    Trả về: Figure.
    """
    lab = _labeler(names)
    hue_order = hue_order or order_of(summary[hue])
    hues = [h for h in hue_order if (summary[hue] == h).any()]
    x_order = x_order or list(dict.fromkeys(summary[x]))
    metrics = [metrics] if isinstance(metrics, str) else list(metrics)
    rows = row_order or (list(dict.fromkeys(summary[row])) if row else [None])
    cols = col_order or (list(dict.fromkeys(summary[col])) if col else [None])
    R = _R(summary, R)
    _unique(summary, [x, hue, row, col])
    pos = {v: i for i, v in enumerate(x_order)}
    off = {h: (k - (len(hues) - 1) / 2) * 0.7 / len(hues) for k, h in enumerate(hues)}
    color = {h: ((styles or {}).get(h) or style(h, hue_order))["color"] for h in hues}
    w = min(max(6.4 / len(cols), 0.9 * len(x_order) + 0.6), 14 / len(cols))
    nrow = len(rows) * len(metrics)
    fig, axes = _subplots(nrow, len(cols), figsize=(w * len(cols), height * nrow + 0.9), squeeze=False, sharey="row")
    used = set()

    def pick(d, rv, cv, h=None):
        """Các dòng của d thuộc ô (rv, cv) và series h; cột không có trong d thì không lọc."""
        for key, val in ((row, rv), (col, cv), (hue, h)):
            if key and val is not None and key in d:
                d = d[d[key] == val]
        return d[d[x].isin(x_order)]

    for i, (rv, m) in enumerate((rv, m) for rv in rows for m in metrics):
        spec = _spec(m, labels)
        for ax, cv in zip(axes[i], cols):
            for k in range(0, len(x_order), 2):
                ax.axvspan(k - 0.5, k + 0.5, color="#fafafa", lw=0, zorder=0)
            for h in hues:
                g = pick(summary, rv, cv, h).dropna(subset=[m])
                kw = {**_kw(dict(color=color[h]), ms=7), "ls": "", "zorder": 3}
                err = spec.get("err")
                xs = g[x].map(pos).to_numpy(float) + off[h]
                if err and err in g and g[err].notna().any():
                    ax.errorbar(xs, g[m], yerr=config.Z * g[err], elinewidth=1.3, **kw)
                else:
                    ax.plot(xs, g[m], **kw)
                if marks is not None and m in ("bias", "abs_bias"):
                    e = pick(marks, rv, cv, h)
                    if len(e):
                        ax.plot(e[x].map(pos).to_numpy(float) + off[h], e["value"], ls="", marker="_", ms=11, mew=2,
                                color=INK, zorder=4)
                        used.add("mark")
            _decorate(ax, spec, R, pick(summary, rv, None)[m])
            _cat_axis(ax, [(x_labels or {}).get(v, lab(v)) for v in x_order], w / len(x_order) * 0.9)
            ax.set_xlim(-0.5, len(x_order) - 0.5)
            ax.set_title(" · ".join(_tag(key, v, lab) for key, v in ((row, rv), (col, cv)) if key) or spec["label"])
        axes[i][0].set_ylabel(spec["label"])
    handles = [_handle(lab(h), dict(color=color[h], ls="")) for h in hues]
    if any(_spec(m).get("band") for m in metrics) and R:
        handles.append(Patch(color=SHADE, label=f"0.95 ± 2 MC-SE (R = {R:,})"))
    if "mark" in used:
        handles.append(Line2D([], [], color=INK, ls="", marker="_", ms=11, mew=2, label=mark_label))
    _legend(fig, handles)
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ Monte Carlo: phân phối ước lượng
def box_grid(raw: pd.DataFrame, x: str = "n", hue: str = "estimator", facet: str | None = None, x_order=None,
             hue_order=None, facet_order=None, ncols: int = 1, centered: bool = True, lines=None, styles=None,
             title: str = "", whis=(2.5, 97.5), panel_size=(4.2, 2.9), sharey: bool = True, names=None):
    """
    Boxplot ước lượng qua các lần lặp hợp lệ: râu = phân vị 2.5-97.5%, chấm rỗng = trung bình; mỗi ô một giá trị facet.

    Tham số:
        raw: kết quả từng lần lặp (cột est, truth, status và các cột x, hue, facet).
        x: cột trên trục x; hue: cột quyết định màu hộp (trùng x thì mỗi nhóm một hộp); facet: cột tách ô.
        x_order, hue_order, facet_order: thứ tự hiển thị.
        ncols: số ô trên một hàng (mặc định xếp dọc).
        centered: True vẽ ước lượng − giá trị thật của từng dòng (đúng cả khi estimand khác nhau: ATE, ATO, trim);
            False vẽ ước lượng và đường giá trị thật trung bình của ô.
        lines: {facet: [(y, chú thích), ...]}, đường ngang thêm vào ô.
        styles, names: style và nhãn thay thế.
        whis: hai phân vị của râu; panel_size: (rộng, cao) mỗi ô, inch; sharey: các ô chung trục y.
    Trả về: Figure.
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
              bins: int = 40, title: str = "", panel_size=(2.9, 2.4)):
    """
    Histogram ước lượng qua các lần lặp hợp lệ, mỗi ô một giá trị của by; ghi bias và SD trong ô, vạch đứt = giá trị thật.

    Tham số:
        raw: kết quả từng lần lặp (cột est, truth, status và các cột by, row).
        by, order: cột tách ô và thứ tự các ô.
        row, row_order: cột tách nhóm ô (ví dụ n); các ô cùng nhóm chung trục. row=None: chỉ một nhóm.
        bins: số cột của histogram (phần ngoài phân vị 0.5-99.5% của nhóm không vẽ).
        panel_size: (rộng, cao) mỗi ô, inch.
    Trả về: Figure.
    """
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
            if len(g):
                _hist_bars(ax, np.histogram(g["est"], edges)[0], edges, style(h, order)["color"], 0.6)
                ax.axvline(float(g["truth"].mean()), color=INK, lw=1.4, ls=(0, (4, 3)), zorder=3)
                err = g["est"] - g["truth"]
                ax.text(0.02, 0.95, f"bias {err.mean():+.3f}\nSD {g['est'].std(ddof=1):.3f}", transform=ax.transAxes,
                        va="top", fontsize=8, color=INK)
            ax.set_title(label(h) if rv is None else f"{_tag(row, rv, label)} · {label(h)}")
            ax.set_xlabel("Ước lượng ATE")
            ax.set_ylabel("Số lần lặp")
            _bold_ticks(ax)
    _legend(fig, [Line2D([], [], color=INK, lw=1.4, ls=(0, (4, 3)), label="giá trị thật")])
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ bảng màu
def _norm(metric, v, log=False, center=None):
    """Thang màu (norm, colormap) theo metric: coverage quanh 0.95, bias quanh 0, còn lại một màu (log nếu log=True)."""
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
    """Ghi số vào từng ô của heatmap; chữ trắng trên ô đậm, chữ đen trên ô nhạt."""
    for (i, j), x in np.ndenumerate(v):
        if np.isfinite(x):
            r, g, b, _ = cmap(norm(x))
            dark = 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55
            ax.text(j, i, fmt.format(x), ha="center", va="center", fontsize=7.5, color=SURFACE if dark else INK)


def heatmap(pivot: pd.DataFrame, metric: str = "bias", ax=None, title: str = "", fmt: str | None = None,
            log: bool = False, row_groups=None):
    """
    Bảng màu có ghi số, thang màu riêng kèm thanh màu bên cạnh; tên cột viết ngang.
    bias: thang phân kỳ quanh 0 (âm đỏ, dương xanh); coverage: đỏ dưới 0.95, xanh nhạt trên; metric khác: thang một màu.

    Tham số:
        pivot: bảng số, hàng và cột là hàng và cột của bảng màu.
        metric: tên metric, quyết định thang màu và tiêu đề mặc định.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
        fmt: định dạng số trong ô, ví dụ "{:.2f}".
        log: thang màu log, dùng cho RMSE trải nhiều bậc.
        row_groups: số hàng của từng nhóm, vẽ vạch trắng ngăn giữa các nhóm.
    Trả về: Figure.
    """
    v = pivot.to_numpy(float)
    if ax is None:
        _, ax = _subplots(figsize=(max(0.85 * v.shape[1] + 2.6, 6.4), 0.34 * v.shape[0] + 1.5))
    fig = ax.figure
    norm, cmap = _norm(metric, v, log)
    im = ax.imshow(np.ma.masked_invalid(v), cmap=cmap, norm=norm, aspect="auto")
    _cell_text(ax, v, norm, cmap, fmt or ("{:+.3f}" if metric in ("bias", "bias_large") else "{:.3f}"))
    _cat_axis(ax, [label(c) for c in pivot.columns], (fig.get_figwidth() - 2.6) / v.shape[1])
    ax.set_yticks(range(v.shape[0]), [label(r) if not isinstance(r, tuple) else " · ".join(map(label, r))
                                      for r in pivot.index])
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    for b in np.cumsum(row_groups or [])[:-1]:
        ax.axhline(b - 0.5, color=SURFACE, lw=2.5)
    ax.set_title(title or _spec(metric)["label"].split(" ±")[0])
    cb = fig.colorbar(im, ax=ax, shrink=0.9, pad=0.02)
    cb.outline.set_visible(False)
    if isinstance(norm, LogNorm):   # vạch mặc định của thang log quá thưa khi khoảng giá trị hẹp
        at = np.geomspace(norm.vmin, norm.vmax, 5)
        cb.set_ticks(at, labels=[f"{t:.2g}" for t in at])
        cb.minorticks_off()
    return fig


def heatmap_grid(summary: pd.DataFrame, value: str, index, columns: str, panel: str, index_order=None,
                 columns_order=None, panel_order=None, title: str = "", fmt: str | None = None, log: bool = False,
                 row_groups=None):
    """
    Mỗi giá trị của panel một heatmap riêng, có thang màu và thanh màu riêng.

    Tham số:
        summary: bảng metrics.summarize; value là metric đem tô màu.
        index: một hoặc nhiều cột làm hàng; columns: cột làm cột của bảng màu; panel: cột tách bảng.
        index_order, columns_order, panel_order: thứ tự hiển thị.
        fmt, log, row_groups: như heatmap.
    Trả về: Figure.
    """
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
    nrow, ncol = max(t.shape[0] for t in piv.values()), max(t.shape[1] for t in piv.values())
    fig, axes = _subplots(len(panels), 1, figsize=(max(0.85 * ncol + 4.0, 6.4), (0.32 * nrow + 1.2) * len(panels) + 0.6),
                          squeeze=False)
    for ax, p in zip(axes.flat, panels):
        heatmap(piv[p], value, ax=ax, title=label(p), fmt=fmt, log=log, row_groups=row_groups)
    _title(fig, title)
    return fig


# ------------------------------------------------------------------ so sánh hai trạng thái, phân tán, cột
def dumbbell(df: pd.DataFrame, y: str, a: str, b: str, labels=("trước", "sau"), ax=None, ref=None, title: str = "",
             xlabel: str = "", y_labels=None):
    """
    So sánh hai trạng thái: mỗi hàng một y, chấm xanh dương = a, chấm đỏ = b, nối bằng đoạn xám.

    Tham số:
        df: bảng có các cột y, a, b.
        labels: chú thích của a và b.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
        ref: đường tham chiếu dọc (ví dụ 0.1).
        y_labels: {giá trị của y: nhãn}.
    Trả về: Figure.
    """
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6.4, 0.38 * len(df) + 1.5))
    yy = np.arange(len(df))
    ax.hlines(yy, df[a], df[b], color=LINK, lw=2.4, zorder=1)
    for c, color, name, z in ((a, BEFORE, labels[0], 3), (b, AFTER, labels[1], 4)):
        ax.plot(df[c], yy, **{**_kw(dict(color=color), ms=8), "ls": ""}, label=name, zorder=z)
    if ref is not None:
        _ref(ax, ref, vertical=True)
    _rows_axis(ax, [(y_labels or {}).get(v, label(v)) for v in df[y]])
    ax.set_xlabel(xlabel)
    ax.set_title(title)
    if own:
        _legend(ax.figure, ax.get_legend_handles_labels()[0])
    return ax.figure


def quadrant(df: pd.DataFrame, x: str, y: str, text: str, xcut=None, ycut=None, notes=None, ax=None,
             xlabel: str = "", ylabel: str = "", title: str = ""):
    """
    Biểu đồ phân tán có nhãn trực tiếp từng điểm và hai đường chia bốn góc.

    Tham số:
        df: mỗi dòng một điểm; x, y, text: tên cột hoành độ, tung độ và nhãn.
        xcut, ycut: vị trí hai đường chia; None thì không vẽ.
        notes: {(x, y): chú thích}, tọa độ theo tỉ lệ của ô (0-1).
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
    Trả về: Figure.
    """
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
                 fmt: str = "{:.3f}", title: str = "", ylabel: str = "", annotate: bool = True, ref=None):
    """
    Cột nhóm, ghi số trên đầu cột, chú thích màu nằm ngay trong ô (phía trên các cột).

    Tham số:
        df: bảng dài, mỗi (x, hue) một dòng; value là chiều cao cột.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
        x_order, hue_order: thứ tự nhóm và thứ tự cột trong nhóm.
        colors: {hue: màu} thay cho style().
        fmt, annotate: định dạng số trên đầu cột; annotate=False thì không ghi.
        ref: đường tham chiếu ngang (ví dụ ngưỡng 0.1).
    Trả về: Figure.
    """
    if ax is None:
        _, ax = _subplots(figsize=(6.4, 3.2))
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
    if ref is not None:
        _ref(ax, ref)
    ax.set_xticks(range(len(x_order)), [label(v) for v in x_order])
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.margins(y=0.3)   # chừa chỗ phía trên cột cho chú thích
    ax.legend(loc="upper center", ncol=len(hue_order))
    return ax.figure


# ------------------------------------------------------------------ dữ liệu một mẫu
def _density(x, lo, hi, m: int = 512):
    """
    Đường mật độ trơn (nhân Gauss) của x trên [lo, hi]; trả (lưới, mật độ).
    Băng thông Silverman với thước đo bền min(SD, IQR/1.34) để không phình khi đuôi dày; x chỉ có vài giá trị rời rạc
    thì dùng băng thông hẹp để thấy đúng từng giá trị. Gộp vào m ô trước khi làm trơn nên nhanh cả khi n = 200.000.
    """
    x = np.asarray(x, float)
    step = (hi - lo) / m
    q75, q25 = np.percentile(x, [75, 25])
    h = 0.9 * (min(x.std(), (q75 - q25) / 1.34) or x.std()) * len(x) ** -0.2
    if len(np.unique(x)) <= 50:
        h = 0.01 * (hi - lo)
    dens = np.histogram(x, m, (lo, hi))[0] / (len(x) * step)
    return lo + (np.arange(m) + 0.5) * step, gaussian_filter1d(dens, max(h / step, 1.0), mode="reflect")


def dist_by_group(x, a=None, name: str = "", ax=None, bins: int = 40, title: str = "", xlabel: str = "Giá trị",
                  edges=None):
    """
    Histogram chuẩn hóa của một biến: cột viền đen, trục y là tần suất chuẩn hóa.
    Không có a: một histogram kèm đường mật độ đỏ nét đứt. Có a: hai histogram chồng nhau, A = 1 xanh lá, A = 0 cam.

    Tham số:
        x: giá trị của biến; a: nhóm điều trị 0/1 (tùy chọn).
        name: tên biến, dùng cho tiêu đề mặc định "Biểu đồ phân phối của biến <name>".
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng (kèm chú thích khi có a).
        bins: số cột, chia đều từ phân vị 0.5% đến 99.5% (đuôi ngoài khoảng này không vẽ).
        edges: mép các cột, dùng khi cần nhiều ô chung thang; có edges thì bỏ qua bins.
    Trả về: Figure.
    """
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6.4, 3.8))
    x = np.asarray(x, float)
    if edges is None:
        edges = np.linspace(*np.percentile(x, [0.5, 99.5]), bins + 1)
    if a is None:
        _hist_bars(ax, np.histogram(x, edges, density=True)[0], edges, HIST)
        ax.plot(*_density(x, edges[0], edges[-1]), color=RED, lw=1.8, ls="--", zorder=3)
    else:
        for t in (1, 0):
            _hist_bars(ax, np.histogram(x[np.asarray(a) == t], edges, density=True)[0], edges, TREAT[t], 0.5, f"A = {t}")
    ax.set_xlim(edges[0], edges[-1])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Tần suất chuẩn hóa")
    ax.set_title(title or f"Biểu đồ phân phối của biến {name}" + (" theo nhóm" if a is not None else ""))
    _bold_ticks(ax)
    if own and a is not None:
        _legend(ax.figure, PS_HANDLES[:2])
    return ax.figure


PS_HANDLES = [Patch(facecolor=to_rgba(TREAT[1], 0.45), edgecolor=TREAT[1], label="A = 1"),
              Patch(facecolor=to_rgba(TREAT[0], 0.45), edgecolor=TREAT[0], label="A = 0"),
              Patch(color=OVERLAP, label="Overlap")]


def ps_overlap(a, e, ax=None, title: str = "Vùng chồng lấp propensity score giữa hai nhóm", xlabel: str = "ê(X)"):
    """
    Biểu đồ vùng chồng lấp: mật độ của propensity score ở nhóm A = 1 (xanh lá) và A = 0 (cam); phần chung của hai
    vùng, min(mật độ A = 1, mật độ A = 0), tô màu riêng là overlap.

    Tham số:
        a: nhóm điều trị 0/1; e: propensity score thật hoặc ước lượng, None thì ô ghi "PS lỗi".
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
    Trả về: Figure.
    """
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6.4, 3.8))
    if e is None:
        ax.text(0.5, 0.5, "PS lỗi", transform=ax.transAxes, ha="center", va="center", color=INK_2)
    else:
        a, e = np.asarray(a), np.asarray(e, float)
        dens = {}
        for t in (1, 0):
            grid, dens[t] = _density(e[a == t], 0, 1)
            ax.fill_between(grid, dens[t], color=to_rgba(TREAT[t], 0.45), lw=0, zorder=2)
            ax.plot(grid, dens[t], color=TREAT[t], lw=1.8, zorder=4)
        ax.fill_between(grid, np.minimum(dens[1], dens[0]), color=OVERLAP, lw=0, zorder=3)
        ax.set_ylim(0, None)
    ax.set_xlim(0, 1)
    ax.tick_params(axis="x", labelbottom=True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Mật độ")
    ax.set_title(title)
    if own:
        _legend(ax.figure, PS_HANDLES)
    return ax.figure


def ps_grid(fits: dict, rows, cols, row_label=None, col_label=None, title: str = "", panel_size=(3.0, 2.0),
            xlabel: str = "ê(X)"):
    """
    Lưới ps_overlap xếp dọc, mỗi ô một cặp (row, col).

    Tham số:
        fits: {(row, col): (a, e)}; thiếu hoặc e = None thì ô ghi "PS lỗi".
        rows, cols: thứ tự giá trị của row (ví dụ n) và col (ví dụ analysis).
        row_label, col_label: hàm tạo nhãn, mặc định label().
        panel_size: (rộng, cao) mỗi ô, inch; xlabel: tên trục x.
    Trả về: Figure.
    """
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
    """
    Mật độ e(X) của nhiều kịch bản trên cùng một ô, mỗi kịch bản một đường bậc thang.

    Tham số:
        es: {tên kịch bản: mảng e}.
        ordinal: True dùng thang một màu theo thứ tự (kịch bản có bậc), False mỗi kịch bản một màu.
        bins: số khoảng chia trên [0, 1].
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
    Trả về: Figure.
    """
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


def overview_grid(dfs: dict, covariate: str = "X2", e_col: str = "e", title: str = "", panel_size=(2.7, 2.3)):
    """
    Tổng quan các kịch bản: nửa trên là phân phối của covariate theo nhóm điều trị, nửa dưới là vùng chồng lấp của
    e(X) thật; mỗi ô một kịch bản, các ô covariate chung trục x.

    Tham số:
        dfs: {tên kịch bản: DataFrame có cột covariate, A và e_col}.
        panel_size: (rộng, cao) mỗi ô, inch.
    Trả về: Figure.
    """
    names = list(dfs)
    edges = np.linspace(*np.percentile(np.concatenate([d[covariate].to_numpy(float) for d in dfs.values()]), [0.5, 99.5]), 41)
    fig, axes = _column(2 * len(names), panel_size, extra=1.0)
    for j, name in enumerate(names):
        d = dfs[name]
        dist_by_group(d[covariate], d["A"], ax=axes[j], edges=edges, xlabel=covariate,
                      title=f"{label(name)} · phân phối {covariate} theo nhóm")
        ps_overlap(d["A"], d[e_col], ax=axes[len(names) + j], xlabel="e(X) thật",
                   title=f"{label(name)} · e(X) thật theo nhóm")
    _legend(fig, PS_HANDLES)
    _title(fig, title)
    return fig


def weighted_density(x, weights: dict, ax=None, bins=None, title: str = "", xlabel: str = "", colors=None):
    """
    Mật độ của x dưới nhiều bộ trọng số: khóa đầu tiên tô nền xám, các khóa sau là đường.

    Tham số:
        x: giá trị của biến; weights: {tên: trọng số}, None là không trọng số (thường là tổng thể, đặt đầu tiên).
        bins: mép các khoảng; None thì chia 60 điểm từ phân vị 0.5% đến 99.5%.
        colors: {tên: màu} cho các đường.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
    Trả về: Figure.
    """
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


LOVE_HANDLES = [Line2D([], [], ls="", marker="o", ms=8, mfc=BEFORE, mec=SURFACE, label="Trước cân bằng"),
                Line2D([], [], ls="", marker="o", ms=8, mfc=AFTER, mec=SURFACE, label="Sau cân bằng"),
                Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3)), label="|SMD| = 0.1")]


def love_plot(table: pd.DataFrame, ax=None, title: str = "Covariate balance", threshold: float = 0.1):
    """
    Love plot: SMD có dấu của từng biến trước (chấm xanh dương) và sau cân bằng (chấm đỏ), sắp theo |SMD| trước;
    đường dọc tại 0 và tại |SMD| = threshold. Trục x tự co theo dữ liệu.

    Tham số:
        table: balance.balance_table (index = tên biến; cột smd_before, smd_after nếu có). Cột in_model = False đánh
            dấu biến không có trong mô hình PS (chỉ mô phỏng mới đo được).
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
        threshold: ngưỡng cân bằng.
    Trả về: Figure.
    """
    t = table.loc[table["smd_before"].astype(float).abs().sort_values(ascending=False).index]
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6.4, 0.4 * len(t) + 1.9))
    for c, color, z in (("smd_before", BEFORE, 3), ("smd_after", AFTER, 4)):
        if c in t:
            ax.plot(t[c].astype(float), np.arange(len(t)), **{**_kw(dict(color=color), ms=8), "ls": ""}, zorder=z)
    ax.axvline(0, color=INK_2, lw=0.9, zorder=1.5)
    for v in (-threshold, threshold):
        _ref(ax, v, vertical=True)
    _rows_axis(ax, [f"{c} (không ở mô hình)" if ("in_model" in t and not t.loc[c, "in_model"]) else str(c) for c in t.index])
    ax.tick_params(axis="x", labelbottom=True)   # giữ số trên trục cả khi ô chung trục x với ô bên dưới
    ax.set_xlabel("Standardized Mean Difference")
    ax.set_title(title)
    if own:
        _legend(ax.figure, LOVE_HANDLES)
    return ax.figure


def love_grid(tables: dict, title: str = "", panel_width: float = 6.4):
    """
    Nhiều love plot xếp dọc, chung trục SMD.

    Tham số:
        tables: {tên ô: balance_table} (ví dụ mỗi kịch bản hoặc mỗi analysis một ô).
        panel_width: bề rộng hình, inch.
    Trả về: Figure.
    """
    nvar = max(len(t) for t in tables.values())
    fig, axes = _subplots(len(tables), 1, figsize=(panel_width, (0.34 * nvar + 1.1) * len(tables) + 0.8), squeeze=False,
                          sharex=True)
    for ax, (k, t) in zip(axes.flat, tables.items()):
        love_plot(t, ax=ax, title=label(k))
    _legend(fig, LOVE_HANDLES)
    _title(fig, title)
    return fig


def smd_dots(smd: pd.DataFrame, ax=None, title: str = "", threshold: float = 0.1, order=None, before: str | None = None):
    """
    |SMD| của từng biến (hàng) dưới nhiều cách gán trọng số (mỗi cách một màu).

    Tham số:
        smd: bảng SMD, hàng = biến, cột = cách gán trọng số.
        before: tên cột trước gán trọng số, vẽ màu xám.
        order: danh sách đầy đủ các cách để giữ màu cố định khi chỉ vẽ một phần.
        threshold: ngưỡng cân bằng.
    Trả về: Figure.
    """
    cols = [c for c in smd.columns if c != before]
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6.4, 0.42 * len(smd) * max(1, len(cols) / 3) + 1.6))
    series = ([before] if before else []) + cols
    for k, c in enumerate(series):
        yy = np.arange(len(smd)) + (k - (len(series) - 1) / 2) * 0.72 / len(series)
        st = dict(color=INK_3) if c == before else style(c, order or cols)
        ax.plot(smd[c].astype(float).abs(), yy, **{**_kw(st, ms=7), "ls": ""}, label=label(c), zorder=3)
    _ref(ax, threshold, vertical=True)
    _rows_axis(ax, [str(i) for i in smd.index])
    ax.set_xlabel("|SMD|")
    ax.set_title(title)
    if own:
        _legend(ax.figure, ax.get_legend_handles_labels()[0])
    return ax.figure


def forest(est: pd.DataFrame, ax=None, truth: float | None = None,
           title: str = "Khoảng tin cậy 95% của ước lượng ATE", order=None):
    """
    Forest plot trên một mẫu: mỗi hàng một phương pháp, chấm tròn = ước lượng, thanh ngang có chặn = ±1.96·SE.
    Phương pháp không có SE (matching) chỉ có chấm.

    Tham số:
        est: bảng có cột estimator, est, se và (nếu có) truth; truth của dòng khác tham số truth (OW nhắm ATO) được
            đánh dấu bằng vạch đen trên hàng đó.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
        truth: ATE thật, vẽ đường đứt dọc.
        order: thứ tự phương pháp.
    Trả về: Figure.
    """
    order = order or order_of(est["estimator"])
    t = est.set_index("estimator").reindex(order)
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6.4, 0.4 * len(t) + 1.7))
    handles = []
    if truth is not None:
        _ref(ax, truth, vertical=True)
        handles.append(Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3)), label=f"ATE thật = {truth:g}"))
    for i, (m, r) in enumerate(t.iterrows()):
        se = r.get("se", np.nan)
        ax.errorbar(r["est"], i, xerr=config.Z * se if np.isfinite(se) else None, elinewidth=1.8, capsize=4, capthick=1.8,
                    zorder=3, **_kw(style(m, order), ms=8))
        if np.isfinite(r.get("truth", np.nan)) and (truth is None or abs(r["truth"] - truth) > 1e-9):
            ax.plot(r["truth"], i, ls="", marker="|", ms=13, mew=2, color=INK, zorder=4)
            handles[1:] = [Line2D([], [], color=INK, ls="", marker="|", ms=11, mew=2, label="giá trị thật của estimand ở hàng đó")]
    _rows_axis(ax, [label(m) for m in t.index])
    ax.set_xlabel("Ước lượng ATE (khoảng tin cậy 95%)")
    ax.set_ylabel("Phương pháp")
    ax.set_title(title)
    if own:
        _legend(ax.figure, handles)
    return ax.figure


def role_scatter(table: pd.DataFrame, roles: dict, ax=None, title: str = "", x: str = "smd_A", y: str = "corr_XY_A"):
    """
    Mỗi biến quan sát một chấm: liên quan với A (SMD) và với Y sau khi bỏ A (tương quan riêng); màu = vai trò thật.

    Tham số:
        table: balance.role_diagnostics (index = tên biến).
        roles: {biến: vai trò} từ simulate.role.classify_roles.
        x, y: tên hai cột của table làm hoành độ và tung độ.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
    Trả về: Figure.
    """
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
    """
    Vẽ một DAG: màu nút = vai trò, viền đứt = biến không quan sát, số trên cạnh = hệ số.

    Tham số:
        dag: kết quả của simulate.role.dag() (nodes, edges, roles).
        show_roles: False thì mọi nút cùng màu xám.
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
    Trả về: Figure.
    """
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
    """
    Nhiều DAG kèm chú thích màu vai trò.

    Tham số:
        dags: {tiêu đề: simulate.role.dag(...)}.
        ncols: số DAG trên một hàng (mặc định xếp dọc); panel: (rộng, cao) mỗi DAG, inch.
    Trả về: Figure.
    """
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
