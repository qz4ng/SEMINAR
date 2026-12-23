"""
montecarlo.py - Hình cho kết quả Monte Carlo (bảng summary.csv của metrics.summarize và bảng raw từng lần lặp).

  metric_grid  metric theo n hoặc theo tham số quét x (đường)
  dot_grid     so sánh kịch bản / chiến lược (chấm theo nhóm)
  box_grid     boxplot phân phối ước lượng, nhiều n
  hist_grid    histogram ước lượng, mỗi ô một estimator
  heatmap, heatmap_grid   bảng màu của một metric
  dumbbell, quadrant, grouped_bars   so sánh hai trạng thái, phân tán bốn góc, cột nhóm
"""

from __future__ import annotations

import textwrap

import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm, Normalize, TwoSlopeNorm, to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator

# TODO(chỉnh): đường dẫn import tương đối, xem ghi chú ở theme.py. mc_band kéo montecarlo.py vào phụ thuộc
# vào metrics.py; nếu muốn tách hẳn, truyền hàm tính dải MC vào _decorate qua tham số.
from .. import config
from ..metrics import mc_band
from ._base import (_bold_ticks, _column, _handle, _hist_bars, _kw, _labeler, _legend, _ref, _rows_axis, _subplots,
                    _title, label, order_of, style)
from .theme import (COVERAGE, DIVERGING, INK, INK_2, INK_3, LINESTYLES, METRICS, SEQUENTIAL, SHADE, SURFACE, LINK,
                    BEFORE, AFTER, CATEGORICAL)

# ------------------------------------------------------------------ tiện ích riêng của Monte Carlo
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


def _unique(d, keys):
    """Báo lỗi nếu nhiều dòng của d cùng rơi vào một điểm vẽ (thiếu lọc learner, balance, analysis...)."""
    keys = [k for k in keys if k]
    if d.duplicated(keys).any():
        raise ValueError(f"Nhiều dòng cho cùng một điểm {keys}: lọc thêm (learner, balance, analysis...) hoặc dùng row/col.")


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



# # ------------------------------------------------------------------ Monte Carlo: đường theo n / tham số
# # TODO(chỉnh): metric_grid (x là số: đường) và dot_grid (x là nhóm: chấm) dùng chung phần lớn logic (_spec, _decorate,
# # marks, legend). Ứng viên gộp thành một hàm với tham số kind="line"|"dot" (bước 3: đếm xem hàm nào còn dùng).
# def metric_grid(summary: pd.DataFrame, metrics=("bias", "rmse", "coverage", "se_sd_ratio"), x: str = "n",
#                 hue: str = "estimator", row: str | None = None, col: str | None = None, hue_order=None,
#                 row_order=None, col_order=None, style_by: str | None = None, style_order=None, styles=None,
#                 R: int | None = None, limits: pd.DataFrame | None = None, marks: pd.DataFrame | None = None,
#                 labels=None, title: str = "", xlabel: str | None = None, panel_size=(3.3, 2.5),
#                 limit_label: str = "giới hạn mẫu lớn", mark_label: str = "bias mẫu lớn", names=None):
#     """
#     Metric theo n (hoặc theo tham số quét x): mỗi đường một hue, mỗi ô một metric của một giá trị row; các ô xếp dọc.
#     Các ô cùng metric chung trục y để so sánh. Bias có thanh ±1.96·MC-SE; RMSE/SD có đường tham chiếu ∝ 1/√n; coverage có
#     dải 0.95 ± 2 MC-SE.

