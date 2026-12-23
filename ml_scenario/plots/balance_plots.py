"""
Vẽ biểu đồ cho các hàm liên quan đến tác vụ check_balance
- SMD trước và sau khi cân bằng                                     love_plot
- so sánh SMD trước và sau khi gán trọng số của nhiều phương pháp   smd_dots
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from ._base import (_kw, _legend, _ref, _rows_axis, _subplots, _title, label, style)
from .theme import (AFTER, BEFORE, INK_2, INK_3, SURFACE)

LOVE_HANDLES = [Line2D([], [], ls="", marker="o", ms=8, mfc=BEFORE, mec=SURFACE, label="Trước cân bằng"),
                Line2D([], [], ls="", marker="o", ms=8, mfc=AFTER, mec=SURFACE, label="Sau cân bằng"),
                Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3)), label="|SMD| = 0.1")]


def love_plot(table: pd.DataFrame, ax=None, title: str = "Kiểm tra cân bằng của biến", threshold: float = 0.1):
    """
    Love plot: SMD có dấu của từng biến trước (chấm xanh dương) và sau cân bằng (chấm đỏ), sắp theo |SMD| trước;
    đường dọc tại 0 và tại |SMD| = threshold. Trục x tự co theo dữ liệu

    Tham số:
        table: balance.balance_table (index = tên biến; cột smd_before, smd_after nếu có). Cột in_model = False đánh
            dấu biến không có trong mô hình PS (chỉ mô phỏng mới đo được)
        ax: ô có sẵn để vẽ vào; None thì tạo hình riêng kèm chú thích
        threshold: ngưỡng cân bằng
    Trả về: figure
    """
    t = table.loc[table["smd_before"].astype(float).abs().sort_values(ascending=False).index]
    own = ax is None
    if own:
        _, ax = _subplots(figsize=(6, 0.4 * len(t) + 1.9))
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


# def love_grid(tables: dict, title: str = "", panel_width: float = 6.4):
#     """
#     Nhiều love plot xếp dọc, chung trục SMD.

#     Tham số:
#         tables: {tên ô: balance_table} (ví dụ mỗi kịch bản hoặc mỗi analysis một ô).
#         panel_width: bề rộng hình, inch.
#     Trả về: Figure.
#     """
#     nvar = max(len(t) for t in tables.values())
#     fig, axes = _subplots(len(tables), 1, figsize=(panel_width, (0.34 * nvar + 1.1) * len(tables) + 0.8), squeeze=False,
#                           sharex=True)
#     for ax, (k, t) in zip(axes.flat, tables.items()):
#         love_plot(t, ax=ax, title=label(k))
#     _legend(fig, LOVE_HANDLES)
#     _title(fig, title)
#     return fig


def smd_dots(smd: pd.DataFrame, ax=None, title: str = "", threshold: float = 0.1, order=None, before: str | None = None):
    """
    |SMD| của từng biến (hàng) dưới nhiều cách gán trọng số (mỗi cách một màu)

    Tham số:
        smd: bảng SMD, hàng = biến, cột = cách gán trọng số
        before: tên cột trước gán trọng số, vẽ màu xám
        order: danh sách đầy đủ các cách để giữ màu cố định khi chỉ vẽ một phần
        threshold: ngưỡng cân bằng
    Trả về: figure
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
