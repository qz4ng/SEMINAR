# Kịch bản L0 — Ước lượng hiệu ứng điều trị trung bình

**Mục tiêu.** So sánh học máy với hồi quy logistic và hồi quy tuyến tính khi hai mô hình này mô tả đúng xác suất điều trị và kết quả trung bình trong từng nhóm. Đại lượng cần ước lượng là hiệu ứng điều trị trung bình (ATE), với giá trị thật bằng **1**.

## 1. Mô hình sinh dữ liệu

Bốn biến nền độc lập, cả bốn đều là biến gây nhiễu (ảnh hưởng cả điều trị lẫn kết quả):

$$
X_1,\dots,X_4\overset{\text{iid}}{\sim}\mathcal N(0,1)
$$

$$
\begin{aligned}
\operatorname{logit} e(X)&=\gamma_0+\gamma_1X_1+\gamma_2X_2+\gamma_3X_3+\gamma_4X_4, & A\mid X&\sim\operatorname{Bernoulli}(e(X)),\\
\mu_0(X)&=\beta_0+\beta_1X_1+\beta_2X_2+\beta_3X_3+\beta_4X_4, & Y&=\mu_0(X)+\tau_0A+\varepsilon,\quad \varepsilon\sim\mathcal N(0,\sigma^2),\quad \varepsilon\perp(X,A).
\end{aligned}
$$

| Tham số | Ý nghĩa | Giá trị |
|---|---|---|
| $p$ | tỷ lệ điều trị mục tiêu $P(A=1)$ | 0.5 |
| $\gamma_0$ | hệ số chặn của PS, hiệu chỉnh để đạt $p$ (mục 1.1) | 0 khi $p=0.5$ |
| $\gamma_1..\gamma_4$ | log odds ratio của điều trị khi $X_j$ tăng 1 độ lệch chuẩn | 0.5 (OR $\approx1.65$) |
| $\beta_0$ | hệ số chặn của outcome, không ảnh hưởng ATE | 0 |
| $\beta_1..\beta_4$ | thay đổi của $Y$ khi $X_j$ tăng 1 độ lệch chuẩn | 0.5 |
| $\tau_0$ | hiệu ứng điều trị, như nhau ở mọi cá thể | 1 |
| $\sigma$ | độ lệch chuẩn của nhiễu | 1 |

Cách đặt tham số giống `scenario/distribution_scenario` (`gamma`, `beta`, `tau0`, `target_treated`), mở rộng từ 2 lên 4 biến.

- $\mu_1(X)=\mu_0(X)+\tau_0$, nên ATE $=\tau_0=1$.
- Logistic theo $X_1..X_4$ và OLS theo $X_1..X_4$ trong từng nhóm là **đúng dạng hoàn toàn**.

| Cột dữ liệu | Nội dung | Ai dùng |
|---|---|---|
| `X1..X4`, `A`, `Y` | dữ liệu quan sát | phương pháp ước lượng |
| `e`, `mu0`, `Y0`, `Y1` | giá trị thật | tính chỉ số, kiểm tra |

### 1.1 Hiệu chỉnh $\gamma_0$

$\gamma_0$ chỉ dịch toàn bộ logit lên hoặc xuống; các $\gamma_j$ giữ nguyên. Nó được chọn để tỷ lệ điều trị bằng mục tiêu:

$$
E\big[\operatorname{expit}(\gamma_0+\gamma_1X_1+\dots+\gamma_4X_4)\big]=p
$$

- Phương trình không có nghiệm dạng đóng. Giải bằng chia đôi trên một mẫu tham chiếu lớn, giống `_calibrate_gamma0` trong `scenario/distribution_scenario`.
- Với $p=0.5$: phần $\gamma_1X_1+\dots+\gamma_4X_4$ đối xứng quanh 0, nên $\gamma_0=0$ chính xác.

### 1.2 Không chuẩn hóa và chuẩn hóa

Chuẩn hóa chỉ áp dụng cho phần chứa $X$, không gồm $\gamma_0$, $\beta_0$. Vì các $X_j$ độc lập, phương sai không có số hạng chéo:

$$
\operatorname{Var}\Big(\sum_j\gamma_jX_j\Big)=\sum_j\gamma_j^2=4\times0.25=1,\qquad
\operatorname{Var}\Big(\sum_j\beta_jX_j\Big)=\sum_j\beta_j^2=1
$$

Chuẩn hóa là trừ trung bình rồi chia độ lệch chuẩn:

$$
\frac{\sum_j\gamma_jX_j-m}{s},\qquad m=0,\qquad s=\sqrt{\textstyle\sum_j\gamma_j^2}=1
$$

Với $m=0$ và $s=1$, bản chuẩn hóa **trùng** bản không chuẩn hóa. Hệ số 0.5 được chọn chính để khỏi cần bước chuẩn hóa. Nếu đổi hệ số, chia phần chứa $X$ cho $s=\sqrt{\sum_j\gamma_j^2}$ (tương tự với $\beta$).