#     Tham số:
#         summary: bảng metrics.summarize, mỗi (x, hue, row, col, style_by) đúng một dòng.
#         metrics: một hoặc nhiều metric (xem METRICS).
#         x: "n" (trục log, vạch đúng các n đã chạy) hoặc tên tham số quét (trục tuyến tính); xlabel là tên trục.
#         hue: cột quyết định màu; row: cột tách nhóm ô; col: cột tách ô khi chỉ có một metric.
#         style_by: cột quyết định kiểu nét của đường.
#         hue_order, row_order, col_order, style_order: thứ tự hiển thị; hue_order cũng quyết định màu.
#         styles: {hue: dict(color, ls)} thay cho style().
#         R: số lần lặp để vẽ dải MC của coverage (mặc định lấy cột R của summary).
#         limits: DataFrame [hue, (row), (col), value], đường ngang cùng màu hue trên ô bias (giới hạn mẫu lớn);
#             limit_label là chú thích.
#         marks: DataFrame [hue, (row), (col), x, value], vạch ngắn trên ô bias tại từng x (bias tiệm cận); mark_label là
#             chú thích.
#         labels, names: nhãn thay thế cho metric và cho các giá trị còn lại.
#         panel_size: (rộng, cao) mỗi ô, inch.
#     Trả về: Figure.
#     """
#     lab = _labeler(names)
#     d0 = summary
#     hue_order = hue_order or order_of(d0[hue])
#     rows = row_order or (list(dict.fromkeys(d0[row])) if row else [None])
#     colspec = _colspec(metrics, col, d0, col_order)
#     svals = (style_order or list(dict.fromkeys(d0[style_by]))) if style_by else [None]
#     R = _R(d0, R)
#     _unique(d0, [x, hue, row, col, style_by])
#     fig, axes = _column(len(rows) * len(colspec), panel_size)
#     share = {}   # cùng metric ở các hàng (hoặc mọi ô khi có col) dùng chung trục y để so sánh
#     used = set()
#     for i, rv in enumerate(rows):
#         for j, (m, cv) in enumerate(colspec):
#             ax, spec = axes[i * len(colspec) + j], _spec(m, labels)
#             if len(rows) > 1 or col:
#                 key = "all" if col else m
#                 if key in share:
#                     ax.sharey(share[key])
#                 else:
#                     share[key] = ax
#             d = d0 if rv is None else d0[d0[row] == rv]
#             d = d if cv is None else d[d[col] == cv]
#             for h in hue_order:
#                 st = (styles or {}).get(h) or style(h, hue_order)
#                 for k, sv in enumerate(svals):
#                     g = d[d[hue] == h] if sv is None else d[(d[hue] == h) & (d[style_by] == sv)]
#                     g = g.dropna(subset=[m]).sort_values(x)
#                     if g.empty:
#                         continue
#                     kw = _kw(st)
#                     if sv is not None:
#                         kw["ls"] = LINESTYLES[k % len(LINESTYLES)]
#                     err = spec.get("err")
#                     if err and err in g and g[err].notna().any():
#                         ax.errorbar(g[x], g[m], yerr=config.Z * g[err], elinewidth=1.1, **kw)
#                     else:
#                         ax.plot(g[x], g[m], **kw)
#             if spec.get("sqrt_n") and x == "n" and len(d):
#                 first = d[d[x] == d[x].min()][m]
#                 first = first[np.isfinite(first) & (first > 0)]
#                 if len(first):
#                     grid = np.array(sorted(d[x].unique()), float)
#                     ax.plot(grid, first.min() * np.sqrt(grid[0] / grid), color=INK_3, ls=":", lw=1.3, zorder=1)
#                     used.add("sqrt")
#             for extra, kind in ((limits, "limit"), (marks, "mark")):
#                 if extra is None or m not in ("bias", "abs_bias"):
#                     continue
#                 e = extra
#                 if row and row in e:
#                     e = e[e[row] == rv]
#                 if col and col in e:
#                     e = e[e[col] == cv]
#                 for h in hue_order:
#                     eh = e[e[hue] == h] if hue in e else e.iloc[0:0]
#                     if eh.empty:
#                         continue
#                     c = ((styles or {}).get(h) or style(h, hue_order))["color"]
#                     if kind == "limit":
#                         ax.axhline(float(eh["value"].iloc[0]), color=c, lw=1.2, ls=(0, (6, 2)), alpha=0.9, zorder=1.4)
#                     else:
#                         ax.plot(eh[x], eh["value"], ls="", marker="_", ms=13, mew=2.2, color=c, zorder=4)
#                     used.add(kind)
#             _decorate(ax, spec, R, d0[m])
#             if x == "n":
#                 _n_axis(ax, d0[x])
#             else:
#                 xs = sorted(d0[x].dropna().unique())
#                 if len(xs) <= 9:
#                     ax.set_xticks(xs, [f"{v:g}" for v in xs])
#             head = spec["label"] if cv is None else f"{spec['label']} · {lab(cv)}"
#             ax.set_title(head if rv is None else f"{_tag(row, rv, lab)} · {head}")
#             ax.set_xlabel(xlabel or ("n" if x == "n" else x))
#     handles = [_handle(lab(h), (styles or {}).get(h) or style(h, hue_order)) for h in hue_order
#                if (d0[hue] == h).any()]
#     if style_by:
#         handles += [Line2D([], [], color=INK_2, ls=LINESTYLES[k % len(LINESTYLES)], label=lab(sv))
#                     for k, sv in enumerate(svals)]
#     if "sqrt" in used:
#         handles.append(Line2D([], [], color=INK_3, ls=":", lw=1.3, label="∝ 1/√n"))
#     if any(_spec(m).get("band") for m, _ in colspec) and R:
#         handles.append(Patch(color=SHADE, label=f"0.95 ± 2 MC-SE (R = {R:,})"))
#     if "limit" in used:
#         handles.append(Line2D([], [], color=INK_2, ls=(0, (6, 2)), lw=1.2, label=limit_label))
#     if "mark" in used:
#         handles.append(Line2D([], [], color=INK_2, ls="", marker="_", ms=13, mew=2.2, label=mark_label))
#     _legend(fig, handles)
#     _title(fig, title)
#     return fig



