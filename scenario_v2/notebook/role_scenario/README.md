# Nhóm vai trò của biến

Khi tập biến hiệu chỉnh sai so với cấu trúc nhân quả thật (hiệu chỉnh thừa: thêm biến không nên hiệu chỉnh; hiệu chỉnh thiếu: bỏ sót hoặc đo sai biến cần hiệu chỉnh), các estimator ATE bị ảnh hưởng thế nào? Tham khảo: Hernán & Robins, *Causal Inference: What If*, chương 6–7; Cinelli, Forney & Pearl (2024), *A Crash Course in Good and Bad Controls*.

| Notebook | Nội dung |
|---|---|
| [roles_test.ipynb](roles_test.ipynb) | 9 kịch bản vai trò (confounder, instrument, precision, mediator, collider, M-bias, khuếch đại bias, proxy, tổng hợp), mỗi kịch bản nhiều chiến lược hiệu chỉnh; quét độ mạnh của cạnh đặc trưng |

DGP, kịch bản, chiến lược, quét tham số và các hàm DAG (`classify_roles`, `recommended_adjustment_set`): `scenario_v2/simulate/role.py`.

## Kịch bản

| Kịch bản | Tham số khác 0 | Biến quan sát |
|---|---|---|
| confounder | $g_{c1}=b_{c1}=1$ | $C_1$ |
| instrument | $g_{c1}=b_{c1}=1$, $g_z=1.5$ | $C_1, Z$ |
| precision | $g_{c1}=b_{c1}=1$, $b_p=1.5$ | $C_1, P$ |
| mediator | $g_{c1}=b_{c1}=1$, $\tau_d=a_m=b_m=1$ | $C_1, M$ |
| collider | $g_{c1}=b_{c1}=1$, $k_a=k_y=1$ | $C_1, K$ |
| m_bias | $g_{v1}=b_{v2}=1$, $k_{0,v1}=k_{0,v2}=1$ | $K_0$ |
| amplification | $g_z=1.5$, $g_u=0.5$, $b_u=1$ | $Z$ |
| proxy | $g_{c1}=b_{c1}=1$, $w_{noise}=1$ | $W$ |
| all | $g_{c1}=b_{c1}=0.7$, $g_{c2}=b_{c2}=0.5$, $g_z=0.8$, $b_p=1$, $\tau_d=a_m=b_m=1$, $k_a=k_y=1$, $g_{v1}=b_{v2}=0.5$, $k_{0,v1}=k_{0,v2}=0.8$ | $C_1, C_2, Z, P, K_0, M, K$ |

Ý nghĩa từng tham số: `role.PARAM_DOC`. Hiệu ứng tổng $\tau_d+a_mb_m=2$ ở mọi kịch bản.

**Estimator:** naive, OLS, IPTW (Hájek; SE hiệu chỉnh việc ước lượng PS bằng M-estimation khi learner là glm), AIPW; thêm `iptw_plugin` (cùng ước lượng IPTW, SE plug-in không hiệu chỉnh PS) để thấy phần hiệu chỉnh SE thay đổi coverage thế nào.

## SE của IPTW có hiệu chỉnh PS

Hệ estimating equations $\psi_i=\big[\tfrac{A_i}{e_i}(Y_i-\mu_1),\ \tfrac{1-A_i}{1-e_i}(Y_i-\mu_0),\ X_i(A_i-e_i)\big]$ với $e_i=\sigma(X_i^\top\gamma)$. Jacobian $B=\frac1n\sum_i\partial\psi_i/\partial\theta^\top$ có các khối $B_{1\gamma}=-\frac1n\sum_i\frac{A_i(1-e_i)}{e_i}(Y_i-\mu_1)X_i$, $B_{2\gamma}=\frac1n\sum_i\frac{(1-A_i)e_i}{1-e_i}(Y_i-\mu_0)X_i$, $B_{\gamma\gamma}=-\frac1n\sum_ie_i(1-e_i)X_iX_i^\top$. Hàm ảnh hưởng của $\hat\mu_1-\hat\mu_0$ cộng thêm số hạng $X_i(A_i-e_i)$ nhân $B_{\gamma\gamma}^{-1}$ (cài đặt trong `scenario_v2/estimator/iptw.py`, đã kiểm tra với sandwich số trong `tests/test_estimators.py`).

## Cách chạy

1. **Local:** mở notebook từ bất kỳ thư mục nào bên trong `ra_causal/`; ô đầu tự tìm `scenario_v2/`. Chạy thử nhanh với `R=20` (biến môi trường, đặt trước khi mở kernel).
2. **Kaggle:** bật Settings → Internet: On. Ô đầu tự clone branch `scenario_v2` của GitHub vào `/tmp/SEMINAR` (hoặc dùng Dataset chứa `scenario_v2/` nếu đã gắn). Chỉ cần GPU T4×2 khi `LEARNERS` có `gbm`/`mlp`. `data/` và `results/` được ghi vào `/kaggle/working`. Nếu thiếu thư viện: `pip install -r /tmp/SEMINAR/scenario_v2/requirements.txt`.
3. Ô cài đặt của mỗi notebook có `LEARNERS` (mặc định `["glm"]`; thêm `"lasso", "rf", "gbm", "mlp", "sl", "oracle"`), `PLAN` (balance → estimator) và `KEEP_DATA`. Ô này in dung lượng `data/` ước tính trước khi sinh dữ liệu.
4. Chạy lại notebook sẽ bỏ qua các (kịch bản, n) đã có raw đủ learner/balance/estimator và đủ R rep. Muốn chạy lại từ đầu: xóa `results/<nhóm>/raw/<kịch bản>_n<n>.parquet`.

Kết quả: `results/<nhóm>/raw/`, `params/`, `summary_<notebook>.csv`, `failures_<notebook>.csv`, `metadata_<notebook>.json`, `figures/`.