### 1.3 Tính chất của dữ liệu sinh ra (giá trị mặc định)

| Đại lượng | Giá trị | Từ đâu |
|---|---|---|
| Độ lệch chuẩn của $\operatorname{logit} e$ | 1 | mục 1.2 |
| 95% giá trị $e$ nằm trong | $[0.12,\ 0.88]$ | $\operatorname{expit}(\pm1.96)$ |
| $\operatorname{Var}(\mu_0)$ | 1 | mục 1.2 |
| $R^2$ baseline $=\operatorname{Var}(\mu_0)/(\operatorname{Var}(\mu_0)+\sigma^2)$ | 0.5 | |
| $P(A=1)$ | 0.5 | $\gamma_0=0$, mục 1.1 |
| ATE | 1 | $\tau_0=1$ |

## 2. Thiết kế mô phỏng

| Thành phần | Thiết lập |
|---|---|
| Cỡ mẫu | $n\in\{500,1000,2000,5000\}$, 200 lần lặp cho mỗi $n$. |
| Cross-fitting | Chia 5 fold phân tầng theo $A$. Mỗi cá thể được dự đoán từ 4 fold còn lại. Các phương pháp dùng chung dữ liệu và phân hoạch ở mỗi lần lặp. |
| Mô hình dự đoán (learner) | `glm` (logistic/OLS), `lasso`, `rf`, `gbm`, `sl`. Đối chứng `oracle` dùng các hàm thật $e,\mu_0,\mu_1$. |
| Ước lượng ATE | RA, IPTW (Hájek), AIPW, TMLE, DML-PLR, DML-IRM và BCF. Với BCF, chỉ điểm xu hướng đầu vào được cross-fit. |

AIPW và DML-IRM phải cho cùng ước lượng khi dùng cùng dự đoán và quy tắc xử lý xác suất. Riêng DML-PLR cần $E[Y\mid X]=\mu_0(X)+e(X)$, một hàm phi tuyến dù $\mu_0$ tuyến tính. [Chi tiết phương pháp](../CAU_TRUC_MODULE.md)

## 3. Kế hoạch đánh giá

**Kết quả chính** là độ chệch, độ lệch chuẩn giữa các lần lặp (SD), căn sai số bình phương trung bình (RMSE) và độ bao phủ ATE theo cỡ mẫu. Độ bao phủ là tỷ lệ khoảng 95% chứa 1, tính trên các lần lặp có khoảng hợp lệ và ghi rõ mẫu số. BCF dùng khoảng hậu nghiệm 95%.

| Kiểm chứng | Phân tích |
|---|---|
| **K1. Sai số dự đoán** | Tính RMSE ngoài mẫu của $\hat e,\hat\mu_0,\hat\mu_1$ so với giá trị thật trên cả $n$ cá thể. Báo cáo thêm trung bình $\hat e-e$ theo 10 nhóm phân vị của $e$. |
| **K2. Chọn biến** | Lưu hệ số Lasso ở từng fold. Với mỗi biến, tính tỷ lệ hệ số khác 0 trên $5R$ lần khớp tại mỗi $n$ ($R=200$), riêng cho $e,\mu_0,\mu_1$. Đối chiếu với độ chệch của IPTW–Lasso và AIPW–Lasso. |
| **K3. Điểm xu hướng và trọng số** | So phân phối $\hat e$ với $e$. Hồi quy $\operatorname{logit}e$ theo $\operatorname{logit}\hat e$ khi $0<\hat e<1$, ghi riêng tỷ lệ ở hai biên. Với IPTW, chặn xác suất vào $[0.01,0.99]$ và báo cáo tỷ lệ bị chặn, trọng số lớn nhất, cỡ mẫu hiệu dụng tương đối (ESS/$n$). |
| **K4. Độ chệch sau điều chỉnh** | Ở từng $n$, lập bảng độ chệch theo phương pháp và learner. Chia độ chệch trung bình sau điều chỉnh cho độ chệch trung bình của chênh lệch thô, tính trên cùng các lần lặp. |
| **K5. Ảnh hưởng của cỡ mẫu** | So sánh các chỉ số chính qua bốn cỡ mẫu. Báo cáo sai số Monte Carlo của độ chệch ($\mathrm{SD}/\sqrt R$) và tỷ số SE trung bình/SD khi có SE hợp lệ và SD dương. |
| **K6. Ảnh hưởng của cross-fitting** | Trên cùng dữ liệu, so sánh dự đoán ngoài mẫu 5 fold với huấn luyện và dự đoán trên toàn mẫu. Đánh giá lại K1, K3 và các chỉ số ATE. |
| **K7. IPTW với điểm xu hướng thật** | So sánh SD và độ chệch của IPTW–`oracle` với IPTW–`glm`, dùng cùng công thức Hájek và cùng ngưỡng chặn xác suất. |
