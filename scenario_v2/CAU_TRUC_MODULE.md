# Tổ chức lại `scenario/` thành các module dùng chung (`scenario_v2/`)

> Code đã viết theo tài liệu này (16/12/2026), chưa chạy Monte Carlo. Các phần mình thêm so với ý tưởng gốc được đánh dấu **(bổ sung)**. Chỗ code khác bản đề xuất trước được ghi ở mục 7.
>
> Code mới nằm riêng ở `ra_causal/scenario_v2/`. Code cũ ở `ra_causal/scenario/` (`baseline.ipynb`, `*_scenario/`) giữ nguyên để đối chiếu; đường dẫn file cũ trong tài liệu này tính từ `scenario/`.

## 0. Tóm tắt

**Đã chốt (16/12/2026):**

- **Phạm vi:** chỉ 4 nhóm trong `scenario/` là baseline, role, distribution, variable. `ml_scenario` giữ nguyên; sau khi đánh giá lại mới gộp.
- **Notebook điều khiển toàn bộ quy trình.** Mỗi kịch bản là một notebook, có markdown giải thích toán học. Notebook gọi lần lượt simulate → data → learners / balance / estimator → metrics, rồi ghi vào `results/<nhóm>/`. Chạy notebook xong thì mới có results. Không có `run.py`.
- **`notebook/` chia thư mục con theo kịch bản lớn:** `distribution_scenario/`, `role_scenario/`, `variable_scenario/`. Mỗi thư mục chứa các notebook nhỏ và một `README.md`. Riêng `baseline.ipynb` nằm ngay trong `notebook/`.
- **`config.py`** chứa cấu hình Monte Carlo (SEED, R, N_GRID, `seed_for`, `device_for`, ngân sách tune). Notebook import file này để dùng.
- **Tune theo từng rep (`per_rep`).** Việc tune lồng trong từng fold train của cross-fitting, nên fold held-out không ảnh hưởng tới việc chọn tham số.
- **GPU:**
  - gbm dùng XGBoost (`device="cuda"`), mlp dùng PyTorch. Mục tiêu là chạy trên Kaggle 2×T4.
  - glm, lasso và rf chạy CPU; rf dùng `RandomForest` của sklearn.
  - Mọi thư viện được ghi trong `requirements.txt`.
- **`data/`** lưu mọi rep.
- **`results/`** có một thư mục con cho mỗi nhóm, chứa file kết quả và ảnh.
- **Bỏ kịch bản `weak_overlap`.**

- **SE của IPTW:** hiệu chỉnh việc ước lượng PS (bản variable) khi learner là glm; plug-in IF với learner ML. Phương pháp ML nâng cao để sau.
- **Fit logit:** bản variable (statsmodels + `FitFailure`, không clip, không ridge).

---

## 1. Hiện trạng

### 1.1 Những gì đang lặp

| Chức năng | Số bản | Ở đâu |
|---|---|---|
| `est_naive / est_ols / est_iptw / est_aipw` | 7 | baseline; role `evaluation.py`; distribution `module/methods.py` và `module/evaluation.py`; 3 notebook variable |
| Fit propensity score (logit) | 6 | baseline (statsmodels); role và distribution (IRLS tự viết); 3 notebook variable (statsmodels + `FitFailure`) |
| Vòng Monte Carlo + bảng tóm tắt | 7 | `monte_carlo` / `run_mc` / `summarize_mc` ở mọi nhóm |
| SMD / VR / bảng balance | 5 | role `balance.py`; distribution `balance.py`; 3 notebook variable |
| Hiệu chỉnh γ0 bằng chia đôi để P(A=1) đạt mức đích | 4 | distribution; 3 notebook variable |
| Love plot, overlap PS, metric theo n | ≥ 6 | trong từng notebook |
| File trùng | 3 | `distribution_scenario/{methods,balance,distribution}.py` là bản cũ của `module/`; `run.ipynb` vẫn dùng bản cũ này và có cùng các hàm với `shape_test.ipynb` |

Riêng `variable_scenario` không có file `.py` nào: khoảng 3000 dòng code nằm trực tiếp trong 3 notebook.

### 1.2 Các bản không cho cùng kết quả, phải chốt khi gộp

| Điểm | Hiện có | Đề xuất |
|---|---|---|
| SE của IPTW | Role và variable hiệu chỉnh cho việc PS là ước lượng (influence function + score logistic). Distribution dùng SE plug-in, không hiệu chỉnh | Giữ cả hai, chọn bằng tham số. Mặc định: hiệu chỉnh khi learner là `glm`; plug-in IF khi learner là ML + cross-fit (mục 6) |
| Fit logit | Variable dùng statsmodels và báo lỗi rõ khi tách hoàn toàn hoặc không hội tụ. Role và distribution dùng IRLS + ridge 1e-8 + cắt bước, xử lý ngầm | Dùng bản của variable: `raise FitFailure("perfect_separation")`. Notebook ghi `status` rồi chạy tiếp, không dừng (mục 6) |
| Clip e | Distribution clip về [1e-12, 1−1e-12]; variable không clip | Learner không clip. Clip/trim là việc của `balance/methods.py` và có ghi lại |
| Seed Monte Carlo | Variable: `SeedSequence([SEED, code, n]).spawn(R)` (đúng). Role: seed theo *chunk của n_jobs*, nên đổi n_jobs là đổi kết quả. Distribution: một rng chạy tuần tự | Dùng chung `config.seed_for(...)` (mục 3.1) |
| SEED gốc | 20261021 (variable); 251 (role, distribution); 2026 (baseline) | Một hằng duy nhất trong `config.py` |
| Chọn covariate | Distribution loại các cột dành riêng; role dùng tập hiệu chỉnh ghi tường minh (C1, C2, Z, …) | Learner và estimator luôn nhận `covariates` tường minh; kịch bản cung cấp giá trị mặc định |
| Kịch bản distribution | Bản cũ có thêm `weak_overlap` và ghi nhãn `X2~Exp(1)-1`. `module/` ghi nhãn `X2~Exp(1)`, trong khi code sinh dữ liệu vẫn là `Exp(1) − 1` | **Bỏ `weak_overlap`**; sửa nhãn thành `Exp(1) − 1` |

