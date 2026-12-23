"""
Tiện ích dùng chung cho sample.py và montecarlo.py bao gồm: 
nhãn, style của series, chú thích, đường tham chiếu, trục, bố cục, lưu hình
"""

from __future__ import annotations

import textwrap

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D

from .. import config
from .theme import (CATEGORICAL, ESTIMATOR_ORDER, INK_2, INK_3, LABELS, SURFACE, _EST_SLOT)

# nhãn và style
def label(v) -> str:
    """
    Điều chỉnh label của biểu đồ, nếu không có thì dùng giá trị mặc định
    Nếu muốn đổi tên thì truyền tên biểu đồ 
    return: tên biểu đồ (str)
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


# ------------------------------------------------------------------ bố cục, chú thích, trục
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
    # TODO(chỉnh): fig._suptitle là thuộc tính riêng của matplotlib, có thể đổi giữa các phiên bản. Dùng
    # fig.get_suptitle() (matplotlib >= 3.8) kèm fig.suptitle(new_text) để đặt lại tiêu đề đã xuống dòng.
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


def _ref(ax, value, vertical=False):
    """Đường tham chiếu đứt xám tại value: ngang, hoặc dọc khi vertical=True."""
    kw = dict(color=INK_2, lw=0.9, ls=(0, (4, 3)), zorder=1.5)
    (ax.axvline if vertical else ax.axhline)(value, **kw)


def _legend(fig, handles, ncol=None):
    """Chú thích chung đặt dưới hình; số cột tự tính theo bề rộng hình và nhãn dài nhất."""
    if handles:
        # hình một cột khá hẹp: số cột chú thích theo nhãn dài nhất, để chú thích không kéo rộng hình
        # TODO(chỉnh): 11 (ký tự/inch) và 6 (khoảng đệm) là số thực nghiệm ở cỡ chữ 8.5; đổi cỡ chữ legend
        # (hoặc dùng profile slide) thì chỉnh hai số này.
        fit = int(fig.get_figwidth() * 11 // (max(len(h.get_label()) for h in handles) + 6))
        fig.legend(handles=handles, loc="outside lower center", ncol=max(1, min(ncol or 7, len(handles), fit)))


def _title(fig, title):
    """Tiêu đề chung, căn giữa; chuỗi rỗng thì bỏ qua."""
    if title:
        fig.suptitle(title)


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
        t.set_fontweight("normal")


def _hist_bars(ax, heights, edges, color, alpha=1.0, name=None):
    """Cột histogram có viền đen giữa các cột."""
    ax.bar(edges[:-1], heights, np.diff(edges), align="edge", color=to_rgba(color, alpha), edgecolor="black", lw=0.5,
           label=name, zorder=2)


def _column(n, panel_size, extra=0.9):
    """Hình gồm n ô xếp dọc thành một cột, mỗi ô rộng ít nhất 6.4 inch. Trả (fig, danh sách ô)."""
    # TODO(chỉnh): 6.4 inch là bề rộng một cột, lặp lại ở nhiều hàm (dist_by_group, love_plot, heatmap, ...).
    # Nên đặt thành hằng số tên COL_WIDTH trong theme.py rồi thay mọi chỗ 6.4.
    w, h = max(panel_size[0], 6.4), panel_size[1]
    fig, axes = _subplots(n, 1, figsize=(w, h * n + extra), squeeze=False)
    return fig, list(axes[:, 0])
