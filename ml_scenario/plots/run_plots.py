
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import matplotlib.pyplot as plt

from .theme import (
    AFTER, AXIS, BEFORE, CATEGORICAL, COVERAGE, DIVERGING, ESTIMATOR_ORDER,
    GRID, HIST, INK, INK_2, INK_3, LABELS, LINESTYLES, LINK, METRICS, ORDINAL,
    OVERLAP, RED, ROLE_COLOR, SEQUENTIAL, SHADE, SURFACE, TREAT, apply_style,
)
from ._base import label, order_of, save_fig, style
from .balance_plots import LOVE_HANDLES, love_plot, smd_dots
from .dag_plots import dag_grid, draw_dag, role_scatter
from .montecarlo_plots import box_grid, dot_grid, dumbbell, grouped_bars, heatmap, heatmap_grid, metric_grid
from .sample_plots import PS_HANDLES, dist_by_group, forest, ps_overlap

PLOT_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "dist_by_group": dist_by_group,
    "ps_overlap": ps_overlap,
    "forest": forest,
    "love_plot": love_plot,
    "smd_dots": smd_dots,
    "draw_dag": draw_dag,
    "dag_grid": dag_grid,
    "role_scatter": role_scatter,
    "dot_grid": dot_grid,
    "dumbbell": dumbbell,
    "box_grid": box_grid,
    "heatmap": heatmap,
    "heatmap_grid": heatmap_grid,
    "grouped_bars": grouped_bars,
    "metric_grid": metric_grid
}


def list_plots() -> tuple[str, ...]:
    """Trả về tên các hàm vẽ hiện có, theo nhóm chức năng."""
    return tuple(PLOT_FUNCTIONS)


def plot(name: str, *args: Any, show: bool = False, **kwargs: Any):
    """Gọi một hàm vẽ bằng tên, tùy chọn hiển thị ngay figure.

    Ví dụ:
        fig = plot("box_grid", raw, x="n", hue="estimator", show=True)

    Tham số `show` thuộc wrapper này, không được chuyển xuống hàm vẽ.
    """
    try:
        func = PLOT_FUNCTIONS[name]
    except KeyError as exc:
        choices = ", ".join(PLOT_FUNCTIONS)
        raise ValueError(f"Không có hàm vẽ {name!r}. Các hàm hiện có: {choices}") from exc

    apply_style()
    fig = func(*args, **kwargs)
    if show:
        plt.show()
    return fig


__all__ = [
    "AFTER", "AXIS", "BEFORE", "CATEGORICAL", "COVERAGE", "DIVERGING", "ESTIMATOR_ORDER", "GRID", "HIST",
    "INK", "INK_2", "INK_3", "LABELS", "LINESTYLES", "LINK", "METRICS", "ORDINAL", "OVERLAP", "RED",
    "ROLE_COLOR", "SEQUENTIAL", "SHADE", "SURFACE", "TREAT", "apply_style", "label", "order_of", "save_fig",
    "style", "LOVE_HANDLES", "love_plot", "smd_dots", "dag_grid", "draw_dag", "role_scatter", "box_grid", "dot_grid", "dumbbell", "grouped_bars",
    "heatmap", "heatmap_grid", "metric_grid", "PS_HANDLES", "dist_by_group", "forest", "ps_overlap", "PLOT_FUNCTIONS",
    "list_plots", "plot",
]