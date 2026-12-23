"""
Hình cho dữ liệu của MỘT mẫu (chẩn đoán trước khi ước lượng và đọc kết quả một lần chạy).

  phân phối       dist_by_group, weighted_density
  propensity      ps_overlap, ps_grid, ps_lines, overview_grid
  cân bằng        love_plot, love_grid, smd_dots
  kết quả         forest
"""

from __future__ import annotations


import numpy as np
import pandas as pd
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy.ndimage import gaussian_filter1d

from .. import config
from ._base import (_bold_ticks, _column, _hist_bars, _kw, _legend, _ref, _rows_axis, _subplots, _title, label,
                    order_of, style)
from .theme import (AFTER, BEFORE, CATEGORICAL, HIST, INK, INK_2, INK_3, ORDINAL, OVERLAP, RED, ROLE_COLOR, SURFACE,
                    TREAT)

#  dữ liệu một mẫu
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

# đã check biểu đồ 
def dist_by_group(x, a=None, name: str = "", ax=None, bins: int = 40, title: str = "", xlabel: str = "Giá trị",
                  edges=None):
    """
    Histogram chuẩn hóa của một biến: cột viền đen, trục y là tần suất chuẩn hóa.
    Không có a: một histogram kèm đường mật độ đỏ nét đứt.
    Có a: hai histogram chồng nhau, A = 1 xanh lá, A = 0 cam.

    Tham số:
        x: giá trị của biến; a: nhóm điều trị 0/1 (tùy chọn).
        name: tên biến, dùng cho tiêu đề mặc định "Biểu đồ phân phối của biến <name>".
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng (kèm chú thích khi có a).
        bins: số cột, chia đều từ phân vị 0.5% đến 99.5% (đuôi ngoài khoảng này không vẽ).
        edges: mép các cột, dùng khi cần nhiều ô chung thang; có edges thì bỏ qua bins.
    Trả về: figure.
    """
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6, 4))
    x = np.asarray(x, float)
    if edges is None:
        edges = np.linspace(*np.percentile(x, [0, 100]), bins + 1)
    if a is None:
        _hist_bars(ax, np.histogram(x, edges, density=True)[0], edges, HIST)
        ax.plot(*_density(x, edges[0], edges[-1]), color=RED, lw=1, ls="--", zorder=2)
    else:
        for t in (1, 0):
            _hist_bars(ax, np.histogram(x[np.asarray(a) == t], edges, density=True)[0], edges, TREAT[t], 0.5, f"A = {t}")
    ax.set_xlim(edges[0], edges[-1])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Tần suất")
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
        _, ax = _subplots(figsize=(6, 4))
    if e is None:
        ax.text(0.5, 0.5, "PS lỗi", transform=ax.transAxes, ha="center", va="center", color=INK_2)
    else:
        a, e = np.asarray(a), np.asarray(e, float)
        dens = {}
        for t in (1, 0):
            grid, dens[t] = _density(e[a == t], 0, 1)
            ax.fill_between(grid, dens[t], color=to_rgba(TREAT[t], 0.45), lw=0, zorder=2)
            ax.plot(grid, dens[t], color=TREAT[t], lw=1.8, zorder=4)
        ax.fill_between(grid, np.minimum(dens[1], dens[0]), color=to_rgba(OVERLAP, 0.25), lw=0, zorder=2)
        ax.set_ylim(0, None)
    ax.set_xlim(0, 1)
    ax.tick_params(axis="x", labelbottom=True)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Mật độ")
    ax.set_title(title)
    if own:
        _legend(ax.figure, PS_HANDLES)
    return ax.figure


# def ps_grid(fits: dict, rows, cols, row_label=None, col_label=None, title: str = "", panel_size=(3.0, 2.0),
#             xlabel: str = "ê(X)"):
#     """
#     Lưới ps_overlap xếp dọc, mỗi ô một cặp (row, col).

#     Tham số:
#         fits: {(row, col): (a, e)}; thiếu hoặc e = None thì ô ghi "PS lỗi".
#         rows, cols: thứ tự giá trị của row (ví dụ n) và col (ví dụ analysis).
#         row_label, col_label: hàm tạo nhãn, mặc định label().
#         panel_size: (rộng, cao) mỗi ô, inch; xlabel: tên trục x.
#     Trả về: Figure.
#     """
#     fig, axes = _column(len(rows) * len(cols), panel_size)
#     for i, r in enumerate(rows):
#         for j, c in enumerate(cols):
#             a, e = fits.get((r, c), (None, None))
#             ps_overlap(a, e, ax=axes[i * len(cols) + j], title=f"{(row_label or label)(r)} · {(col_label or label)(c)}",
#                        xlabel=xlabel)
#     _legend(fig, PS_HANDLES, ncol=3)
#     _title(fig, title)
#     return fig

# def ps_lines(es: dict, ax=None, title: str = "", ordinal: bool = True, bins: int = 40, xlabel: str = "e(X)"):
#     """
#     Mật độ e(X) của nhiều kịch bản trên cùng một ô, mỗi kịch bản một đường bậc thang.

