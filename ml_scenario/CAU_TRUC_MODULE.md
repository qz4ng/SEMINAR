# Cấu trúc `ml_scenario/`

`ml_scenario/` so sánh các phương pháp học máy. Các module được chép từ `scenario_v2/` (cùng tên, cùng giao diện) và thêm bốn estimator: TMLE, DML-PLR, Causal Forest, BCF (mục 5); `learners` có vài điểm khác (mục 6). Notebook là nơi chạy, còn module chỉ cung cấp từng bước.

## 1. Thư mục

```
ml_scenario/
├── config.py          # cấu hình chung: seed gốc, số rep R, lưới n, chia GPU, đường dẫn data/ và results/
├── requirements.txt   # thư viện cần cho local và Kaggle
├── simulate/          # sinh dữ liệu, mỗi nhóm kịch bản một file; base.py: ghi/đọc dữ liệu mọi rep
├── learners/          # mô hình học e(X), μ0(X), μ1(X): glm, lasso, rf, gbm, mlp, sl, oracle; tune và cross-fit
├── balance/           # chẩn đoán balance/overlap; trim, clip, winsorize trọng số
├── estimator/         # naive, OLS, RA, IPTW, AIPW, OW, matching, TMLE, DML-PLR, Causal Forest, BCF
├── metrics.py         # đích ước lượng đúng cho từng dòng và bảng tóm tắt Monte Carlo
├── runner.py          # vòng Monte Carlo (kịch bản, tập hiệu chỉnh) x learner x estimator: ghi từng đợt, dừng trước giới hạn giờ, chạy tiếp được
├── selection.py       # chọn ứng viên theo quy tắc của SO_SANH_Y_TUONG.md (add_net: bias trừ AIPW-oracle), so hai tập hiệu chỉnh theo cặp, viết nhận xét ngắn từ số liệu
├── explore.py         # phân tích ngoài Monte Carlo: một mẫu, mẫu rất lớn (giới hạn khi n → ∞)
├── plots.py           # mọi hình của notebook, chung một style
├── notebook/          # nơi chạy
│   ├── L0.ipynb              # kịch bản mốc L0; tự chứa code, chưa gọi các module ở trên
│   ├── L0_Y_TUONG.md         # thiết kế của L0
│   ├── SO_SANH_S1_S3.ipynb   # so sánh 6 phương pháp x 6 learner, vòng 1 (S1 đến S3); gọi simulate/comparison.py, runner, selection
│   ├── SO_SANH_S2_S3_S6.ipynb # vòng 2, đợt 1 (S2, S3, S6 với n = 2000); đọc lại số liệu vòng 1 ở results/comparison/summary_S1_S3.csv
│   ├── SO_SANH_S4_S5_S7.ipynb # vòng 2, đợt 2 (S4, S5, S7, S4L); đọc lại raw của vòng 1 và đợt 1 ở results/comparison/raw/
│   ├── SO_SANH_S4b_S8.ipynb  # S4b (S4 với p = 12) và vòng 3 (S8), chung một phiên; đọc lại raw của vòng 1, đợt 1 và đợt 2
│   ├── SO_SANH_Y_TUONG.md    # thiết kế của loạt so sánh S1 đến S8
│   └── role_scenario/        # vai trò của biến: roles_test.ipynb (13 kịch bản, 45 tập hiệu chỉnh), thiết kế ở ROLE_Y_TUONG.md
├── data/              # do simulate ghi khi chạy: <nhóm>/<kịch bản>/n<n>.parquet (không đưa lên git)
├── results/           # do notebook ghi khi chạy: <nhóm>/raw, params, summary, figures, metadata
│   └── comparison/raw/       # raw của vòng 1 (n1000_rep*), đợt 1 (n2000_rep*), đợt 2 (S4S5S7_*); các notebook sau đọc lại nên phải push cùng code
└── tests/             # pytest cho từng module
```

Một nhóm kịch bản dùng cùng một tên ở mọi chỗ: `simulate/<nhóm>.py`, `data/<nhóm>/`, `notebook/<nhóm>_scenario/`, `results/<nhóm>/`.