---

## 2. Cấu trúc đề xuất

Mỗi nhóm kịch bản dùng cùng một tên ở mọi chỗ: `simulate/<nhóm>.py` ↔ `data/<nhóm>/` ↔ `notebook/<nhóm>_scenario/` ↔ `results/<nhóm>/`.

```
scenario_v2/
├── config.py                  # cấu hình Monte Carlo: SEED, R, N_GRID, seed_for(), device_for(), ngân sách tune
├── requirements.txt           # (bổ sung) thư viện + mô tả công dụng, dùng cho local và Kaggle
├── __init__.py
├── simulate/                  # sinh dữ liệu, một file cho mỗi nhóm kịch bản
│   ├── __init__.py
│   ├── base.py                # calibrate_intercept(), sigmoid, write(sim, ...)/load(sim, ...) parquet, size_gb()
│   ├── baseline.py
│   ├── role.py                # ← role_scenario/simulation.py
│   ├── distribution.py        # ← distribution_scenario/module/{distribution,location,dispersion}.py
│   └── variable.py            # ← dgp_T*, V*, H*, M* trong 3 notebook variable_scenario
├── learners/
│   ├── __init__.py            # LEARNERS, make(name, task, device, seed, early_stop, **params)
│   ├── spaces.py              # không gian tìm siêu tham số cho từng learner
│   ├── tuning.py              # tune(): CV + early stopping, chạy trong từng rep, từng fold
│   ├── mlp.py                 # MLP PyTorch bọc theo giao diện sklearn
│   └── nuisance.py            # fit_nuisance(): cross-fit → e_hat, mu0_hat, mu1_hat
├── estimator/
│   ├── __init__.py            # ESTIMATORS, NEEDS, ESTIMAND, needs(), estimate_all()
│   ├── _common.py             # FitFailure, check_rank(), check_ps(), hajek(), se_from_if()
│   └── naive.py  ols.py  ra.py  iptw.py (Hájek + HT)  aipw.py  ow.py  matching.py
├── balance/
│   ├── check.py               # ← "check_balance.py": SMD, VR, ESS, diagnostics() từng rep, role_diagnostics()
│   ├── methods.py             # apply(a, e, method): none, trim, clip_ps, winsorize; ngưỡng ghi trong tên: "trim:0.01"
│   └── rebalance.py           # ← "balance.py": áp method → bảng balance trước/sau
├── metrics.py                 # (bổ sung) summarize(): bias, SD, SE/SD, RMSE, coverage, MC-SE, tỉ lệ lỗi
├── plots.py                   # (bổ sung) mọi hình của notebook: lưới chỉ số, boxplot, heatmap, overlap PS, love plot, DAG...
├── explore.py                 # (bổ sung) phân tích ngoài MC: one_sample, large_sample, fwl, ols_weight, diagnostics_mc
├── notebook/                  # nơi chạy: mỗi kịch bản lớn một thư mục con, bên trong là các notebook nhỏ
│   ├── baseline.ipynb
│   ├── distribution_scenario/
│   │   ├── README.md
│   │   ├── dispersion_test.ipynb
│   │   ├── location_test.ipynb
│   │   └── shape_test.ipynb
│   ├── role_scenario/
│   │   ├── README.md
│   │   └── roles_test.ipynb
│   └── variable_scenario/
│       ├── README.md
│       ├── add_variable.ipynb
│       ├── ols_unfavorable.ipynb
│       └── variable_type.ipynb
├── data/                      # do simulate ghi, lưu mọi rep (gitignore)
│   └── <nhóm>/<kịch bản>/n<n>.parquet
├── results/                   # do notebook ghi, mỗi nhóm một thư mục con
│   └── <nhóm>/
└── tests/                     # (bổ sung) pytest: estimator, balance, simulate (so với code cũ), learner, metrics/plots
```

**Đổi tên so với ý tưởng gốc:**

