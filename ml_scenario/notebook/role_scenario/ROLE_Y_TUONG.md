# Vai trò của biến: thêm kịch bản confounder, thêm phương pháp và learner

**Mục tiêu.** Viết lại `roles_test.ipynb` với đủ các kịch bản của README mới, và thay bốn phương pháp cũ bằng bộ phương pháp × learner của `l0-sosanhpp.ipynb`. Notebook trả lời hai câu hỏi:

1. Hiệu chỉnh thừa hoặc thiếu biến làm ước lượng ATE sai bao nhiêu, theo độ mạnh của lỗi và theo cỡ mẫu?
2. Đổi phương pháp hoặc learner có sửa được cái sai do chọn nhầm tập biến không?

| Nguồn | Lấy gì |
|---|---|
| `scenario/role_scenario/README.md` (branch `version_1.0`) | câu hỏi nghiên cứu, kịch bản, tham số |
| `scenario/role_scenario/roles_test.ipynb` (branch `version_1.0`) | cách trình bày: từng vai trò một mục, mỗi mục có tham số, bảng, ba hình, nhận xét |
| `l0-sosanhpp.ipynb` | 6 phương pháp × learner, cách chạy trên Kaggle, nhận xét viết tự động từ số liệu |
| `ml_scenario/` | code và cấu hình: learner, phương pháp, seed, cross-fitting, tune |

Notebook mới nằm ở `ml_scenario/notebook/role_scenario/roles_test.ipynb`. Bản cũ trong `scenario/` và `scenario_v2/` giữ nguyên.

## 1. Năm điểm đã chốt

Cả năm điểm làm theo cột **Đề xuất** (chốt ngày 19/12/2026).

| | Vấn đề | Đề xuất | Nếu không theo |
|---|---|---|---|
| **1** | Ở `multiple_confounder`, README đặt 5 hệ số $g=1$. Khi đó 19% cá thể có $e$ ngoài $[0.05,0.95]$ và ESS/n chỉ còn 0.15. Overlap kém sẽ lẫn vào ảnh hưởng của việc bỏ sót biến (mục 2.4) | Chỉ giảm hệ số vào $A$: $g_s=0.45$, $g_w=0.045$. Overlap trở về như kịch bản `confounder`. Giữ $b_s=1$, $b_w=0.1$ như README | Giữ $g=1$, $0.1$, nhưng phải hạ ngưỡng chặn $\hat e$ từ 0.01 xuống 0.001 |
| **2** | `rf` chiếm hơn nửa thời gian chạy | Bỏ `rf`, kể cả trong `sl`, như vòng 2 của loạt so sánh. Còn `glm`, `lasso`, `gbm`, `sl`, `oracle` | Có `rf`: khoảng 28 giờ thay vì 8.5 giờ cho 100 lần lặp |
| **3** | Không đủ giờ Kaggle để chạy mọi learner ở nhiều cỡ mẫu | Learner chỉ chạy ở $n=1000$ (như `l0-sosanhpp`), $R=100$, vừa một phiên. Cỡ mẫu và tham số thay đổi thì chạy với `glm`, $R=1000$ | $R=200$: khoảng 17 giờ, hai phiên |
| **4** | README chưa ghi hệ số cho hai kịch bản mở rộng ở mục 4 (tương quan, ngược chiều) | Cả bốn hệ số có độ lớn 0.7, riêng $b_2=-0.7$ ở kịch bản ngược chiều | Bạn cho giá trị khác |
| **5** | Chạy y như `l0-sosanhpp` (không `rf`) thì 100 lần lặp mất khoảng 23 giờ | Chọn siêu tham số một lần cho mỗi mẫu thay vì trong từng fold; BCF chỉ chạy với $\hat e$ của `glm` (mục 4.2) | Giữ nguyên: 23 giờ cho $R=100$, 46 giờ cho $R=200$ |

## 2. Kịch bản

### 2.1 Cơ chế sinh dữ liệu chung

