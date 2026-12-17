# Nhóm biến: kiểu dữ liệu và số lượng biến gây nhiễu

| Notebook | Câu hỏi | Kịch bản |
|---|---|---|
| [variable_type.ipynb](variable_type.ipynb) | Phần A: biến gây nhiễu định tính, cách mã hóa, rời rạc hóa biến liên tục | T0–T6 |
| [add_variable.ipynb](add_variable.ipynb) | Phần B: thêm $X_3$ với vai trò khác nhau, đưa vào hay không (S2/S3) | T0 (= V0), V1–V5 |
| [ols_unfavorable.ipynb](ols_unfavorable.ipynb) | Phần D: DGP phá lợi thế của OLS (heterogeneity, outcome phi tuyến, selection mạnh) | T0, H0–H3, M1a–c |

DGP, kịch bản, cách mã hóa (`analyses`, `design`, `covariates`, `omitted`, `cell_counts`): `scenario_v2/simulate/variable.py`. Ba notebook dùng chung kết quả T0 (cùng dữ liệu, cùng raw) và cùng bộ estimator naive, OLS, IPTW, AIPW, RA.

## DGP chung

$$
\operatorname{logit}e(X)=\gamma_0+\gamma_1X_1+\gamma_2g(X_2)\,[+\gamma_3X_3],\qquad
\mu_0(X)=\beta_0+\beta_1X_1+\beta_2h(X_2)\,[+\beta_3X_3],\qquad Y=\mu_0(X)+\tau(X)A+\varepsilon
$$

| Tham số | Giá trị |
|---|---|
| $\tau$ | 2 (H1, H2, H3: $\tau(X)$ thay đổi, $E[\tau]=2$) |
| $(\beta_0,\beta_1,\beta_2)$ | (0, 0.5, 0.5) |
| $(\gamma_1,\gamma_2)$ | (0.5, 0.5) (M1b/c: 1.0, 1.5) |
| $\gamma_0$ | hiệu chỉnh cho $P(A=1)$ mục tiêu (0.5; H0, H1b: 0.2), tính lại cho từng kịch bản |
| $\varepsilon$ | $N(0,1)$ |
| $n$ | {250, 500, 1000, 2000, 4000, 8000} |

**Giữ độ mạnh confounding tương đương:** với $X_2$ định tính, hiệu ứng theo mức được tâm hóa theo xác suất các mức và chuẩn hóa để $\mathrm{Var}(\gamma_2g)=\mathrm{Var}(\beta_2h)=0.25$ như baseline.

**SMD cho biến nhị phân/dummy:** $(\hat p_1-\hat p_0)/\sqrt{(\hat p_1(1-\hat p_1)+\hat p_0(1-\hat p_0))/2}$; không dùng VR cho biến nhị phân.

**Dung lượng:** mỗi notebook sinh khoảng 7–10 GB dữ liệu (chưa nén) với R = 1000. Trên Kaggle (`/kaggle/working` có giới hạn dung lượng), nếu thiếu chỗ đặt `KEEP_DATA = False` để xóa từng file dữ liệu ngay sau khi có raw; dữ liệu sinh lại được y hệt từ seed.

## Tài liệu tham khảo

- Angrist, J. D. (1998). Estimating the labor market impact of voluntary military service using social security data on military applicants. *Econometrica*, 66(2), 249–288.
- Lin, W. (2013). Agnostic notes on regression adjustments to experimental data: Reexamining Freedman's critique. *Annals of Applied Statistics*, 7(1), 295–318.
- Słoczyński, T. (2022). Interpreting OLS estimands when treatment effects are heterogeneous. *Review of Economics and Statistics*, 104(3), 501–509.
- Cochran, W. G. (1968). The effectiveness of adjustment by subclassification in removing bias in observational studies. *Biometrics*, 24(2), 295–313.
- Brookhart, M. A. et al. (2006). Variable selection for propensity score models. *American Journal of Epidemiology*, 163(12), 1149–1156.
- Austin, P. C. (2009). Balance diagnostics for comparing the distribution of baseline covariates between treatment groups in propensity-score matched samples. *Statistics in Medicine*, 28(25), 3083–3107.

## Cách chạy

1. **Local:** mở notebook từ bất kỳ thư mục nào bên trong `ra_causal/`; ô đầu tự tìm `scenario_v2/`. Chạy thử nhanh với `R=20` (biến môi trường, đặt trước khi mở kernel).
2. **Kaggle:** bật Settings → Internet: On. Ô đầu tự clone branch `scenario_v2` của GitHub vào `/tmp/SEMINAR` (hoặc dùng Dataset chứa `scenario_v2/` nếu đã gắn). Chỉ cần GPU T4×2 khi `LEARNERS` có `gbm`/`mlp`. `data/` và `results/` được ghi vào `/kaggle/working`. Nếu thiếu thư viện: `pip install -r /tmp/SEMINAR/scenario_v2/requirements.txt`.
3. Ô cài đặt của mỗi notebook có `LEARNERS` (mặc định `["glm"]`; thêm `"lasso", "rf", "gbm", "mlp", "sl", "oracle"`), `PLAN` (balance → estimator) và `KEEP_DATA`. Ô này in dung lượng `data/` ước tính trước khi sinh dữ liệu.
4. Chạy lại notebook sẽ bỏ qua các (kịch bản, n) đã có raw đủ learner/balance/estimator và đủ R rep. Muốn chạy lại từ đầu: xóa `results/<nhóm>/raw/<kịch bản>_n<n>.parquet`.

Kết quả: `results/<nhóm>/raw/`, `params/`, `summary_<notebook>.csv`, `failures_<notebook>.csv`, `metadata_<notebook>.json`, `figures/`.
