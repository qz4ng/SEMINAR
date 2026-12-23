"""
Vẽ biểu đồ thể hiện vai trò của các biến: 
vai trò biến    #role_scatter, draw_dag, dag_grid
"""
from __future__ import annotations

import textwrap

import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch

# thư viện từ các module, có thể thay đổi đường dẫn khác
from .. import config
from ._base import ( _legend, _subplots, _title)
from .theme import (INK, INK_2, INK_3, ROLE_COLOR, SURFACE)


# def role_scatter(table: pd.DataFrame, roles: dict, ax=None, title: str = "", x: str = "smd_A", y: str = "corr_XY_A"):
#     """
#     Mỗi biến quan sát một chấm: liên quan với A (SMD) và với Y sau khi bỏ A (tương quan riêng); màu = vai trò thật.

#     Tham số:
#         table: balance.role_diagnostics (index = tên biến).
#         roles: {biến: vai trò} từ simulate.role.classify_roles.
#         x, y: tên hai cột của table làm hoành độ và tung độ.
#         ax: ô có sẵn để vẽ vào; None thì tạo hình riêng.
#     Trả về: Figure.
#     """
#     own = ax is None
#     if own:
#         _, ax = _subplots(figsize=(6.4, 4.4))
#     ax.grid(axis="x", visible=True)
#     for v in (-0.1, 0.1):
#         _ref(ax, v, vertical=True)
#         _ref(ax, v)
#     seen = {}
#     for name, r in table.iterrows():
#         role = roles.get(name, "nhiễu")
#         c = ROLE_COLOR.get(role, INK_3)
#         ax.plot(r[x], r[y], ls="", marker="o", ms=10, mfc=c, mec=SURFACE, mew=1.5, zorder=3)
#         ax.annotate(name, (r[x], r[y]), xytext=(8, 5), textcoords="offset points", fontsize=8.5, color=INK)
#         seen[role] = c
#     ax.set_xlabel("SMD của X giữa A = 1 và A = 0 (liên quan A)")
#     ax.set_ylabel("tương quan riêng X–Y sau khi bỏ A (liên quan Y)")
#     ax.set_title(title)
#     ax.legend(handles=[Line2D([], [], ls="", marker="o", ms=8, mfc=c, mec=SURFACE, label=r) for r, c in seen.items()],
#               loc="best", fontsize=7.5)
#     return ax.figure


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
        _, ax = _subplots(figsize=(6, 5))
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