| Gốc | Đề xuất | Lý do |
|---|---|---|
| `Simulate/`, `Data/` | `simulate/`, `data/` | Quy ước PEP 8; import phân biệt hoa/thường |
| `OLS.py`, `RA.py`, `ITPW.py` | `ols.py`, `ra.py`, `iptw.py` | PEP 8; sửa chính tả IPTW |
| `check_balance.py` (ở gốc và trong `balance/`) | `balance/check.py` | Để một chỗ. Nếu thích, vẫn giữ được tên `check_balance.py` |
| `balance/balance.py` | `balance/rebalance.py` | Tránh `from balance.balance import ...` trùng tên với package |
| "streaming" | trimming | Mình hiểu là trimming, tức cắt bỏ các quan sát có e cực đoan |
| `evaluation/run.py` (bản trước) | bỏ | Vòng Monte Carlo nằm trong notebook. `evaluation/` chỉ còn `metrics.py`, nên đưa file này lên gốc |

---

## 3. Chi tiết từng phần

### 3.1 `config.py`: cấu hình Monte Carlo

```python
from pathlib import Path
import os, zlib
import numpy as np

# Đường dẫn: trên Kaggle thư mục code chỉ đọc, nên data/ và results/ ghi ra /kaggle/working
ROOT = Path(__file__).resolve().parent
OUT = Path("/kaggle/working") if Path("/kaggle/working").exists() else ROOT
DATA_DIR, RESULTS_DIR = OUT / "data", OUT / "results"

# Monte Carlo
SEED = 20261021                          # seed gốc duy nhất
R = int(os.getenv("R", 1000))            # chạy thử nhanh: đặt R=20
N_GRID = (500, 1000, 2000)               # ví dụ; nhóm nào cần lưới khác thì khai báo trong notebook
ALPHA = 0.05                             # CI 95%

# Learner: ngân sách tune per rep
K_FOLDS = 5                              # cross-fitting
CV_FOLDS = 3                             # CV bên trong khi tune
N_ITER = 10                              # số cấu hình siêu tham số thử mỗi lần tune

# Phần cứng
try:
    import torch
    N_GPUS = torch.cuda.device_count()   # Kaggle T4 x2 → 2; máy local (RTX 3050) → 1
except ImportError:
    N_GPUS = 0
N_JOBS = int(os.getenv("N_JOBS", os.cpu_count()))

def seed_for(group: str, scenario: str, n: int, rep: int, stream: int = 0) -> np.random.SeedSequence:
    """stream 0 = dữ liệu; 1 = learner (chia fold, tune, random_state); 2 = mẫu lớn để tính truth."""
    return np.random.SeedSequence([SEED, zlib.crc32(f"{group}/{scenario}".encode()), n, rep, stream])

def device_for(rep: int) -> str:
    """Chia các rep đều cho các GPU."""
    return f"cuda:{rep % N_GPUS}" if N_GPUS else "cpu"
```

- `seed_for` dùng `zlib.crc32` thay cho cách hiện tại `sum((i+1)*ord(c))`, vì cách đó có thể cho hai tên khác nhau trùng mã. Cũng không dùng `hash()`, vì giá trị này đổi theo từng phiên Python.
- Mỗi rep có seed riêng, nên rep thứ r luôn ra cùng dữ liệu, bất kể n_jobs, số GPU hay thứ tự chạy.
- **Không** đặt vào config:
  - γ, β, τ: để trong `simulate/<nhóm>.py`;
  - ngưỡng trim: là mặc định trong chữ ký hàm `balance/methods.py` (0.05); mức khác ghi thẳng trong tên balance của `PLAN`, ví dụ `"trim:0.01"`, `"clip_ps:0.1"`;
  - lưới siêu tham số: để trong `learners/spaces.py`.
- Mỗi notebook ghi `results/<nhóm>/metadata_<notebook>.json` gồm config, kịch bản, learner, `PLAN`, phiên bản thư viện và số GPU (không có git commit: trên Kaggle không có repo).

### 3.2 `simulate/`

Mỗi file `simulate/<nhóm>.py` khai báo các kịch bản của nhóm và tuân theo cùng một hợp đồng:

```python
GROUP = "distribution"
SCENARIOS = {...}                                         # tên -> tham số của kịch bản

def generate(scenario, n, seed) -> pd.DataFrame: ...      # một rep; seed là int hoặc SeedSequence
def truth(scenario) -> float: ...                         # ATE tổng thể
def analyses(scenario) -> dict: ...                       # cách phân tích: tập biến / cách mã hóa
def design(df, scenario, analysis) -> np.ndarray: ...     # ma trận thiết kế CÓ cột chặn (OLS, PS, outcome)
def covariates(df, scenario, analysis) -> pd.DataFrame: ...  # cột kiểm tra balance
```

DataFrame trả về gồm:

- các covariate (role: kể cả biến ẩn; phân tích chỉ dùng biến quan sát qua `design`);
- `A`, `Y`;
- các cột sự thật `e`, `tau` (và `mu0`, `Y0`, `Y1` nếu kịch bản có). Các cột này dùng cho chẩn đoán, truth và learner `oracle`, không bao giờ đưa vào learner thật.

`simulate/base.py` có thêm:

- `write(sim, scenario, n, R)`: sinh mọi rep với `seed_for(sim.GROUP, scenario, n, rep, stream=0)` rồi ghi `data/<nhóm>/<kịch bản>/n<n>.parquet` (có cột `rep`, nén zstd, ghi theo khối rep ra file tạm rồi đổi tên). File đã có đủ R×n dòng thì bỏ qua; khác R thì báo lỗi.
- `load(sim, scenario, n)`: đọc lại file đó.
- `size_gb(n_grid, R, n_cols, n_scenarios)`: dung lượng chưa nén ước tính.
- Các helper đang bị trùng: `calibrate_intercept(lin, target)` (4 bản) và `sigmoid`.