# #  Monte Carlo: so sánh theo hàng (dot plot)
# # TODO(chỉnh): xem ghi chú ở metric_grid về việc gộp hai hàm.
# def dot_grid(summary: pd.DataFrame, x: str = "scenario", metrics=("bias",), hue: str = "estimator",
#              row: str | None = None, col: str | None = None, x_order=None, hue_order=None, row_order=None,
#              col_order=None, styles=None, R: int | None = None, marks: pd.DataFrame | None = None, labels=None,
#              x_labels=None, title: str = "", height: float = 3.0, mark_label: str = "bias mẫu lớn", names=None):
#     """
#     So sánh các nhóm (kịch bản, chiến lược...): trục x = tên nhóm, trục y = giá trị của metric, mỗi chấm tròn một hue.
#     Các giá trị của col nằm ngang nhau và chung trục y (ví dụ n = 500 và n = 2000); row và metric xếp xuống dòng.
#     Bias có thanh ±1.96·MC-SE; coverage có dải 0.95 ± 2 MC-SE.

#     Tham số:
#         summary: bảng metrics.summarize, mỗi (x, hue, row, col) đúng một dòng.
#         x, hue, row, col: tên cột dùng cho trục x, màu, hàng và cột của lưới.
#         metrics: một hoặc nhiều metric (xem METRICS).
#         x_order, hue_order, row_order, col_order: thứ tự hiển thị; hue_order cũng quyết định màu.
#         styles: {hue: dict(color, ls)} thay cho style().
#         R: số lần lặp để vẽ dải MC của coverage (mặc định lấy cột R của summary).
#         marks: DataFrame [x, hue, (row), (col), value], vạch ngang ngắn trên ô bias (bias tiệm cận); mark_label là chú thích.
#         labels, x_labels, names: nhãn thay thế cho metric, cho giá trị trục x, cho các giá trị còn lại.
#         height: chiều cao mỗi hàng (inch).
#     Trả về: Figure.
#     """
#     lab = _labeler(names)
#     hue_order = hue_order or order_of(summary[hue])
#     hues = [h for h in hue_order if (summary[hue] == h).any()]
#     x_order = x_order or list(dict.fromkeys(summary[x]))
#     metrics = [metrics] if isinstance(metrics, str) else list(metrics)
#     rows = row_order or (list(dict.fromkeys(summary[row])) if row else [None])
#     cols = col_order or (list(dict.fromkeys(summary[col])) if col else [None])
#     R = _R(summary, R)
#     _unique(summary, [x, hue, row, col])
#     pos = {v: i for i, v in enumerate(x_order)}
#     off = {h: (k - (len(hues) - 1) / 2) * 0.7 / len(hues) for k, h in enumerate(hues)}
#     color = {h: ((styles or {}).get(h) or style(h, hue_order))["color"] for h in hues}
#     w = min(max(6.4 / len(cols), 0.9 * len(x_order) + 0.6), 14 / len(cols))
#     nrow = len(rows) * len(metrics)
#     fig, axes = _subplots(nrow, len(cols), figsize=(w * len(cols), height * nrow + 0.9), squeeze=False, sharey="row")
#     used = set()

#     def pick(d, rv, cv, h=None):
#         """Các dòng của d thuộc ô (rv, cv) và series h; cột không có trong d thì không lọc."""
#         for key, val in ((row, rv), (col, cv), (hue, h)):
#             if key and val is not None and key in d:
#                 d = d[d[key] == val]
#         return d[d[x].isin(x_order)]