Giữ cơ chế của `roles_test`, thêm $C_3,\dots,C_{10}$ và tương quan $\rho$. Hệ số bằng 0 nghĩa là không có cạnh.

$$
\begin{aligned}
&C_1,C_3,\dots,C_{10},Z,P,U,V_1,V_2,\epsilon_2\overset{\text{iid}}{\sim}N(0,1),\qquad C_2=\rho C_1+\sqrt{1-\rho^2}\,\epsilon_2\\
&W=C_1+w_{noise}\,\varepsilon_W,\qquad K_0=k_{0,v_1}V_1+k_{0,v_2}V_2+\varepsilon_{K_0}\\
&\operatorname{logit}e=\textstyle\sum_j g_{c_j}C_j+g_zZ+g_uU+g_{v_1}V_1,\qquad A\sim\operatorname{Bernoulli}(e)\\
&M=a_mA+\varepsilon_M\\
&Y=\tau_dA+\textstyle\sum_j b_{c_j}C_j+b_pP+b_uU+b_{v_2}V_2+b_mM+\varepsilon_Y\\
&K=k_aA+k_yY+\varepsilon_K
\end{aligned}
$$

Mọi $\varepsilon\sim N(0,1)$. ATE $=\tau_d+a_mb_m=2$ ở mọi kịch bản.

Mục 1 của README viết $A=\gamma_0+\gamma_1C+\epsilon_A$, tức $A$ liên tục. Notebook dùng $A\sim\operatorname{Bernoulli}(e)$ như mọi kịch bản còn lại.

### 2.2 Danh sách 13 kịch bản

- **In đậm:** tập biến được chạy với mọi learner (27 tập). Các tập còn lại chỉ chạy với `glm`.
- **✓:** tập hợp lệ theo tiêu chuẩn backdoor.
- **∅:** không hiệu chỉnh.

| Kịch bản | Tham số khác 0 | Tập hiệu chỉnh |
|---|---|---|
| `confounder` | $g_{c_1}=b_{c_1}=1$ | ∅, **{C1}** ✓ |
| `omitted_confounder` (mới) | $g_{c_1}=b_{c_1}=1$; $g_{c_2}=b_{c_2}=0.1$ | ∅, **{C1}**, **{C2}**, **{C1, C2}** ✓ |
| `multiple_confounder` (mới) | 5 biến mạnh $g_s=0.45$, $b_s=1$; 5 biến yếu $g_w=0.045$, $b_w=0.1$ | ∅, **5 mạnh – 0 yếu**, **0–5**, **3–2**, **4–5**, **5–5** ✓ |
| `correlated_confounder` (mới) | $g_{c_1}=b_{c_1}=g_{c_2}=b_{c_2}=0.7$; $\rho=0.6$ | ∅, **{C1}**, **{C1, C2}** ✓ |
| `opposite_confounder` (mới) | $g_{c_1}=b_{c_1}=g_{c_2}=0.7$; $b_{c_2}=-0.7$ | ∅, **{C1}**, {C2}, **{C1, C2}** ✓ |
| `instrument` | $g_{c_1}=b_{c_1}=1$; $g_z=1.5$ | ∅, **{C1}** ✓, **{C1, Z}** ✓ |
| `precision` | $g_{c_1}=b_{c_1}=1$; $b_p=1.5$ | ∅, **{C1}** ✓, **{C1, P}** ✓ |
| `mediator` | $g_{c_1}=b_{c_1}=1$; $\tau_d=a_m=b_m=1$ | ∅, **{C1}** ✓, **{C1, M}** |
| `collider` | $g_{c_1}=b_{c_1}=1$; $k_a=k_y=1$ | ∅, **{C1}** ✓, **{C1, K}** |
| `m_bias` | $g_{v_1}=b_{v_2}=1$; $k_{0,v_1}=k_{0,v_2}=1$ | ∅ ✓, **{K0}** |
| `amplification` | $g_z=1.5$; $g_u=0.5$; $b_u=1$ | ∅, **{Z}** ($U$ ẩn) |
| `proxy` | $g_{c_1}=b_{c_1}=1$; $w_{noise}=1$ | ∅, **{W}** ($C_1$ ẩn) |
| `all` | như README | ∅, {C1, C2} ✓, **{C1, C2, P}** ✓, {C1, C2, P, Z} ✓, **{C1, C2, P, Z, K0}**, {C1, C2, M}, {C1, C2, K}, **cả 7 biến** |