### 3.3 `data/`: lưu mọi rep

- Một file cho mỗi (kịch bản, n), chứa mọi rep. Mọi learner, estimator và lần chạy lại đều đọc đúng cùng một bộ dữ liệu.
- **Dung lượng ≈ R × n × số cột × 8 byte.** Ví dụ R=1000, n=2000, 12 cột ≈ 190 MB cho mỗi (kịch bản, n). Nên tính tổng trước khi chạy:
  - Thư mục `/kaggle/working` có giới hạn dung lượng (khoảng 20 GB, nên kiểm tra lại mức hiện hành).
  - Ở local, đưa `data/` vào `.gitignore`.

### 3.4 `results/<nhóm>/`

```
results/
├── baseline/
├── role/
├── distribution/
│   ├── raw/<kịch bản>_n<n>.parquet        # mỗi dòng: rep × analysis × learner × balance × estimator
│   ├── params/<kịch bản>_n<n>.parquet     # siêu tham số đã chọn ở từng rep / fold / nuisance (JSON)
│   ├── summary_<notebook>.csv             # metrics.summarize(); một nhóm có nhiều notebook nên đặt theo notebook
│   ├── failures_<notebook>.csv            # đếm mã lỗi trong status
│   ├── figures/<notebook>_*.png
│   └── metadata_<notebook>.json
└── variable/
```

- Raw được ghi **theo từng (kịch bản, n)**. Nếu phiên chạy (Kaggle) bị ngắt, chạy lại notebook sẽ bỏ qua các file đã có.
- `params/` cho phép báo cáo phân phối các siêu tham số được chọn qua các rep. Đây là phần hữu ích khi dùng tune per rep.
- Cột của raw:

  ```
  scenario, n, rep, analysis, learner, balance, estimator, est, se, status, estimand, device, truth,
  treated_rate, e_min, e_max, max_weight, ess_ratio, trim_drop,
  max_abs_smd_before, max_abs_smd_after, omitted_smd_after (+ min_cell_count, empty_cell ở nhóm variable)
  ```

### 3.5 `learners/`

Learner không giữ tham số cố định: mọi siêu tham số được chọn từ dữ liệu của **từng rep**. Cùng một learner dùng cùng một thuật toán trên CPU hay GPU, chỉ khác `device`. Nhờ vậy, chạy local và chạy Kaggle so sánh được với nhau.

| Mã | e(X) (clf) | μa(X) (reg) | Học từ dữ liệu (per rep) | Early stopping | Device |
|---|---|---|---|---|---|
| `glm` | logistic không phạt (statsmodels) | OLS | (không có siêu tham số) | — | CPU |
| `lasso` | logistic L1 (`LogisticRegressionCV`) | `LassoCV` | λ bằng CV | — | CPU |
| `rf` | `RandomForestClassifier` | `RandomForestRegressor` | `min_samples_leaf`, `max_features` | — | CPU |
| `gbm` | `XGBClassifier` | `XGBRegressor` | `max_depth`, `learning_rate`, `min_child_weight`, `subsample` | có: `early_stopping_rounds` | cuda |
| `mlp` | MLP PyTorch | MLP PyTorch | số lớp/nút, lr, weight decay, dropout | có: patience trên validation | cuda |
| `sl` | stacking các learner trên | stacking | trọng số meta bằng CV | theo learner con | theo learner con |
| `oracle` | e thật | μ thật | — | — | — |

Ghi chú về chọn thư viện:

- glm, lasso và rf chạy CPU vì sklearn/statsmodels không có bản GPU. rf dùng `RandomForest` của sklearn, tức đúng thuật toán Breiman. Đặt `n_jobs=1` trong rf, vì các rep đã chạy song song bằng joblib; nếu để rf tự dùng nhiều nhân thì các tiến trình sẽ tranh nhau CPU.
- gbm dùng XGBoost thay cho LightGBM vì bản LightGBM pip không có CUDA. Mình đã thử ở máy local: `CUDA Tree Learner was not enabled in this build`.
- `sl` tune mọi learner con trong mỗi fold, nên là learner nặng nhất. Chỉ bật khi đủ thời gian.

**Tune per rep, lồng trong cross-fitting.** Với mỗi rep, mỗi nuisance (e, μ0, μ1) và mỗi fold k:

1. Lấy phần train của fold k (K−1 fold còn lại).
2. `tune()`: thử `N_ITER` cấu hình (`ParameterSampler` của sklearn). Mỗi cấu hình được đánh giá bằng `CV_FOLDS`-fold CV trên phần train này, với early stopping trên fold validation của CV trong. Thước đo là log loss cho clf và MSE cho reg.
3. Chọn cấu hình tốt nhất. Số cây (hoặc số epoch) lấy bằng trung bình `best_iteration` qua các fold CV trong.
4. Refit trên toàn bộ phần train của fold k, rồi dự đoán fold k (held-out).