#     for i, (rv, m) in enumerate((rv, m) for rv in rows for m in metrics):
#         spec = _spec(m, labels)
#         for ax, cv in zip(axes[i], cols):
#             for k in range(0, len(x_order), 2):
#                 ax.axvspan(k - 0.5, k + 0.5, color="#fafafa", lw=0, zorder=0)
#             for h in hues:
#                 g = pick(summary, rv, cv, h).dropna(subset=[m])
#                 kw = {**_kw(dict(color=color[h]), ms=7), "ls": "", "zorder": 3}
#                 err = spec.get("err")
#                 xs = g[x].map(pos).to_numpy(float) + off[h]
#                 if err and err in g and g[err].notna().any():
#                     ax.errorbar(xs, g[m], yerr=config.Z * g[err], elinewidth=1.3, **kw)
#                 else:
#                     ax.plot(xs, g[m], **kw)
#                 if marks is not None and m in ("bias", "abs_bias"):
#                     e = pick(marks, rv, cv, h)
#                     if len(e):
#                         ax.plot(e[x].map(pos).to_numpy(float) + off[h], e["value"], ls="", marker="_", ms=11, mew=2,
#                                 color=INK, zorder=4)
#                         used.add("mark")
#             _decorate(ax, spec, R, pick(summary, rv, None)[m])
#             _cat_axis(ax, [(x_labels or {}).get(v, lab(v)) for v in x_order], w / len(x_order) * 0.9)
#             ax.set_xlim(-0.5, len(x_order) - 0.5)
#             ax.set_title(" · ".join(_tag(key, v, lab) for key, v in ((row, rv), (col, cv)) if key) or spec["label"])
#         axes[i][0].set_ylabel(spec["label"])
#     handles = [_handle(lab(h), dict(color=color[h], ls="")) for h in hues]
#     if any(_spec(m).get("band") for m in metrics) and R:
#         handles.append(Patch(color=SHADE, label=f"0.95 ± 2 MC-SE (R = {R:,})"))
#     if "mark" in used:
#         handles.append(Line2D([], [], color=INK, ls="", marker="_", ms=11, mew=2, label=mark_label))
#     _legend(fig, handles)
#     _title(fig, title)
#     return fig


#  Monte Carlo: phân phối ước lượng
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
    default = sorted(ok[x].unique()) if x == "n" else list(dict.fromkeys(ok[x]))
    x_order = x_order or default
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
        # TODO(chỉnh): biến `txt` không dùng trong vòng lặp (nhãn đã đưa lên legend ở dưới); đổi thành `for yv, _ in`.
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


# def hist_grid(raw: pd.DataFrame, by: str = "estimator", row: str | None = "n", order=None, row_order=None,
#               bins: int = 40, title: str = "", panel_size=(2.9, 2.4)):
#     """
#     Histogram ước lượng qua các lần lặp hợp lệ, mỗi ô một giá trị của by; ghi bias và SD trong ô, vạch đứt = giá trị thật.

#     Tham số:
#         raw: kết quả từng lần lặp (cột est, truth, status và các cột by, row).
#         by, order: cột tách ô và thứ tự các ô.
#         row, row_order: cột tách nhóm ô (ví dụ n); các ô cùng nhóm chung trục. row=None: chỉ một nhóm.
#         bins: số cột của histogram (phần ngoài phân vị 0.5-99.5% của nhóm không vẽ).
#         panel_size: (rộng, cao) mỗi ô, inch.
#     Trả về: Figure.
#     """
#     ok = raw[raw["status"].eq("ok") & np.isfinite(raw["est"])]
#     order = order or order_of(ok[by])
#     rows = row_order or (sorted(ok[row].unique()) if row else [None])
#     fig, axes = _column(len(rows) * len(order), panel_size, extra=0.8)
#     for i, rv in enumerate(rows):
#         d = ok if rv is None else ok[ok[row] == rv]
#         lo, hi = np.nanpercentile(d["est"], [0.5, 99.5]) if len(d) else (0, 1)
#         edges = np.linspace(lo, hi, bins + 1)
#         for j, h in enumerate(order):
#             ax = axes[i * len(order) + j]
#             if j:   # cùng n: chung trục x, y
#                 ax.sharex(axes[i * len(order)])
#                 ax.sharey(axes[i * len(order)])
#             g = d[d[by] == h]
#             if len(g):
#                 _hist_bars(ax, np.histogram(g["est"], edges)[0], edges, style(h, order)["color"], 0.6)
#                 ax.axvline(float(g["truth"].mean()), color=INK, lw=1.4, ls=(0, (4, 3)), zorder=3)
#                 err = g["est"] - g["truth"]
#                 ax.text(0.02, 0.95, f"bias {err.mean():+.3f}\nSD {g['est'].std(ddof=1):.3f}", transform=ax.transAxes,
#                         va="top", fontsize=8, color=INK)
#             ax.set_title(label(h) if rv is None else f"{_tag(row, rv, label)} · {label(h)}")
#             # TODO(chỉnh): tên trục x cố định "Ước lượng ATE"; nếu estimand khác (ATO, ATT) cần thêm tham số xlabel
#             # như các hàm khác.
#             ax.set_xlabel("Ước lượng ATE")
#             ax.set_ylabel("Số lần lặp")
#             _bold_ticks(ax)
#     _legend(fig, [Line2D([], [], color=INK, lw=1.4, ls=(0, (4, 3)), label="giá trị thật")])
#     _title(fig, title)
#     return fig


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