#     Tham số:
#         es: {tên kịch bản: mảng e}.
#         ordinal: True dùng thang một màu theo thứ tự (kịch bản có bậc), False mỗi kịch bản một màu.
#         bins: số khoảng chia trên [0, 1].
#         ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
#     Trả về: Figure.
#     """
#     own = ax is None
#     if own:
#         _, ax = _subplots(figsize=(5, 3))
#     edges = np.linspace(0, 1, bins + 1)
#     keys = list(es)
#     for k, name in enumerate(keys):
#         c = ORDINAL[k % len(ORDINAL)] if ordinal else style(name, keys)["color"]
#         dens, _ = np.histogram(es[name], edges, density=True)
#         ax.stairs(dens, edges, color=c, lw=1.6, label=label(name))
#     ax.set_xlim(0, 1)
#     ax.set_yticks([])
#     ax.spines["left"].set_visible(False)
#     ax.grid(axis="y", visible=False)
#     ax.set_xlabel(xlabel)
#     ax.set_title(title)
#     if own:
#         ax.legend(loc="best")
#     return ax.figure


# def overview_grid(dfs: dict, covariate: str = "X2", e_col: str = "e", title: str = "", panel_size=(2.7, 2.3)):
#     """
#     Tổng quan các kịch bản: nửa trên là phân phối của covariate theo nhóm điều trị, nửa dưới là vùng chồng lấp của
#     e(X) thật; mỗi ô một kịch bản, các ô covariate chung trục x.

#     Tham số:
#         dfs: {tên kịch bản: DataFrame có cột covariate, A và e_col}.
#         panel_size: (rộng, cao) mỗi ô, inch.
#     Trả về: Figure.
#     """
#     names = list(dfs)
#     edges = np.linspace(*np.percentile(np.concatenate([d[covariate].to_numpy(float) for d in dfs.values()]), [0.5, 99.5]), 41)
#     fig, axes = _column(2 * len(names), panel_size, extra=1.0)
#     for j, name in enumerate(names):
#         d = dfs[name]
#         dist_by_group(d[covariate], d["A"], ax=axes[j], edges=edges, xlabel=covariate,
#                       title=f"{label(name)} · phân phối {covariate} theo nhóm")
#         ps_overlap(d["A"], d[e_col], ax=axes[len(names) + j], xlabel="e(X) thật",
#                    title=f"{label(name)} · e(X) thật theo nhóm")
#     _legend(fig, PS_HANDLES)
#     _title(fig, title)
#     return fig


# def weighted_density(x, weights: dict, ax=None, bins=None, title: str = "", xlabel: str = "", colors=None):
#     """
#     Mật độ của x dưới nhiều bộ trọng số: khóa đầu tiên tô nền xám, các khóa sau là đường.

#     Tham số:
#         x: giá trị của biến; weights: {tên: trọng số}, None là không trọng số (thường là tổng thể, đặt đầu tiên).
#         bins: mép các khoảng; None thì chia 60 điểm từ phân vị 0.5% đến 99.5%.
#         colors: {tên: màu} cho các đường.
#         ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích.
#     Trả về: Figure.
#     """
#     own = ax is None
#     if own:
#         # TODO(chỉnh): `fig` không dùng; đổi thành `_, ax = ...`.
#         fig, ax = _subplots(figsize=(4.6, 3))
#     x = np.asarray(x, float)
#     if bins is None:
#         lo, hi = np.percentile(x, [0.5, 99.5])
#         bins = np.linspace(lo, hi, 60)
#     for k, (name, w) in enumerate(weights.items()):
#         dens, _ = np.histogram(x, bins, weights=w, density=True)
#         if k == 0:
#             ax.stairs(dens, bins, fill=True, color="#dcdcdc", label=name)
#         else:
#             ax.stairs(dens, bins, color=(colors or {}).get(name, CATEGORICAL[k - 1]), lw=2, label=name)
#     ax.set_xlabel(xlabel)
#     ax.set_title(title)
#     ax.grid(axis="y", visible=False)
#     ax.set_yticks([])
#     ax.spines["left"].set_visible(False)
#     if own:
#         ax.legend(loc="best")
#     return ax.figure


def forest(est: pd.DataFrame, ax=None, truth: float | None = None,
           title: str = "Khoảng tin cậy 95% của ước lượng ATE", order=None):
    """
    Forest plot trên một mẫu: mỗi hàng một phương pháp, chấm tròn = ước lượng, thanh ngang có chặn += 1.96xSE.
    Phương pháp không có SE (matching) chỉ có chấm

    Tham số:
        est: bảng có cột estimator, est, se và (nếu có) truth; truth của dòng khác tham số truth (OW nhắm ATO) được
            đánh dấu bằng vạch đen trên hàng đó
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích
        truth: ATE thật
        order: thứ tự phương pháp
    Trả về: figure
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

    has_other_truth = False
    for i, (m, r) in enumerate(t.iterrows()):
        se = r.get("se", np.nan)
        ax.errorbar(r["est"], i, xerr=config.Z * se if np.isfinite(se) else None,
                    elinewidth=1.8, capsize=4, capthick=1.8, zorder=3, **_kw(style(m, order), ms=8))
        if np.isfinite(r.get("truth", np.nan)) and (truth is None or abs(r["truth"] - truth) > 1e-9):
            ax.plot(r["truth"], i, ls="", marker="|", ms=13, mew=2, color=INK, zorder=4)
            has_other_truth = True

    if has_other_truth:
        handles.append(Line2D([], [], color=INK, ls="", marker="|", ms=11, mew=2,
                              label="giá trị thật của estimand ở hàng đó"))

    _rows_axis(ax, [label(m) for m in t.index])
    ax.set_xlabel("Ước lượng ATE (khoảng tin cậy 95%)")
    ax.set_ylabel("Phương pháp")
    ax.set_title(title)
    if own:
        _legend(ax.figure, handles)
    return ax.figure