$\tau_d=2$ nếu không ghi. Tám kịch bản từ `instrument` trở xuống và `confounder` giữ tham số, tập biến của `roles_test`.

Tập ∅ không cần learner: khi không có biến nào, RA, IPTW, AIPW, TMLE và DML-PLR đều rút gọn thành hiệu hai trung bình, nên chỉ ghi một hàng **naive**.

### 2.3 Câu hỏi và phép so của nhóm confounder

Ký hiệu $\hat\theta_r(s)$ là ước lượng ở lần lặp $r$ khi hiệu chỉnh tập $s$. Mọi tập dùng chung mẫu, nên so theo từng lần lặp:

$$
\Delta(s,s')=\frac1R\sum_r\big[\hat\theta_r(s)-\hat\theta_r(s')\big],\qquad
\text{khác nhau rõ khi }\ \lvert\Delta\rvert>\frac{2\,\mathrm{SD}_r\big[\hat\theta_r(s)-\hat\theta_r(s')\big]}{\sqrt R}
$$

| Kịch bản | Câu hỏi của README | Cách trả lời |
|---|---|---|
| `confounder` | Hiệu chỉnh đúng thì sai số bao nhiêu? Không hiệu chỉnh thì sao? Phụ thuộc độ mạnh thế nào? | bias, RMSE, coverage của ∅ và {C1} trên lưới $g_{c_1}\times b_{c_1}$, mỗi hệ số nhận $0.5,1,1.5,2$ (16 điểm) |
| `omitted_confounder` | Bỏ sót biến mạnh có gây bias lớn hơn bỏ sót biến yếu không? | so $\lvert\Delta(\lbrace C_2\rbrace ,\lbrace C_1,C_2\rbrace )\rvert$ với $\lvert\Delta(\lbrace C_1\rbrace ,\lbrace C_1,C_2\rbrace )\rvert$ |
| `multiple_confounder` | (1) Chỉ chọn 5 biến mạnh có đủ không? | $\Delta(5\text{–}0,\ 5\text{–}5)$ |
| | (2) Bỏ sót nhiều biến yếu có hại hơn một biến mạnh không? | so $\lvert\Delta(5\text{–}0,\ 5\text{–}5)\rvert$ với $\lvert\Delta(4\text{–}5,\ 5\text{–}5)\rvert$, quét tỷ lệ yếu/mạnh $q=0.1,0.2,0.3,0.45$ |
| | (3) Bias, RMSE có đổi theo số biến bị bỏ sót không? | bỏ dần 0 đến 5 biến mạnh (giữ đủ biến yếu), rồi bỏ dần 0 đến 5 biến yếu (giữ đủ biến mạnh) |
| `correlated_confounder` | Tương quan có làm giảm tác hại của bỏ sót không? Hiệu chỉnh một biến có đủ không? | $\rho=0,0.3,0.6,0.9$; tỷ lệ bias còn lại $\mathrm{bias}(\lbrace C_1\rbrace )/\mathrm{bias}(\varnothing)$ tại từng $\rho$ |
| `opposite_confounder` | Hai biến ngược chiều có triệt tiêu bias không? Hiệu chỉnh một hay cả hai thì sao? | bias của bốn tập khi $b_{c_2}=0,-0.35,-0.7,-1.05$ |

Ở `correlated_confounder` dùng tỷ lệ thay vì so thẳng bias giữa các $\rho$, vì $\rho$ tăng thì tổng mức gây nhiễu cũng tăng: $\operatorname{Var}(\operatorname{logit}e)=0.98\,(1+\rho)$.

### 2.4 Vì sao chọn các hệ số này

**Công thức.** Với confounder chuẩn và độc lập, hiệu chỉnh tập $s$ (bỏ sót các biến còn lại) thì bias khi $n\to\infty$ là

$$
B(s)=\Big(\sum_{j\notin s}g_{c_j}b_{c_j}\Big)\;E\!\left[\frac{E[e(1-e)\mid C_s]}{\bar e_s(1-\bar e_s)}\right],\qquad \bar e_s=E[e\mid C_s]
$$

Mỗi biến đóng góp theo **tích** $g\cdot b$. Từ đó có hai hệ quả cho thiết kế:

- **Câu hỏi (2) cần quét $q$.** Với $g_w/g_s=b_w/b_s=q$, năm biến yếu đóng góp bằng $5q^2$ lần một biến mạnh. Ở $q=0.1$ của README, tỷ lệ này là $1/20$, nên công thức đã quyết định sẵn câu trả lời. Hai bên ngang nhau ở $q=1/\sqrt5\approx0.45$, vì vậy quét đến 0.45.
- **Biến yếu ở `omitted_confounder` đóng góp khoảng 0.01.** Muốn thấy mức này cần $R=1000$ ở $n=2000$ (sai số Monte Carlo của bias khoảng 0.0016), hoặc so theo cặp trên cùng mẫu như công thức $\Delta$.

**Overlap** (tính bằng tích phân số, với $e$ thật):

| Kịch bản | SD của logit $e$ | $e$ ngoài $[0.05,0.95]$ | ESS/n | Bias của IPTW chỉ do chặn $e$ ở 0.01 |
|---|---|---|---|---|
| `confounder`, $g=1$ | 1.00 | 0.3% | 0.76 | 0.000 |
| `confounder`, $g=2$ | 2.00 | 14.1% | 0.24 | 0.026 |
| `multiple_confounder`, README ($g=1$; $0.1$) | 2.25 | **19.0%** | **0.15** | **0.112** |
| `multiple_confounder`, đề xuất ($g=0.45$; $0.045$) | 1.01 | 0.4% | 0.75 | 0.000 |
| `correlated_confounder`, $\rho=0$ đến $0.9$ | 0.99 đến 1.36 | 0.3% đến 3.1% | 0.76 đến 0.57 | 0.000 đến 0.001 |
| `instrument`, $e$ theo $C_1$ và $Z$ | 1.80 | 10.2% | 0.33 | 0.007 |

Với hệ số của README, riêng bước chặn $e$ đã tạo bias 0.112, gấp đôi phần của cả năm biến yếu cộng lại (0.05). Đây là lý do của điểm 1 ở mục 1.

## 3. Phương pháp và learner

| Phương pháp | Cần learner dự đoán | Phần quét | Phần learner |
|---|---|---|---|
| Naive, OLS | không | ✓ | |
| RA | $\hat\mu_0,\hat\mu_1$ | ✓ | ✓ |
| IPTW (Hájek) | $\hat e$ | ✓ | ✓ |
| AIPW, TMLE, DML-PLR | $\hat e,\hat\mu_0,\hat\mu_1$ | ✓ | ✓ |
| BCF | $\hat e$; phần kết quả do rừng Bayes tự học | | ✓, chỉ với $\hat e$ của `glm` |

Naive và OLS giữ lại để đối chiếu với `roles_test` cũ. BCF không có ở phần quét vì mỗi lần khớp mất khoảng 9 giây.

| Learner | Nội dung |
|---|---|
| `glm` | logistic cho $e$, OLS từng nhóm cho $\mu_0,\mu_1$ |
| `lasso` | như `glm`, thêm phạt L1 |
| `gbm` | XGBoost |
| `sl` | Super Learner gộp `glm`, `lasso`, `gbm` |
| `oracle` | $e,\mu_0,\mu_1$ thật, kể cả biến ẩn; mỗi kịch bản **một hàng** để đối chiếu, không chạy BCF |

- **Cấu hình của `ml_scenario`:** cross-fitting 5 fold, CV 3 fold và 10 cấu hình khi tune, seed từ `config.seed_for`. Khác `l0-sosanhpp` ở chỗ tune một lần cho mỗi mẫu (mục 4.2), nên không so thẳng `gbm`, `sl` giữa hai notebook. Phần learner chặn $\hat e$ vào $[0.01,0.99]$ như `l0-sosanhpp`; phần quét không chặn, như `roles_test`.
- **`oracle` không gắn với tập hiệu chỉnh nào.** Cột $e$ trong dữ liệu là $e$ theo mọi biến tác động đến $A$, nên khi tập hiệu chỉnh thiếu biến thì nó không phải là đích của $\hat e$.
- **Phạm vi:** mọi quan hệ ở đây đều tuyến tính, nên `glm` đúng hoặc gần đúng dạng hàm. Phần learner đo hai việc: learner linh hoạt có sửa được tập biến sai không, và mất gì khi tập biến đã đúng. Learner nào tốt khi quan hệ phi tuyến là câu hỏi của [SO_SANH_Y_TUONG.md](../SO_SANH_Y_TUONG.md).

## 4. Hai phần chạy

### 4.1 Phạm vi

| | Phần quét | Phần learner |
|---|---|---|
| Trả lời | câu hỏi 1: độ mạnh của lỗi, cỡ mẫu | câu hỏi 2: phương pháp và learner |
| Learner | `glm` | `glm`, `lasso`, `gbm`, `sl`, `oracle` |
| Tập biến | cả 45 tập ở mục 2.2 | 27 tập in đậm, cộng `oracle` |
| Cỡ mẫu | 200, 500, 1000, 2000, 5000 | 1000 |
| Tham số | giá trị ở mục 2.2, thêm các phép quét | giá trị ở mục 2.2 |
| Số lần lặp | 1000; mỗi điểm quét 400 ở $n=2000$ | 100 |
| Thời gian | dưới 1 giờ | khoảng 8.5 giờ |

**Phép quét:** lưới $g\times b$, tỷ lệ $q$, số biến bị bỏ sót, $\rho$, $b_{c_2}$ (mục 2.3), cùng bảy phép quét có sẵn trong `roles_test` (`instrument`, `precision`, `mediator`, `collider`, `m_bias`, `amplification`, `proxy`).

### 4.2 Rút thời gian của phần learner

Giây cho mỗi tập biến trong một lần lặp, suy ra từ lần chạy `l0-sosanhpp` ($n=1000$, 4 nhân):

| | Như `l0-sosanhpp`, bỏ `rf` | Đề xuất |
|---|---|---|
| BCF | 37 (bốn lần, mỗi learner một lần) | 9 (một lần) |
| `gbm` | 61 (465 lần khớp) | 16 (105 lần khớp) |
| `sl`, dùng lại siêu tham số đã chọn | 17 | 17 |
| `glm`, `lasso` | 3 | 3 |
| **Tổng** | **118** | **45** |
| 100 lần lặp × 27 tập, 4 nhân | 23 giờ | **8.5 giờ** |
| 200 lần lặp | 46 giờ | 17 giờ |

**Chọn siêu tham số một lần cho mỗi mẫu.** Với từng hàm $e,\mu_0,\mu_1$, tune trên cả mẫu, rồi giữ siêu tham số đó khi cross-fitting. Dự đoán vẫn là ngoài fold; chỉ siêu tham số được nhìn thấy cả mẫu. Áp dụng cho `gbm` và phần `gbm` trong `sl`; mức phạt của `lasso` vẫn chọn bằng CV trong từng fold vì gần như không tốn thời gian. Đây là mặc định của gói DoubleML trong R, và nghiên cứu mô phỏng của Bach và cộng sự (2024, [arXiv 2402.04674](https://arxiv.org/abs/2402.04674)) kết luận rằng tune trên cả mẫu và tune trong từng fold cho kết quả tương đương.

**BCF chỉ chạy với $\hat e$ của `glm`.** Learner chỉ cung cấp cho BCF một biến đầu vào. Ở S1 của `l0-sosanhpp`, cũng là dữ liệu tuyến tính, RMSE của BCF nằm trong khoảng 0.067 đến 0.068 với cả năm learner.

**Kiểm tra trước khi áp dụng** (khoảng 15 phút, chạy một lần ở phiên đầu): `gbm` với AIPW trên tập {C1, C2, P} của `all`, 48 mẫu, tune theo cả hai cách trên cùng mẫu. Nếu sai số bình phương khác nhau quá 2 lần sai số chuẩn theo quy tắc hòa của `l0-sosanhpp` và cách mới kém hơn, thì quay lại tune trong từng fold.

**Những thứ không cắt:** cross-fitting 5 fold, 10 cấu hình khi tune, số vòng MCMC của BCF, 27 tập biến.

**Sai số do số lần lặp hữu hạn** ($\pm2$ sai số chuẩn, SD khoảng 0.066 như AIPW ở S1):

| | $R=100$ | $R=200$ |
|---|---|---|
| Bias | ±0.013 | ±0.009 |
| Coverage quanh 0.95 | ±0.044 | ±0.031 |

Các số giây là ước tính; `multiple_confounder` có 10 biến nên có thể lâu hơn. Phần quét ước từ lần chạy `roles_test` trên Kaggle: 9 giây cho 1000 lần lặp × 3 tập biến ở $n=2000$. Notebook chạy thử và tính lại trước khi vào vòng chính.

## 5. Chỉ số

| Chỉ số | Công thức | Dùng ở |
|---|---|---|
| Bias, SD, RMSE, coverage, SE/SD, tỷ lệ lỗi | như `l0-sosanhpp`, với ATE = 2 | cả hai phần |
| ESS/n, trọng số lớn nhất | như `roles_test` | cả hai phần |
| Bias mẫu lớn $B(s)$ | OLS và AIPW với `glm` trên một mẫu $n=2\,000\,000$ | gạch đen trên hình ở mục 5 và 7 của notebook, thay bản 300.000 dòng |
| Ảnh hưởng của đổi tập biến | $\Delta(s,s')$ ở mục 2.3, tính cho từng cặp (phương pháp, learner) | cả hai phần |
| Phần bias còn lại | $\mathrm{bias}(c,s)/B(s)$ với cặp $c$ và tập sai $s$; chỉ tính khi $\lvert B(s)\rvert\ge0.05$, dưới mức đó dùng $\Delta$ | phần learner |
| Tập biến hay cặp quan trọng hơn | $D_{\text{tập}}=\operatorname*{mean}_c\big[\max_s\mathrm{RMSE}-\min_s\mathrm{RMSE}\big]$ và $D_{\text{cặp}}=\operatorname*{mean}_s\big[\max_c\mathrm{RMSE}-\min_c\mathrm{RMSE}\big]$; kịch bản chỉ có một tập khác ∅ thì $D_{\text{tập}}$ tính thêm ∅, ghi ở cột riêng | phần learner |
| Sai số của $\hat e,\hat\mu$ so với hàm thật | RMSE | chỉ ở tập chứa đủ biến tác động đến $A$ và $Y$; tập khác dùng log-loss và $R^2$ |

- Mẫu lớn tăng lên 2 triệu dòng vì ở 300.000 dòng, sai số chuẩn khoảng 0.004, chưa đủ nhỏ so với mức 0.01 của biến yếu.
- `mediator` báo cáo thêm coverage so với hiệu ứng trực tiếp ($=1$), như `roles_test`.
- Chọn learner cho từng phương pháp dùng quy tắc của `l0-sosanhpp` và chỉ làm trên **tập hợp lệ (✓)**. Ở tập sai không chọn, chỉ báo cáo phần bias còn lại.

## 6. Bố cục notebook

| Mục | Nội dung | So với `roles_test` |
|---|---|---|
| 0–2 | Đặt vấn đề, cài đặt, khung lý thuyết | giữ; ô cài đặt lấy từ `l0-sosanhpp`; bảng phương pháp thêm RA, TMLE, DML-PLR, BCF |
| 3 | Mô hình sinh dữ liệu, DAG, bias mẫu lớn | thêm 4 DAG và 4 kịch bản mới |
| 4 | Kiểm tra dữ liệu, giới hạn của việc nhìn dữ liệu để chọn biến | giữ, thêm 4 kịch bản mới |
| 5.1–5.5 | `confounder`, `omitted`, `multiple`, `correlated`, `opposite` | 5.2 đến 5.5 là mới |
| 5.6–5.12 | `instrument`, `precision`, `mediator`, `collider`, `m_bias`, `amplification`, `proxy` | giữ, thêm phần learner |
| 6 | Quét tham số | thêm 5 phép quét của nhóm confounder |
| 7 | Kịch bản tổng hợp `all` | giữ, thêm phần learner |
| 8 | Tổng hợp: quy tắc từng vai trò | giữ bảng cũ, thêm bốn bảng ở dưới |
| 9–10 | Kết luận, lưu kết quả | kết luận viết sau khi có số liệu; bỏ phụ lục so hai cách tính SE của IPTW (mục 9 cũ) |

**Mỗi mục 5.x** gồm, theo thứ tự:

1. Tham số, cơ chế sinh dữ liệu, câu hỏi.
2. Phần quét: bảng ở $n=2000$ và ba hình A, B, C như hiện tại (theo tập biến, theo cỡ mẫu, boxplot).
3. Phần learner: ba bảng nhiệt cạnh nhau cho bias, RMSE, coverage. Mẫu cho `instrument`:

   | bias | RA | IPTW | AIPW | TMLE | DML-PLR | BCF |
   |---|---|---|---|---|---|---|
   | {C1} · `glm` | | | | | | |
   | {C1} · `lasso` | | | | | | |
   | {C1} · `gbm` | | | | | | |
   | {C1} · `sl` | | | | | | |
   | {C1, Z} · `glm` | | | | | | |
   | … | | | | | | |
   | `oracle` | | | | | | |

4. **Nhận xét** sinh từ số liệu của lần chạy: $\Delta$ khi đổi tập biến và có rõ hay không; cặp có RMSE nhỏ nhất và lớn nhất; phần bias còn lại ở tập sai. Các nhận xét cũ có ghi con số sẽ được thay, phần giải thích cơ chế giữ lại.

**Bốn bảng thêm ở mục 8:**

1. Phần bias còn lại của mọi cặp ở mọi tập sai.
2. $D_{\text{tập}}$ và $D_{\text{cặp}}$ theo từng kịch bản.
3. Learner được chọn cho từng phương pháp trên các tập hợp lệ, và cặp ít tệ nhất qua các kịch bản.
4. Nếu chọn tập biến theo khả năng dự đoán (log-loss của $\hat e$, $R^2$ của $\hat\mu$) thì sẽ chọn tập nào, đặt cạnh tập hợp lệ.

## 7. Code cần sửa trong `ml_scenario/`

| File | Sửa | Lý do |
|---|---|---|
| `simulate/role.py` | thêm $C_3$ đến $C_{10}$, $\rho$, 4 kịch bản, 5 phép quét, cột `mu0`, tập `oracle` | hiện chỉ có 9 kịch bản; thiếu `mu0` thì không tính được sai số của $\hat\mu$ và không chạy được `oracle`. Biến mới sinh sau biến cũ để dữ liệu 9 kịch bản cũ không đổi |
| `runner.py` | thêm `run_jobs`: chạy qua từng tập hiệu chỉnh; nhãn `tag` ở đầu tên file kết quả; `clip=0` để tắt bước chặn $\hat e$ | hiện mỗi kịch bản chỉ có một tập biến; hai phần chạy cùng cỡ mẫu sẽ ghi đè file của nhau |
| `learners/nuisance.py` | thêm `tune_once`: tune một lần cho mỗi mẫu; mặc định vẫn là trong từng fold | giảm thời gian (mục 4.2) |
| `selection.py` | thêm `set_effect`: $\Delta(s,s')$ theo từng lần lặp | mục 2.3 |
| `estimator/__init__.py` | RA giữ công thức SE khi chỉ $\hat e$ bị chặn | RA không dùng $\hat e$, nhưng hiện mất SE ở mọi lần lặp có cá thể bị chặn. Lỗi này chưa lộ ở `l0-sosanhpp` vì $X$ ở đó bị chặn nên $\hat e$ không bao giờ chạm ngưỡng |
| `tests/` | test cho kịch bản mới và cho `runner`; sửa test so với code cũ để chỉ so 9 kịch bản cũ | test hiện đòi danh sách kịch bản và tham số trùng hẳn bản cũ |

**Không ảnh hưởng đến các notebook `SO_SANH_*`.** Các notebook này dùng chung `runner.py`, `learners/` và `estimator/`, và mỗi phiên Kaggle lại clone code mới nhất của branch `scenario_v2`. Vì vậy:

- Code mới được viết ở branch riêng `role_learners`, và chỉ gộp vào `scenario_v2` sau khi `SO_SANH_S2_S3_S6.ipynb` đã chạy đủ số lần lặp.
- Khi không truyền tham số mới, `runner.run` giữ nguyên tên file kết quả, các cột, ngưỡng chặn 0.01 và cách tune. Cột tập hiệu chỉnh chỉ được ghi cho nhóm `role`; nếu ghi cả cho nhóm so sánh thì bảng tóm tắt sẽ tách đợt cũ và đợt mới thành hai hàng.
- Thêm test: `runner.one_rep` trên S2 và S6 cho ra đúng cùng cột và cùng số trước và sau khi sửa.

## 8. Chạy trên Kaggle

1. Push `ml_scenario/` lên branch `scenario_v2`, import notebook, bật *Internet*, chọn *Save & Run All*. Để *Accelerator: None*. Ô đầu tự clone code và cài `stochtree`.
2. Phần quét chạy trước, rồi đến phần learner. Phần learner chia thành đợt 8 lần lặp (khoảng 40 phút) và tự dừng trước giới hạn 12 giờ.
3. Một phiên đủ cho 100 lần lặp. Muốn chạy thêm thì tăng `R`, gắn output của phiên trước làm *Input* rồi chạy lại. Notebook vẫn ra đủ bảng và hình với số lần lặp đang có.
4. Chạy thử nhanh: đặt `R = 4` (phần learner) và `R_GLM = 20` (phần quét).

**Vì sao CPU.** Chỉ `gbm` chạy được trên GPU, kể cả phần `gbm` trong `sl`; `glm`, `lasso` và BCF chỉ chạy trên CPU. TPU không chạy được learner nào. Mỗi lần khớp `gbm` chỉ có khoảng 270 đến 1000 dòng, cỡ mà GPU thường không có lợi (chưa đo). Máy có nhiều nhân CPU hơn thì nhanh hơn mà không cần sửa code.

## 9. Không làm lần này

- Mục 6 của README: selection bias, sai số đo (ngoài `proxy`), sai dạng hàm, phi tuyến, hiệu ứng không đồng nhất.
- CATE: hiệu ứng là hằng số ở mọi kịch bản nên CATE bằng ATE.
- Learner học máy ở nhiều cỡ mẫu hoặc ở các điểm quét.
