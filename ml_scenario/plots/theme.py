"""
theme.py - CẤU HÌNH của mọi hình: màu, nhãn, thông số metric, style matplotlib.
Đây là file duy nhất cần mở khi muốn đổi giao diện; không có hàm vẽ ở đây.

Quy ước chung:
- Màu theo thực thể, cố định: estimator luôn cùng màu ở mọi hình (ols xanh, iptw cam, aipw ngọc, ...); naive là mốc
  tham chiếu xám, nét đứt. Nhóm khác (analysis, chiến lược, kịch bản) lấy màu theo vị trí trong danh sách đầy đủ
  truyền vào (hue_order), nên lọc bớt series không đổi màu các series còn lại.
- Mọi series dùng chung chấm tròn, phân biệt bằng màu. A = 1 xanh lá, A = 0 cam; trước cân bằng xanh dương, sau đỏ.
- Tiêu đề căn giữa; tên trục đậm, chữ trên trục màu đen; chữ không mang màu series.
- Đường tham chiếu (0, 0.95, 1, ngưỡng 0.1, giá trị thật) nét đứt xám; lưới là đường mảnh màu nhạt.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from .. import config
from ..balance.check import E_CUT

#  màu và chữ
SURFACE, INK, INK_2, INK_3 = "#ffffff", "#000000", "#4d4d4d", "#9a9a9a"
GRID, AXIS, SHADE, LINK = "#e7e7e7", "#000000", "#f1f1f1", "#d4d4d4"
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647",
               "#7a3b12", "#13294b", "#b0189a", "#12c4e8"]
LINESTYLES = ["-", (0, (5, 2)), (0, (1.2, 1.6)), (0, (6, 2, 1.2, 2))]
ORDINAL = ["#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e", "#0a2c5c"]      # thứ bậc (ít -> nhiều)
SEQUENTIAL = LinearSegmentedColormap.from_list("seq", ["#f3f8fe", "#cce3fd", "#84b9f3", "#338ced", "#1b64be",
                                                       "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list("bias", ["#ec4647", "#efefef", "#257de0"])        # âm đỏ, dương xanh
COVERAGE = LinearSegmentedColormap.from_list("coverage", ["#ec4647", "#efefef", "#9dc8f7"])    # dưới 0.95 đỏ
TREAT, OVERLAP = {1: CATEGORICAL[0], 0: CATEGORICAL[7]}, "#a25acc"    # A = 1 xanh lá, A = 0 cam, phần chung màu ô liu
BEFORE, AFTER = CATEGORICAL[0], CATEGORICAL[7]                        # trước cân bằng xanh dương, sau đỏ
HIST, RED = "#89d896", "#d62728"                                      # cột histogram một biến, đường mật độ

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
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.labelcolor": INK, "axes.labelsize": 7,
        "axes.labelweight": "normal",
        "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "center", "axes.titlepad": 7,
        "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
        "xtick.color": INK, "ytick.color": INK, "xtick.labelsize": 7, "ytick.labelsize": 7,
        "xtick.major.size": 3, "xtick.major.width": 0.8, "ytick.major.size": 0, "ytick.minor.size": 0,
        "legend.frameon": False, "legend.fontsize": 8.5, "legend.labelcolor": INK, "legend.handlelength": 2.2,
        "legend.columnspacing": 1.6, "lines.linewidth": 1.8, "lines.markersize": 4,
        "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round", "errorbar.capsize": 0,
        "figure.titlesize": 12, "figure.titleweight": "bold", "figure.constrained_layout.use": True,
        "figure.constrained_layout.h_pad": 0.06, "figure.constrained_layout.w_pad": 0.06,
        "image.cmap": "Blues",
    })