Fold k không tham gia bất kỳ bước chọn tham số nào, nên dự đoán vẫn đúng nghĩa ngoài mẫu. `RandomizedSearchCV` không truyền `eval_set` riêng cho từng fold, vì vậy `tune()` phải tự viết vòng CV ngắn này.

**Chi phí tính toán:**

- Số lần fit cho mỗi rep và mỗi learner ≈ 3 nuisance × `K_FOLDS` × (`N_ITER` × `CV_FOLDS` + 1).
- Với 5 × (10 × 3 + 1), con số là 465 lần. Nhân với R=1000 thì được khoảng 465 000 lần cho mỗi (kịch bản, n, learner).
- Nên chạy thử 1 rep trên Kaggle để đo thời gian, rồi mới chọn R và `N_ITER` cho vừa thời gian một phiên. Phiên Kaggle có giới hạn thời gian và quota GPU theo tuần.

**GPU trên Kaggle 2×T4:**

- Notebook chạy song song các rep bằng joblib (`N_JOBS` tiến trình). Rep nào dùng `config.device_for(rep)`, nên rep chẵn chạy `cuda:0` và rep lẻ chạy `cuda:1`.
- Seed: XGBoost nhận `random_state` từ `seed_for(..., stream=1)`. PyTorch đặt `torch.manual_seed` và `torch.use_deterministic_algorithms(True)` (cần biến môi trường `CUBLAS_WORKSPACE_CONFIG=:4096:8`).
- Kết quả trên GPU có thể khác CPU ở các chữ số cuối. Vì vậy cột `device` được ghi vào raw.

**API:**

```python
make(name, task, device="cpu", seed=0, early_stop=False, **params)   # estimator kiểu sklearn
tune(name, task, X, y, seed, device) -> dict          # gồm cả n_estimators/epochs từ early stopping
fit_nuisance(X, a, y, learner, seed, device, need=("e", "mu"), k_folds, truth)
    -> dict(e, mu0, mu1, status={e, mu}, parametric, learner, params)
```

`ml_scenario/learners.py` đã có sẵn một cách làm cross-fit phân tầng theo A. Có thể đọc để tham khảo, nhưng không import và không chuyển code sang.

### 3.6 `estimator/`

Mỗi file là một phương pháp và chỉ chứa công thức, **không fit learner** (OLS tự giải bình phương tối thiểu của chính nó). Mọi estimator có chung chữ ký `estimate(a, y, X, nu, w) -> (est, se)`, cần phần nào thì lấy phần đó. `X` là ma trận thiết kế có cột chặn, `nu` là dict từ `fit_nuisance`, `w` là trọng số đã cân bằng lại (winsorize) hoặc `None`. `estimate_all(a, y, X, nu, methods, b)` nhận kết quả `balance.apply` (`b`), cắt mẫu khi trim, bắt lỗi và trả list dòng `{estimator, est, se, status, estimand}`.

| File | Dùng | Ước lượng | SE |
|---|---|---|---|
| `naive.py` | a, y | ȳ1 − ȳ0 | Welch |
| `ols.py` | a, y, X | hệ số của A trong Y ~ 1 + A + X | HC1 |
| `ra.py` | nu.mu0_hat, nu.mu1_hat (+ X khi glm) | mean(μ̂1 − μ̂0) | IF; có hiệu chỉnh khi glm (`est_ra` trong `ols_unfavorable.ipynb`) |
| `iptw.py` | a, y, nu.e_hat, w | Hájek (`iptw`) và Horvitz-Thompson (`iptw_ht`) | IF; Hájek hiệu chỉnh PS khi learner glm và balance `none` |
| `iptw.py` | như trên | `iptw_plugin`: cùng ước lượng Hájek | luôn plug-in IF (không hiệu chỉnh PS), để so với `iptw` |
| `aipw.py` | a, y, nu (cả 3) | mean(ψ) | sd(ψ)/√n |
| `ow.py` | a, y, nu.e_hat | Hájek với trọng số overlap; đích là **ATO** | IF |
| `matching.py` | a, y, nu.e_hat | 1-NN theo logit e, có caliper | hiện chưa có SE, cần ghi rõ trong báo cáo |

- Giữ quy ước hiện có: khi lỗi thì `raise FitFailure("lý do")`, notebook bắt lỗi và ghi vào `status`.
- `NEEDS = {"ols": (), "iptw": ("e",), "aipw": ("e", "mu"), ...}`; `needs(methods)` cho biết notebook cần fit nuisance nào.
- PS không bao giờ bị clip âm thầm: `e` ngoài (0, 1) làm IPTW/AIPW/matching báo `ps_at_boundary`. Muốn cắt thì chọn balance.
- OLS khác RA:
  - OLS ép X có cùng hệ số ở hai nhóm.
  - RA fit riêng từng nhóm. Khi learner là glm, RA bằng OLS có tương tác A×(X − X̄).
  - Giữ cả hai file.

### 3.7 `balance/`

- **`check.py`** (tức `check_balance.py`): `smd`, `variance_ratio`, `balance_table` trước và sau khi gán trọng số, ESS, overlap (tỉ lệ e nằm ngoài [ε, 1−ε], e min/max theo nhóm). Gộp từ role và distribution.
- **`methods.py`**: `apply(a, e, method, alpha=0.05, q=0.99) -> {method, e, w, keep}`.