## 2. Quan hệ giữa các module

- `simulate` chỉ sinh dữ liệu. Ngoài các covariate, `A` và `Y`, dữ liệu sinh ra còn có các cột sự thật (`e`, `tau`, …). Các cột này chỉ dùng để chẩn đoán và tính giá trị thật, không đưa vào learner.
- `learners` fit các hàm nuisance. Kết quả được dùng chung cho `balance` và `estimator`.
- `balance` sửa propensity score hoặc trọng số (trim, clip, winsorize). `estimator` ước lượng trên kết quả đã sửa đó.
- `estimator` chỉ chứa công thức ước lượng, không tự fit learner; riêng `causal_forest` và `bcf` tự fit rừng cho $\tau(X)$.
- `metrics` và `plots` chỉ đọc kết quả. `explore` gọi lại `learners`, `estimator` và `metrics` để phân tích một mẫu.
- `config` được mọi module và notebook dùng chung.

## 3. Luồng chạy một notebook

Luồng này dành cho notebook gọi module (mẫu: `scenario_v2/notebook/baseline.ipynb`).

1. **Nạp code:** tìm `ml_scenario/` ở local, trong Dataset của Kaggle, hoặc clone branch từ GitHub.
2. **Cài đặt:** chọn lưới n, số rep R, learner, và kế hoạch chạy (balance nào đi với những estimator nào).
3. **Xem một mẫu:** vẽ overlap, balance trước/sau trọng số, và ước lượng trên một mẫu. Khi cần thì thêm một mẫu rất lớn để xem giới hạn của từng estimator.
4. **Monte Carlo**, cho từng cặp (kịch bản, n):
   - `simulate` sinh mọi rep và ghi vào `data/`;
   - các rep chạy song song: `learners` fit nuisance → `balance` áp trọng số hoặc trim → `estimator` ước lượng;
   - giá trị thật đi theo đúng đích ước lượng: ATE, ATE trên phần được giữ sau trim, hoặc ATO với OW và DML-PLR;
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
- **Notebook so sánh (`runner.run`):** raw được ghi theo từng đợt 12 rep cho mọi kịch bản, và vòng chạy tự dừng trước giới hạn 12 giờ của Kaggle. Muốn chạy tiếp thì gắn output của lần trước làm Input rồi chạy lại. Đổi code learner hoặc estimator thì phải xóa raw của chính notebook đó, vì đợt đã có không được tính lại. Đổi `sl_base` mà giữ nguyên `n` cũng vậy. Notebook đợt 2 ghi raw với `tag="S4S5S7_"`, notebook S4b và S8 với `tag="S4bS8_"`, để không trùng tên file `n2000_rep*` của đợt 1.
- **Nhóm `role` (`runner.run_jobs`):** mỗi kịch bản có nhiều tập hiệu chỉnh, nên danh sách chạy là các bộ (kịch bản, tập, learners, estimators) và raw có thêm cột `analysis`. Mọi tập của một kịch bản dùng chung các mẫu. Các phần chạy cùng `n` phân biệt bằng `tag` ở đầu tên file. Đổi `clip` (ngưỡng chặn $\hat e$, 0 là không chặn) hoặc `tune_once` thì phải đổi `tag` hoặc xóa raw.
- **Kaggle:** thư mục code chỉ đọc, nên `data/` và `results/` được ghi ra `/kaggle/working`. Các rep được chia đều cho các GPU.

## 5. Bốn estimator thêm vào

Gọi bằng mã trong `estimate_all` / `PLAN`. Ký hiệu: $r_1=\frac{A}{\hat e}$, $r_0=\frac{1-A}{1-\hat e}$, $\hat v=A-\hat e$, $\hat u=Y-\hat m$, $\hat m=\hat e\hat\mu_1+(1-\hat e)\hat\mu_0$.