# TODO(chỉnh): heatmap_grid chỉ là vòng lặp pivot + heatmap(ax=...); có thể thay bằng helper lưới chung (bước 3).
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


# # ------------------------------------------------------------------ so sánh hai trạng thái, phân tán, cột
# # TODO(chỉnh): dumbbell, quadrant, grouped_bars: kiểm tra notebook còn dùng không (lệnh grep ở bước 3). dumbbell
# # gần giống love_plot (chấm trước/sau trên từng hàng), có thể bỏ hoặc gộp nếu chỉ dùng một chỗ.
# def dumbbell(df: pd.DataFrame, y: str, a: str, b: str, labels=("trước", "sau"), ax=None, ref=None, title: str = "",
#              xlabel: str = "", y_labels=None):
#     """
#     So sánh hai trạng thái: mỗi hàng một y, chấm xanh dương = a, chấm đỏ = b, nối bằng đoạn xám.

#     Tham số:
#         df: bảng có các cột y, a, b.
#         labels: chú thích của a và b.
#         ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
#         ref: đường tham chiếu dọc (ví dụ 0.1).
#         y_labels: {giá trị của y: nhãn}.
#     Trả về: Figure.
#     """
#     own = ax is None
#     if own:
#         _, ax = _subplots(figsize=(6.4, 0.38 * len(df) + 1.5))
#     yy = np.arange(len(df))
#     ax.hlines(yy, df[a], df[b], color=LINK, lw=2.4, zorder=1)
#     for c, color, name, z in ((a, BEFORE, labels[0], 3), (b, AFTER, labels[1], 4)):
#         ax.plot(df[c], yy, **{**_kw(dict(color=color), ms=8), "ls": ""}, label=name, zorder=z)
#     if ref is not None:
#         _ref(ax, ref, vertical=True)
#     _rows_axis(ax, [(y_labels or {}).get(v, label(v)) for v in df[y]])
#     ax.set_xlabel(xlabel)
#     ax.set_title(title)
#     if own:
#         _legend(ax.figure, ax.get_legend_handles_labels()[0])
#     return ax.figure


# def quadrant(df: pd.DataFrame, x: str, y: str, text: str, xcut=None, ycut=None, notes=None, ax=None,
#              xlabel: str = "", ylabel: str = "", title: str = ""):
#     """
#     Biểu đồ phân tán có nhãn trực tiếp từng điểm và hai đường chia bốn góc.

#     Tham số:
#         df: mỗi dòng một điểm; x, y, text: tên cột hoành độ, tung độ và nhãn.
#         xcut, ycut: vị trí hai đường chia; None thì không vẽ.
#         notes: {(x, y): chú thích}, tọa độ theo tỉ lệ của ô (0-1).
#         ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
#     Trả về: Figure.
#     """
#     own = ax is None
#     if own:
#         # TODO(chỉnh): `fig` không dùng (hàm trả ax.figure); đổi thành `_, ax = ...` cho nhất quán.
#         fig, ax = _subplots(figsize=(6.4, 4.2))
#     ax.grid(axis="x", visible=True)
#     ax.plot(df[x], df[y], ls="", marker="o", ms=9, mfc=CATEGORICAL[0], mec=SURFACE, mew=1.5, zorder=3)
#     for _, r in df.iterrows():
#         ax.annotate(label(r[text]), (r[x], r[y]), xytext=(7, 4), textcoords="offset points", fontsize=8, color=INK)
#     if xcut is not None:
#         _ref(ax, xcut, vertical=True)
#     if ycut is not None:
#         _ref(ax, ycut)
#     for (fx, fy), note in (notes or {}).items():
#         ax.text(fx, fy, note, transform=ax.transAxes, fontsize=8, color=INK_2,
#                 ha="left" if fx < 0.5 else "right", va="top" if fy > 0.5 else "bottom")
#     if notes:
#         ax.margins(0.2)   # chừa trống bốn góc cho chú thích góc phần tư
#     ax.set_xlabel(xlabel or _spec(x)["label"])
#     ax.set_ylabel(ylabel or _spec(y)["label"])
#     ax.set_title(title)
#     return ax.figure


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