| Method | Làm gì | Đích ước lượng sau khi áp |
|---|---|---|
| `trim` | bỏ quan sát có e ∉ [α, 1−α] | ATE trên vùng overlap, không còn là ATE gốc |
| `clip_ps` | ép e về [α, 1−α], giữ mọi quan sát | ATE |
| `winsorize` | cắt trọng số ở phân vị q | ATE |

  Bỏ `stabilize` (Hájek không đổi khi nhân trọng số từng nhóm với một hằng số) và `overlap` (trùng estimator `ow`, đích ATO).
  Notebook khai báo `PLAN = {balance: [estimator, ...]}` để chỉ chạy các estimator có nghĩa sau mỗi balance.

- **`rebalance.py`**: `rebalance(a, e, covs, method)` áp method rồi trả `(b, bảng balance trước/sau)`.
- **Truth phải theo đúng đích ước lượng** (`metrics.true_value`):
  - ATE không trim: ATE tổng thể `sim.truth(scenario)`;
  - với `trim`: truth = trung bình `tau` trên các quan sát được giữ, tính ở từng rep;
  - với `ow`: truth = ATO $= \sum e(1-e)\tau / \sum e(1-e)$ với e thật, tính ở từng rep.

  Nếu không làm vậy, cột bias sẽ đo so với sai đích.

### 3.8 `metrics.py` và `plots.py` (bổ sung)

- **`metrics.summarize(raw)`** lấy từ `summarize_mc` của `variable_type.ipynb`, bản đầy đủ nhất hiện có. Các chỉ số: bias, MC-SE của bias, SD thực nghiệm, SE trung bình, SE/SD, RMSE, coverage, MC-SE của coverage, độ rộng CI, tỉ lệ lỗi. Nhóm theo `(scenario, n, learner, balance, estimator)`.
- **`metrics.ratio_table(summary, key, num, den, metrics=("rmse",))`**: tỉ số chỉ số (mặc định RMSE) của các phân tích `num` so với `den` (ví dụ S3/S2, IPTW/OLS) theo từng n.
- **`plots.py`**: mọi hình mà các notebook cũ vẽ, dùng chung một style (`apply_style`), màu và marker cố định theo estimator/phân tích (`style`, `label`), nên cùng một estimator có cùng màu ở mọi hình. Mỗi hàm trả `fig`.
  - Kết quả MC: `metric_grid` (chỉ số theo n, dải MC-SE, đường giới hạn mẫu lớn), `dot_grid` (so sánh phân tích tại từng n), `box_grid`, `hist_grid`, `heatmap`, `heatmap_grid`, `dumbbell`, `grouped_bars`, `quadrant`.
  - Một mẫu: `ps_overlap`, `ps_grid`, `ps_lines`, `overview_grid`, `dist_by_group`, `weighted_density`, `love_plot`, `love_grid`, `smd_dots`, `forest`, `forest_grid`, `role_scatter`, `draw_dag`, `dag_grid`.
  - Hình nhiều ô xếp thành một cột: mỗi ô một hàng, đủ rộng, có tiêu đề riêng (ví dụ "n = 2,000 · RMSE"), không ghép ngang. Chú thích chung nằm dưới hình.
  - `metric_grid`/`dot_grid` báo lỗi nếu một điểm vẽ có nhiều dòng (ví dụ quên lọc learner), thay vì nối thành đường zigzag.
  - Notebook gọi `show(fig, tên)` (khai báo ở ô cấu hình): ghi `results/<nhóm>/figures/<notebook>_<tên>.png` bằng `save_fig` rồi hiển thị.
- **`explore.py`**: phần phân tích không phải Monte Carlo, dùng ở mục 4 và các hình cơ chế của notebook: `one_sample` (một mẫu: ê, balance, ước lượng), `large_sample` (giới hạn mẫu lớn, `N_LARGE` = 200 000), `fwl` (σ_res, SD(Ã)), `ols_weight` (trọng số ngầm của OLS), `diagnostics_mc` (chẩn đoán overlap trung bình qua R rep, không ước lượng).
- **`balance.smd`** trả `NaN` khi một nhóm có ít hơn 2 quan sát (overlap cực kém ở n nhỏ); `diagnostics` có thêm `e_outside` = tỉ lệ ê ngoài [0.05, 0.95].
- **`simulate.variable.variant(name, x3=(γ3, β3, ρ))`**: tạo kịch bản biến thể (quét ρ ở `add_variable`) mà không thêm vào danh sách kịch bản cố định.

### 3.9 `notebook/`: nơi chạy

Mỗi kịch bản lớn là một thư mục con trong `notebook/`, bên trong là các notebook nhỏ, giữ nguyên tên cũ:

| Notebook mới | Từ (trong `scenario/` cũ) | Ghi vào |
|---|---|---|
| `notebook/baseline.ipynb` | `baseline.ipynb` | `results/baseline/` |
| `notebook/role_scenario/roles_test.ipynb` | `role_scenario/roles_test.ipynb` | `results/role/` |
| `notebook/distribution_scenario/shape_test.ipynb` | `distribution_scenario/notebook/shape_test.ipynb` (bỏ `run.ipynb`, đây là bản cũ của notebook này) | `results/distribution/` |
| `notebook/distribution_scenario/location_test.ipynb` | `distribution_scenario/notebook/location_test.ipynb` | `results/distribution/` |
| `notebook/distribution_scenario/dispersion_test.ipynb` | `distribution_scenario/notebook/dispersion_test.ipynb` | `results/distribution/` |
| `notebook/variable_scenario/variable_type.ipynb` | `variable_scenario/variable_type.ipynb` | `results/variable/` |
| `notebook/variable_scenario/add_variable.ipynb` | `variable_scenario/add_variable.ipynb` | `results/variable/` |
| `notebook/variable_scenario/ols_unfavorable.ipynb` | `variable_scenario/ols_unfavorable.ipynb` | `results/variable/` |

Mỗi thư mục con có một `README.md`, lấy từ README hiện có của nhóm đó. README mô tả kịch bản lớn và liệt kê các notebook nhỏ. Kết quả vẫn ghi ra `results/<nhóm>/` ở gốc, không nằm trong thư mục notebook.

**Thứ tự các ô trong mỗi notebook:** giữ đúng trình tự mục và các ô markdown mô tả của notebook cũ tương ứng (tiêu đề, công thức DGP, câu hỏi, kỳ vọng, cơ chế). Chỉ các ô code đổi sang gọi hàm của `scenario_v2`; chỗ markdown cũ nhắc tên hàm, tên file hay đường dẫn cũ được sửa cho khớp. Bảng và hình dùng nhãn đọc được như bản cũ (ví dụ "1. var=1 (baseline)"), không dùng mã kịch bản trần. Ngoài ra:

1. Ô import (chạy được cả local lẫn Kaggle) và ô cài đặt (`N_GRID`, `R`, `LEARNERS`, `PLAN`, `KEEP_DATA`, `show`) thay cho ô tham số của bản cũ.
2. Vòng Monte Carlo (`one_rep`, `run`) đặt ở vị trí Monte Carlo của bản cũ; dữ liệu sinh bằng `simulate.base.write` ngay trong `run`.
3. Ô nhận xét và kết luận của bản cũ giữ tiêu đề (và dòng **Kỳ vọng** viết trước khi chạy), nội dung để "viết sau khi chạy", vì số liệu cũ không còn đúng khi seed và cách tính đã thống nhất.
4. Cuối notebook có mục **Phụ lục**: mô tả estimator, SE, chỉ số Monte Carlo, cách tái lập; ô lưu `summary_<notebook>.csv`, `failures_<notebook>.csv`, `metadata_<notebook>.json`; hình so sánh learner (chỉ vẽ khi có hơn một learner).

**Vòng Monte Carlo trong notebook** (giống nhau ở mọi notebook, chỉ gọi hàm từ module):

```python
def one_rep(df, scenario, n, rep):
    a, y = df["A"].to_numpy(), df["Y"].to_numpy(float)
    for analysis in sim.analyses(scenario):
        X = sim.design(df, scenario, analysis)
        for learner in LEARNERS:
            nu = fit_nuisance(X, a, y, learner, seed=config.seed_for(GROUP, scenario, n, rep, 1),
                              device=config.device_for(rep), need=NEED, truth=df)
            for bal, methods in PLAN.items():
                b = balance.apply(a, nu["e"], bal)
                diag = balance.diagnostics(a, b, sim.covariates(df, scenario, analysis), ...)
                for r in estimate_all(a, y, X, nu, methods, b):
                    rows.append({..., **r, "truth": metrics.true_value(df, r["estimand"], b, sim.truth(scenario)), **diag})

def run(scenario, n):   # đọc lại raw nếu đã đủ; không thì base.write -> Parallel(one_rep) -> ghi raw/ và params/
    ...
RAW = pd.concat([run(s, n) for s in SCENARIOS for n in N_GRID])
```


### 3.10 `requirements.txt` (bổ sung)

`scenario_v2/requirements.txt` được upload cùng code lên Kaggle. Phần lớn thư viện đã có sẵn trên Kaggle; cần bật Internet nếu phải `pip install`.

```
# scenario_v2/requirements.txt: thư viện cho module scenario_v2 (local + Kaggle 2×T4)
numpy>=1.24            # mảng, SeedSequence (config.seed_for)
pandas>=2.0            # DataFrame dữ liệu và kết quả
pyarrow>=14.0          # đọc/ghi parquet trong data/ và results/
scipy>=1.10            # expit, phân phối chuẩn cho CI
statsmodels>=0.14      # learner glm: logit, PerfectSeparationWarning → FitFailure
scikit-learn>=1.3      # lasso (LogisticRegressionCV, LassoCV), rf (RandomForest*, CPU), StratifiedKFold, ParameterSampler, stacking (sl)
xgboost>=2.0           # learner gbm (XGBClassifier/XGBRegressor), GPU qua device="cuda"
torch>=2.0             # learner mlp trên GPU; config.py đếm số GPU
joblib>=1.3            # chạy song song các rep
matplotlib>=3.7        # plots.py
```

Máy local hiện chưa cài `xgboost` và `torch`.

### 3.11 `tests/` (bổ sung)