| Mã | Ước lượng | SE | Đích |
|---|---|---|---|
| `tmle` | $Y,\hat\mu_a$ đưa về $[0,1]$; $\operatorname{logit}\hat\mu_a^*=\operatorname{logit}\hat\mu_a+\hat\varepsilon_a$ với $\hat\varepsilon_a$ giải $\sum_i r_{a,i}(Y_i-\hat\mu^*_{a,i})=0$; $\hat\psi=\frac1n\sum_i(\hat\mu_1^*-\hat\mu_0^*)$ | $\mathrm{SD}(\psi_i)/\sqrt n$, $\psi_i$ như AIPW tại $\hat\mu^*$ | ATE |
| `dml_plr` | $\hat\theta=\sum_i\hat v_i\hat u_i/\sum_i\hat v_i^2$ | từ hàm ảnh hưởng $\hat v(\hat u-\hat\theta\hat v)/\overline{\hat v^2}$ | ATO (bằng ATE khi $\tau$ hằng) |
| `causal_forest` | honest forest cực tiểu $\sum_i(\hat u_i-\tau\hat v_i)^2$, $\hat\tau(X_i)$ out-of-bag; $\hat\psi=\frac1n\sum_i\psi_i$, $\psi_i=\hat\tau(X_i)+(r_{1,i}-r_{0,i})(\hat u_i-\hat v_i\hat\tau(X_i))$ | $\mathrm{SD}(\psi_i)/\sqrt n$ | ATE |
| `bcf` | $Y=\mu(X,\hat e)+\tau(X)A+\varepsilon$ (`stochtree`); trung bình hậu nghiệm của $\frac1n\sum_i\tau(X_i)$ | SD hậu nghiệm | ATE |

## 6. Learner khác `scenario_v2` ở đâu

Vì các điểm này, kết quả của `lasso`, `rf`, `mlp`, `sl` không so trực tiếp được giữa hai thư mục; `glm`, `gbm`, `oracle` giống nhau.

| Learner | `scenario_v2` | `ml_scenario` |
|---|---|---|
| `lasso` (PS) | 10 giá trị $C$ từ $10^{-4}$ đến $10^4$ | 30 giá trị $C$ từ $10^{-3}$ đến $10$ (`LASSO_CS`) |
| `rf` | tune và fit cuối đều 300 cây | tune 100 cây (`RF_TUNE_TREES`), fit cuối 300 cây |
| `mlp` | trần 300 epoch khi tune | trần 1000 epoch (`MAX_ROUNDS`) |
| `sl` (learner con) | `glm`, `lasso`, `rf`, `gbm`, `mlp` | `glm`, `lasso`, `rf`, `gbm`; bỏ `mlp` vì tune quá lâu (`SL_BASE`). Notebook có thể truyền `sl_base` vào `runner.run`; từ vòng 2 của loạt so sánh là `glm`, `lasso`, `gbm` |
| `sl` (PS) | tầng cuối logistic (phạt L2, có hệ số chặn) trên xác suất | $\operatorname{logit}\hat e=\sum_j w_j\operatorname{logit}\hat p_j$, $w_j\ge0$, không phạt, không hệ số chặn, không ép $\sum_j w_j=1$; $\hat p_j$ chặn vào $[0.001, 0.999]$ (`learners/nnlogit.py`) |
| `sl` (tune) | tune lại `rf`, `gbm` dù vừa tune xong trên cùng dữ liệu | lấy lại siêu tham số đã tune, kết quả không đổi (`_TUNED` trong `learners/tuning.py`) |
| `sl` | `make("sl")` không tune vẫn chạy | `make("sl")` báo lỗi nếu thiếu siêu tham số đã tune |
| mọi learner có tune | tune lại trong từng fold | mặc định như cũ; `tune_once=True` thì tune một lần trên cả mẫu rồi giữ siêu tham số đó ở mọi fold (nhóm `role` dùng cách này) |

Nhóm `role` cũng khác `scenario_v2`: thêm $C_3,\dots,C_{10}$, tương quan `rho`, cột `mu0` và bốn kịch bản confounder. Dữ liệu của chín kịch bản cũ không đổi.
