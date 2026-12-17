# Nhóm phân phối: cấu trúc của covariate

Nếu cấu trúc của covariate thay đổi, các phương pháp ước lượng ATE bị ảnh hưởng thế nào?

| Notebook | Thay đổi | Kịch bản |
|---|---|---|
| [shape_test.ipynb](shape_test.ipynb) | hình dạng phân phối: chuẩn, lệch, đuôi dày, hai đỉnh và tổ hợp | `baseline`, `outlier`, `skewed`, `bimodal`, `skewed_outlier`, `skewed_bimodal`, `outlier_bimodal` |
| [location_test.ipynb](location_test.ipynb) | kỳ vọng của $X_2$: $\mu_2\in\{0,\pm1,\pm2,7\}$, $\gamma\in\{0.5,1\}$ | `loc_mu<μ>_g<γ>` |
| [dispersion_test.ipynb](dispersion_test.ipynb) | phương sai của $X_2$: $v\in\{0.5,1,2,5,10\}$, $\gamma\in\{0.5,1\}$ | `disp_v<v>_g<γ>` |

DGP và kịch bản: `scenario_v2/simulate/distribution.py`.

## Mô hình sinh dữ liệu

| Biến | Phân phối |
|---|---|
| $X_1, X_2$ | thay đổi theo kịch bản; baseline $N(0;1)$ |
| $e(X)$ | $\sigma(\gamma_0+\gamma_1X_1+\gamma_2X_2)$, $\gamma_1=\gamma_2=\gamma$ |
| $A$ | $\text{Bernoulli}(e(X))$ |
| $\mu_0(X)$ | $0+0.5X_1+0.5X_2$ |
| $\tau(X)$ | $\tau_0=2$ |
| $Y$ | $\mu_0(X)+\tau_0A+\varepsilon$, $\varepsilon\sim N(0,1)$ |

Quy ước $N(\mu;\sigma^2)$ với $\sigma^2$ là phương sai. $\gamma_0$ hiệu chỉnh để $P(A=1)=0.5$ (ở nhóm vị trí: hiệu chỉnh một lần ở $\mu_2=0$ rồi giữ nguyên).

**Estimator:** naive, OLS, IPTW (Hájek), IPTW Horvitz-Thompson, AIPW, overlap weighting (ATO), matching 1-NN theo logit PS; thêm OLS/IPTW/AIPW sau `trim` và `clip_ps` (ngưỡng 0.01, 0.05, 0.1; biến `TREATS` trong notebook).

**Chỉ số:** bias, MC-SE, SD, SE/SD, RMSE, coverage CI 95%, độ rộng CI, tỉ lệ lỗi, ESS/n, trọng số lớn nhất, $\hat e$ min/max, tỉ lệ bị trim, |SMD| trước/sau.

## Cách chạy

1. **Local:** mở notebook từ bất kỳ thư mục nào bên trong `ra_causal/`; ô đầu tự tìm `scenario_v2/`. Chạy thử nhanh với `R=20` (biến môi trường, đặt trước khi mở kernel).
2. **Kaggle:** bật Settings → Internet: On. Ô đầu tự clone branch `scenario_v2` của GitHub vào `/tmp/SEMINAR` (hoặc dùng Dataset chứa `scenario_v2/` nếu đã gắn). Chỉ cần GPU T4×2 khi `LEARNERS` có `gbm`/`mlp`. `data/` và `results/` được ghi vào `/kaggle/working`. Nếu thiếu thư viện: `pip install -r /tmp/SEMINAR/scenario_v2/requirements.txt`.
3. Ô cài đặt của mỗi notebook có `LEARNERS` (mặc định `["glm"]`; thêm `"lasso", "rf", "gbm", "mlp", "sl", "oracle"`), `PLAN` (balance → estimator) và `KEEP_DATA`. Ô này in dung lượng `data/` ước tính trước khi sinh dữ liệu.
4. Chạy lại notebook sẽ bỏ qua các (kịch bản, n) đã có raw đủ learner/balance/estimator và đủ R rep. Muốn chạy lại từ đầu: xóa `results/<nhóm>/raw/<kịch bản>_n<n>.parquet`.

Kết quả: `results/<nhóm>/raw/`, `params/`, `summary_<notebook>.csv`, `failures_<notebook>.csv`, `metadata_<notebook>.json`, `figures/`.