1. **Test hồi quy, quan trọng nhất khi refactor:** trên cùng một DataFrame, estimator mới phải cho `(est, se)` giống hàm cũ trong notebook/file cũ (rtol 1e-10). So ở mức một bộ dữ liệu, không so ở mức MC, vì seed mới sẽ sinh dữ liệu khác.
2. **Seed:** sinh riêng rep r phải ra đúng rep r trong file `write()`. Cùng seed thì `fit_nuisance` cho cùng kết quả trên CPU.
3. **Estimator:** dùng nuisance `oracle` với n lớn, `|est − truth|` phải nằm trong vài lần SE.
4. **Balance:** khi hai nhóm giống hệt nhau thì SMD = 0 và VR = 1.

---

## 4. Luồng dữ liệu

Notebook gọi các module theo thứ tự. `results/` chỉ có sau khi notebook chạy xong.

```mermaid
flowchart TD
  CFG["config.py: SEED, R, N_GRID, seed_for, device_for"] --> NB["notebook/nhóm_scenario/*.ipynb"]
  NB -->|"1. sinh dữ liệu"| SIM["simulate/nhóm.py"]
  SIM --> DATA[("data/nhóm/: mọi rep")]
  DATA -->|"2. từng rep, song song trên GPU"| LRN["learners: tune per rep + cross-fit"]
  LRN -->|"e_hat"| BAL["balance: trọng số, mask"]
  LRN -->|"e_hat, mu0_hat, mu1_hat"| EST["estimator: est, se"]
  BAL -->|"w, keep"| EST
  EST --> RAW[("results/nhóm/raw, params")]
  RAW -->|"3. tóm tắt"| MET["metrics.py"]
  MET --> SUM[("results/nhóm/summary_notebook.csv")]
  SUM -->|"4. vẽ"| PLT["plots.py"]
  PLT --> FIG[("results/nhóm/figures")]
```

---

## 5. Thứ tự chuyển đổi

Xong bước nào thì chạy và kiểm tra bước đó rồi mới sang bước sau. Không xóa thư mục cũ cho tới bước cuối.

1. `config.py`, `requirements.txt`, `simulate/base.py` (`write`, `load`, `calibrate_intercept`, `sigmoid`).
2. `estimator/`: gộp 7 bản, viết test hồi quy cho từng bản cũ, chốt các điểm ở mục 1.2.
3. `balance/`: gộp bản của role và distribution.
4. `metrics.py` và `plots.py`: lấy `summarize_mc` và `analysis_style`/`save_fig` của `variable_type.ipynb` làm gốc.
5. Chuyển từng nhóm sang `simulate/<nhóm>.py` và `notebook/<nhóm>_scenario/`, chỉ dùng learner `glm`, theo thứ tự: distribution (đã là module; bỏ `weak_overlap`) → role → baseline → variable. Với mỗi nhóm, so `summary_<notebook>.csv` mới với kết quả cũ. Vì seed đổi, chênh lệch chấp nhận được là trong khoảng 2 MC-SE.
6. `learners/`: thêm lasso, rf, gbm, mlp, sl kèm tune per rep và early stopping. Chạy thử 1 rep trên Kaggle 2×T4 để đo thời gian, rồi chọn R và `N_ITER`.
7. Sau khi đối chiếu xong ở bước 5, xóa cả thư mục `scenario/` cũ (`baseline.ipynb` và `{distribution,role,variable}_scenario/`). Việc này xóa luôn các bản trùng `methods/balance/distribution.py`, `module/` và `run.ipynb`; test hồi quy với code cũ trong `tests/test_simulate.py` khi đó tự skip. Nếu muốn đổi tên `scenario_v2/` thành `scenario/`, sửa `scenario_v2` trong import của `tests/`, notebook, README và `.gitignore`.

---

## 6. Đã chốt (trước đây "còn cần bạn chốt")

1. **SE của IPTW:** hiệu chỉnh PS khi learner là `glm` và balance là `none`; plug-in IF trong các trường hợp khác.
2. **Fit logit:** bản của variable (statsmodels, `FitFailure`, không clip). Với role/distribution, kết quả có thể khác bản cũ ở các rep gần tách hoàn toàn: bản cũ vẫn ra số nhờ ridge, bản mới ghi lỗi.

## 7. Khác với bản đề xuất trước (ghi khi viết code)

- `simulate.base.write/load` nhận module `sim` thay vì tên nhóm; mỗi module simulate có thêm `analyses()`, `design()`, `covariates()` (variable thêm `omitted()`, `cell_counts()`).
- Raw có thêm cột `analysis` (tập biến / cách mã hóa) và `estimand`.
- Một nhóm có nhiều notebook nên summary, failures, metadata và hình đặt tên theo notebook.
- V0 trùng T0 nên không khai báo riêng: `add_variable` dùng T0 (cùng dữ liệu, cùng raw). Ba notebook variable chạy cùng bộ estimator (thêm `ra`) để dùng chung raw của T0.
- Location đặt tên theo μ thật (`loc_mu+7_g0.5`): bản cũ ghi "N(5;1)" nhưng code dùng μ = 7.
- Chưa chuyển: bootstrap SE (baseline), các phép tính lý thuyết FWL / giới hạn mẫu lớn (add_variable, ols_unfavorable), bảng so sánh SE plug-in và SE hiệu chỉnh (phụ lục role), tỉ lệ bị loại khi matching, các ngưỡng trim 0.01/0.1 (mới có 0.05).
