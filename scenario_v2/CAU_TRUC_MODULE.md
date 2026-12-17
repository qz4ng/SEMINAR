# Cấu trúc `scenario_v2/`

`scenario_v2/` gồm các module dùng chung cho 4 nhóm kịch bản: baseline, distribution, role, variable. Notebook là nơi chạy, còn module chỉ cung cấp từng bước. Thư mục `scenario/` cũ được giữ lại để đối chiếu.

## 1. Thư mục

```
scenario_v2/
├── config.py          # cấu hình chung: seed gốc, số rep R, lưới n, chia GPU, đường dẫn data/ và results/
├── requirements.txt   # thư viện cần cho local và Kaggle
├── simulate/          # sinh dữ liệu, mỗi nhóm kịch bản một file; base.py: ghi/đọc dữ liệu mọi rep
├── learners/          # mô hình học e(X), μ0(X), μ1(X): glm, lasso, rf, gbm, mlp, sl, oracle; tune và cross-fit
├── balance/           # chẩn đoán balance/overlap; trim, clip, winsorize trọng số
├── estimator/         # các phương pháp ước lượng ATE: naive, OLS, RA, IPTW, AIPW, OW, matching
├── metrics.py         # đích ước lượng đúng cho từng dòng và bảng tóm tắt Monte Carlo
├── explore.py         # phân tích ngoài Monte Carlo: một mẫu, mẫu rất lớn (giới hạn khi n → ∞)
├── plots.py           # mọi hình của notebook, chung một style
├── notebook/          # nơi chạy
│   ├── baseline.ipynb
│   ├── distribution_scenario/   # shape_test, location_test, dispersion_test + README
│   ├── role_scenario/           # roles_test + README
│   └── variable_scenario/       # variable_type, add_variable, ols_unfavorable + README
├── data/              # do simulate ghi khi chạy: <nhóm>/<kịch bản>/n<n>.parquet (không đưa lên git)
├── results/           # do notebook ghi khi chạy: <nhóm>/raw, params, summary, figures, metadata
└── tests/             # pytest cho từng module
```

Một nhóm kịch bản dùng cùng một tên ở mọi chỗ: `simulate/<nhóm>.py`, `data/<nhóm>/`, `notebook/<nhóm>_scenario/`, `results/<nhóm>/`.

## 2. Quan hệ giữa các module

- `simulate` chỉ sinh dữ liệu. Ngoài các covariate, `A` và `Y`, dữ liệu sinh ra còn có các cột sự thật (`e`, `tau`, …). Các cột này chỉ dùng để chẩn đoán và tính giá trị thật, không đưa vào learner.
- `learners` fit các hàm nuisance. Kết quả được dùng chung cho `balance` và `estimator`.
- `balance` sửa propensity score hoặc trọng số (trim, clip, winsorize). `estimator` ước lượng trên kết quả đã sửa đó.
- `estimator` chỉ chứa công thức ước lượng, không tự fit learner.
- `metrics` và `plots` chỉ đọc kết quả. `explore` gọi lại `learners`, `estimator` và `metrics` để phân tích một mẫu.
- `config` được mọi module và notebook dùng chung.

## 3. Luồng chạy một notebook

Notebook giữ trình tự và phần markdown của notebook cũ tương ứng; chỉ phần code chuyển sang gọi module.

1. **Nạp code:** tìm `scenario_v2/` ở local, trong Dataset của Kaggle, hoặc clone branch từ GitHub.
2. **Cài đặt:** chọn lưới n, số rep R, learner, và kế hoạch chạy (balance nào đi với những estimator nào).
3. **Xem một mẫu:** vẽ overlap, balance trước/sau trọng số, và ước lượng trên một mẫu. Khi cần thì thêm một mẫu rất lớn để xem giới hạn của từng estimator.
4. **Monte Carlo**, cho từng cặp (kịch bản, n):
   - `simulate` sinh mọi rep và ghi vào `data/`;
   - các rep chạy song song: `learners` fit nuisance → `balance` áp trọng số hoặc trim → `estimator` ước lượng;
   - giá trị thật đi theo đúng đích ước lượng: ATE, ATE trên phần được giữ sau trim, hoặc ATO với OW;
   - mỗi dòng (rep × phân tích × learner × balance × estimator) được ghi vào `results/<nhóm>/raw/`.
5. **Tóm tắt:** `metrics` gom raw thành bias, SD, SE/SD, RMSE, coverage, MC-SE và tỉ lệ lỗi.
6. **Vẽ:** `plots` vẽ hình, lưu vào `results/<nhóm>/figures/` rồi hiển thị.
7. **Phụ lục:** ghi summary, bảng lỗi và metadata (cấu hình, phiên bản thư viện) vào `results/<nhóm>/`.

```mermaid
flowchart TD
  NB["notebook"] --> CFG["config"]
  NB -->|"1. sinh dữ liệu"| SIM["simulate"]
  SIM --> DATA[("data/nhóm")]
  DATA -->|"2. từng rep, song song"| LRN["learners"]
  LRN --> BAL["balance"]
  LRN --> EST["estimator"]
  BAL --> EST
  EST --> RAW[("results/nhóm/raw")]
  RAW -->|"3. tóm tắt"| MET["metrics"]
  MET -->|"4. vẽ"| PLT["plots"]
  PLT --> FIG[("results/nhóm/figures")]
  NB -.->|"một mẫu, mẫu lớn"| EXP["explore"]
```

## 4. Chạy lại, chạy trên Kaggle

- **Seed:** mỗi bộ (nhóm, kịch bản, n, rep) có một seed riêng. Vì vậy rep thứ r luôn ra cùng dữ liệu, bất kể số tiến trình, số GPU hay thứ tự chạy.
- **Chạy lại:**
  - Nếu một (kịch bản, n) đã có đủ raw, notebook đọc lại raw đó thay vì chạy lại.
  - Phiên chạy bị ngắt thì chỉ cần chạy lại notebook; các phần đã xong sẽ được bỏ qua.
  - Các notebook cùng nhóm dùng chung raw nếu có cùng kịch bản.
- **Lỗi fit:** các trường hợp như tách hoàn toàn hay một nhóm quá nhỏ sau trim không làm notebook dừng. Lỗi được ghi vào cột `status` và tính vào tỉ lệ lỗi.
- **Kaggle:** thư mục code chỉ đọc, nên `data/` và `results/` được ghi ra `/kaggle/working`. Các rep được chia đều cho các GPU.
