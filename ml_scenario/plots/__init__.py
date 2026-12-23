"""
plots - Hình dùng chung cho mọi notebook (matplotlib, ảnh tĩnh). Mỗi hàm trả fig; save_fig ghi
results/<nhóm>/figures/<tên>.png. Bảng summary.csv là bản số của mọi hình.

Cấu trúc:
  theme.py       cấu hình (màu, nhãn, METRICS, style matplotlib): nơi chỉnh giao diện
  _base.py       tiện ích dùng chung (label, style, save_fig, legend, trục...)
  sample.py      hình dữ liệu một mẫu
  montecarlo.py  hình kết quả Monte Carlo
  demo.py        chạy thử mọi hình trên dữ liệu giả: plots.demo() hoặc plots.demo("love_plot")
Dùng như cũ: `from <gói> import plots; plots.metric_grid(...)`; mọi tên công khai đều re-export ở đây.

Muốn xem gì -> dùng hàm nào
  Phân phối một biến, có hoặc không chia theo A       dist_by_group
  Vùng chồng lấp propensity score                     ps_overlap (nhiều ô: ps_grid)
  Cân bằng covariate trước/sau                        love_plot (nhiều ô: love_grid)
  |SMD| dưới nhiều cách gán trọng số                  smd_dots
  Ước lượng + khoảng tin cậy trên một mẫu             forest
  Vai trò biến, DAG                                   role_scatter, draw_dag (nhiều DAG: dag_grid)
  Monte Carlo: metric theo n hoặc tham số quét        metric_grid
  Monte Carlo: so sánh kịch bản/chiến lược            dot_grid
  Monte Carlo: phân phối các ước lượng                box_grid (nhiều n), hist_grid (một n)
  Monte Carlo: bảng metric hai chiều                  heatmap, heatmap_grid

Hàm có tham số ax vẽ được vào ô có sẵn; không truyền ax thì tự tạo hình riêng kèm chú thích.
"""

# Thư mục plots/ che mất file ../plots.py cùng tên, nên `from ml_scenario import plots` không còn ra bản cũ.
# Các notebook chưa chuyển (SO_SANH_*, roles_test) vẫn cần plots.py cũ: nạp file đó và đưa mọi tên của nó ra đây.
# Notebook dùng bản mới thì import thẳng: from ml_scenario.plots import run_plots as plots
import importlib.util as _util
import sys as _sys
from pathlib import Path as _Path

_old_name = __name__.rpartition(".")[0] + "._plots_cu"
_old_spec = _util.spec_from_file_location(_old_name, _Path(__file__).parent.parent / "plots.py")
_old = _util.module_from_spec(_old_spec)
_sys.modules[_old_name] = _old
_old_spec.loader.exec_module(_old)
globals().update({k: v for k, v in vars(_old).items() if not k.startswith("__")})