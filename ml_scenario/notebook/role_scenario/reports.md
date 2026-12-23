# I. NOTE
Kịch bản này được phát triển từ kịch bản role_scenario, tuy nhiên, có thêm vài cập nhật về kịch bản cũ và thêm ý tưởng cho những kịch bản mới.
## 1.Thay đổi đối với kịch bản cũ:
### 1.1 Thay đổi tập hiệu chỉnh của các kịch bản

Thay đổi tập hiệu chỉnh với ý tưởng: "nếu không biết biến đóng vai trò gì trong DAG, chúng ta chọn ngẫu nhiên biến để hiệu chỉnh thì sai lệch mô hình thay đổi như thế nào đối với những tập hiệu chỉnh biến khác nhau?"

Ví dụ: nếu DAG xác định sai confounder và mediator, xác định biến là confounder nhưng thực tế nó là confounder (xác định sai DAG), chúng ta chọn hiệu chỉnh confounder (thực tế là mediator) thì sai lệch mô hình như thế nào với kỳ vọng là sai lệch sẽ lớn (trong khi thực tế, nếu chúng ta hiệu chỉnh đúng biến confounder thì mô hình sẽ cho sai lệch tương đối nhỏ).

Từ ý tưởng trên, chúng ta xây dựng tập hiệu chỉnh với quy tắc: mỗi lần chỉ hiệu chỉnh 1 biến để kiểm tra mức độ sai lệch khi hiệu chỉnh nhầm biến như thế nào với tất cả kịch bản (mỗi kịch bản đang phản ánh DAG có các biến vai trò khác nhau, ví dụ: DAG 1 chỉ có confounder và mediator, DAG 2 có confounder và collider,...)

**Chi tiết kịch bản mô phỏng được giới thiệu trong từng phần**

### 1.2 Mối tương quan giữa treatment và outcome trong kịch bản collider (chỉ mới dừng ở mức ý tưởng)

Đối với kịch bản kết hợp giữa confounder và collider, chúng ta biết rằng, khi hiệu chỉnh nhầm collider, DAG vô tình mở đường sau (backdoor) tạo ra mối tương quan giả giữa treatment và outcome. Đôi khi việc mở đường sau này khiến cho bias giảm, đôi khi khiến cho bias tăng. Chúng ta cần xác định rằng: "đối với những điều kiện nào, backdoor sẽ khiến cho bias giảm và bias tăng". 

Từ ý tưởng trên, chúng ta cần thêm việc kiểm chứng những trường hợp bias tăng và những trường hợp bias giảm để xác định được điều kiện bằng cách lặp kịch bản này với những điều kiện khác nhau.

**Chi tiết kịch bản mô phỏng được giới thiệu trong từng phần**

## 2. Cái mới đối với kịch bản cũ:
### 2.1 Kịch bản mở rộng 
Kịch bản confounder cũ chỉ đang sử dụng 1 biến confounder để đánh giá việc hiệu chỉnh confounder có giúp giảm sai lệch mô hình hay không. Từ đây, chúng ta đặt ra những câu hỏi khác như sau:

1. **omitted_confounder**: Khi chúng ta có 2 biến confounder, 1 biến có mức độ ảnh hưởng lên treatment và outcome mạnh, trong khi biến còn lại có mức độ yếu. Nếu chúng ta hiệu chỉnh thiếu biến confounder thì mức độ sai lệch mô hình như thế nào? Và mức độ sai lệch mô hình phụ thuộc như thế nào bởi mức độ ảnh hưởng của confounder?
2. **multiple_confouders**: Mở rộng của trường hợp 1. Nếu chúng ta có nhiều biến confounder (cụ thể chúng ta quan tâm đến 10 biến) với mức độ mạnh và yếu. Chúng ta quan tâm rằng nếu chúng ta chỉ hiệu chỉnh những biến mạnh thì có đủ để kiểm soát sai lệch mô hình chưa? Việc chúng ta bỏ sót các biến yếu có gây ảnh hưởng đến mô hình so với việc bỏ sót 1 biến mạnh hay không? 
3. **oposite_confounders**: Khi các confounders có những đặc trưng riêng: chiều ảnh hưởng của confounder. Chúng ta có confounder A với chiều tác động dương và confounder B với chiều tác động âm. Liệu 2 biến này có triệt tiêu lẫn nhau hay không? Nếu hiệu chỉnh sót biến thì mô hình sẽ sai lệch như thế nào?
4. **correlated_confounder**: Nếu các confounder có mức độ tương quan với nhau. Liệu chúng ta chỉ hiệu chỉnh 1 biến có đủ để kiểm soát sai lệch mô hình hay không?

### 2.2 Phương pháp
Phương pháp đang được sử dụng ở kịch bản cũ:
1. Đối với ước lượng ATE: Naive, OLS, RA, IPTW, AIPW
2. Đối với ước lượng propensity score và outcome: glm

Chúng ta kết hợp thêm các phương pháp mới:
1. Đối với ước lượng ATE: TMLE, DML, BCF
2. Đối với ước lượng propensity score và outcome: lasso, gbm, sl, oracle
# II. Chi tiết từng kịch bản
## 0. Kịch bản và tham số chung
### 0.1 Kịch bản sinh dữ liệu 
Thêm $C_3,\dots,C_{10}$ và tương quan $\rho$. Hệ số bằng 0 nghĩa là không có cạnh.

$$
\begin{aligned}
&C_1, C_3, \dots, C_{10}, Z, P, U, V_1, V_2, \epsilon_2 \overset{\text{iid}}{\sim} N(0,1), \qquad C_2 = \rho C_1 + \sqrt{1-\rho^2}\,\epsilon_2 \\
&W = C_1 + w_{\text{noise}}\,\varepsilon_W, \qquad K_0 = k_{0,v_1}V_1 + k_{0,v_2}V_2 + \varepsilon_{K_0} \\
&\text{logit}(e) = \sum_j g_{c_j}C_j + g_zZ + g_uU + g_{v_1}V_1, \qquad A \sim \text{Bernoulli}(e) \\
&M = a_m A + \varepsilon_M \\
&Y = \tau_d A + \sum_j b_{c_j}C_j + b_p P + b_u U + b_{v_2}V_2 + b_m M + \varepsilon_Y \\
&K = k_a A + k_y Y + \varepsilon_K
\end{aligned}
$$

Mọi $\varepsilon\sim N(0,1)$. ATE $=\tau_d+a_mb_m=2$ ở mọi kịch bản.
### 0.2 Tham số từng kịch bản
| Kịch bản | Tham số khác 0 | 
|---|---|
| `confounder` | $g_{c_1}=b_{c_1}=1$ | 
| `omitted_confounder`  | $g_{c_1}=b_{c_1}=1$; $g_{c_2}=b_{c_2}=0.1$ | 
| `multiple_confounder`  | 5 biến mạnh $g_s=0.45$, $b_s=1$; 5 biến yếu $g_w=0.045$, $b_w=0.1$ |
| `correlated_confounder`  | $g_{c_1}=b_{c_1}=g_{c_2}=b_{c_2}=0.7$; $\rho=0.6$ | 
| `opposite_confounder`  | $g_{c_1}=b_{c_1}=g_{c_2}=0.7$; $b_{c_2}=-0.7$ | 
| `instrument` | $g_{c_1}=b_{c_1}=1$; $g_z=1.5$ | 
| `precision` | $g_{c_1}=b_{c_1}=1$; $b_p=1.5$ | 
| `mediator` | $g_{c_1}=b_{c_1}=1$; $\tau_d=a_m=b_m=1$ | 
| `collider` | $g_{c_1}=b_{c_1}=1$; $k_a=k_y=1$ |
| `m_bias` | $g_{v_1}=b_{v_2}=1$; $k_{0,v_1}=k_{0,v_2}=1$ |
| `amplification` | $g_z=1.5$; $g_u=0.5$; $b_u=1$ | 
| `proxy` | $g_{c_1}=b_{c_1}=1$; $w_{noise}=1$ | 
| `all` | $g_{c_1}=0.7, b_{c_1}=0.7, g_{c_2}=0.5, b_{c_2}=0.5, g_z=0.8, b_p=1, \tau_d=1, a_m=b_m=1, k_a=k_y=1, g_{v_1}=b_{v_2}=0.5, k_0=0.8$ | 
### 0.3 Phương pháp ước lượng nhân quả
| Tên | Ý tưởng | Khi nào đúng | Phần quét | Phần learner |
|---|---|---|---|---|
| **Naive** | $\bar Y_1-\bar Y_0$ | chỉ khi can thiệp ngẫu nhiên | x | |
| **OLS** | hệ số của $A$ trong $Y\sim A+X$ | mô hình kết quả đúng dạng | x | |
| **RA** | $\frac1n\sum_i[\hat\mu_1(X_i)-\hat\mu_0(X_i)]$ | mô hình kết quả đúng | x | x |
| **IPTW** (Hájek) | trung bình có trọng số $1/\hat e$ và $1/(1-\hat e)$ | mô hình điều trị đúng | x | x |
| **AIPW** | RA cộng phần dư có trọng số | một trong hai mô hình đúng | x | x |
| **TMLE** | chỉnh $\hat\mu$ một bước theo $\hat e$ rồi lấy trung bình $\hat\mu_1^*-\hat\mu_0^*$ | một trong hai mô hình đúng | x | x |
| **DML-PLR** | hồi quy phần dư $Y-\hat m(X)$ theo phần dư $A-\hat e(X)$ | $\hat m,\hat e$ đủ tốt; đích là ATO, ở đây bằng ATE | x | x |
| **BCF** | rừng Bayes cho phần kết quả, $\hat e$ là một biến đầu vào | $\hat e$ chỉ hỗ trợ | | x, với $\hat e$ của `glm` |
Mọi quan hệ trong dữ liệu đều tuyến tính, nên `glm` đúng hoặc gần đúng dạng hàm: **sai lệch còn lại đến từ việc chọn biến, không phải từ dạng hàm**.
### 0.4 2 câu hỏi chính
| | Phần quét | Phần learner |
|---|---|---|
| Trả lời | câu hỏi 1: độ mạnh của lỗi, cỡ mẫu | câu hỏi 2: phương pháp và learner |
| Learner | `glm` | `glm`, `lasso`, `gbm`, `sl`, `oracle` |
| Tập biến | tất cả | chỉ những tập nhiều biến (cụ thể ở từng kịch bản) |
| Cỡ mẫu | 200, 500, 1000, 2000, 5000 | 1000 |
| Tham số | giá trị ở mục 2.2, thêm các phép quét | giá trị ở mục 2.2 |
| Số lần lặp | 1000; mỗi điểm quét 400 ở $n=2000$ | 100 |
**Note**: Có sự khác nhau giữa phần quét và learner do giới hạn thời gian huấn luyện nên chúng ta giảm số lần lặp và cỡ mẫu để không bị overtime. 

### 0.5 Bảng tổng quát
|STT|kịch bản	|vai trò khảo sát	|ATE tổng|quan sát|	ẩn	|tham số khác 0|
|---|---------|----------------|---------|--------|-----|--------------|
0 | `confounder` | confounder | 2.0 | C1 | - | $g_{c1}=1$, $b_{c1}=1$ |
1 | `omitted_confounder` | confounder | 2.0 | C1, C2 | - | $g_{c1}=1$, $b_{c1}=1$, $g_{c2}=0.1$, $b_{c2}=0.1$ |
2 | `multiple_confounder` | confounder | 2.0 | C1, C2, C3, C4, C5, C6, C7, C8, C9, C10 | - | $g_{c1}=0.45$, $g_{c2}=0.45$, $g_{c3}=0.45$, $g_{c4}=0.45$, $g_{c5}=0.45$, $g_{c6}=0.045$, $g_{c7}=0.045$, $g_{c8}=0.045$, $g_{c9}=0.045$, $g_{c10}=0.045$, $b_{c1}=1$, $b_{c2}=1$, $b_{c3}=1$, $b_{c4}=1$, $b_{c5}=1$, $b_{c6}=0.1$, $b_{c7}=0.1$, $b_{c8}=0.1$, $b_{c9}=0.1$, $b_{c10}=0.1$ |
3 | `correlated_confounder` | confounder | 2.0 | C1, C2 | - | $g_{c1}=0.7$, $b_{c1}=0.7$, $g_{c2}=0.7$, $b_{c2}=0.7$, $\rho=0.6$ |
4 | `opposite_confounder` | confounder | 2.0 | C1, C2 | - | $g_{c1}=0.7$, $b_{c1}=0.7$, $g_{c2}=0.7$, $b_{c2}=-0.7$ |
5 | `instrument` | instrument | 2.0 | C1, Z | - | $g_{c1}=1$, $b_{c1}=1$, $g_z=1.5$ |
6 | `precision` | precision | 2.0 | C1, P | - | $g_{c1}=1$, $b_{c1}=1$, $b_p=1.5$ |
7 | `mediator` | mediator | 2.0 | C1, M | - | $g_{c1}=1$, $b_{c1}=1$, $\tau_d=1$, $a_m=1$, $b_m=1$ |
8 | `collider` | collider | 2.0 | C1, K | - | $g_{c1}=1$, $b_{c1}=1$, $k_a=1$, $k_y=1$ |
9 | `m_bias` | collider tiền can thiệp | 2.0 | K0 | V1, V2 | $g_{v1}=1$, $b_{v2}=1$, $k_{0\_v1}=1$, $k_{0\_v2}=1$ |
10 | `amplification` | instrument + confounder ẩn | 2.0 | Z | U | $g_z=1.5$, $g_u=0.5$, $b_u=1$ |
11 | `proxy` | proxy của confounder | 2.0 | W | C1 | $g_{c1}=1$, $b_{c1}=1$, $w_{\text{noise}}=1$ |
12 | `all` | tất cả | 2.0 | C1, C2, Z, P, K0, M, K | V1, V2 | $g_{c1}=0.7$, $b_{c1}=0.7$, $g_{c2}=0.5$, $b_{c2}=0.5$, $g_z=0.8$, $b_p=1$, $\tau_d=1$, $a_m=1$, $b_m=1$, $k_a=1$, $k_y=1$, $g_{v1}=0.5$, $b_{v2}=0.5$, $k_{0\_v1}=0.8$, $k_{0\_v2}=0.8$ |

![alt text](figure/image.png)

**Bảng tổng quát từ notebook role_test.ipynb**

### 0.7 Cách tune tham số
#### Chia thành 2 giai đoạn:

**Giai đoạn 1: Chọn tham số tối ưu cho từng mô hình ước lượng $\hat{e}, \hat{\mu_0}, \hat{\mu_1}$**

- Đầu tiên, chia dữ liệu thành 5 fold và thực hiện cross-validation. Với từng hàm, dùng Random Search kết hợp K-fold crossing fitting + early stopping để tìm ra được bộ siêu tham số.
- Với mỗi tổ hợp siêu tham số, tính trung bình validation loss qua 5 fold và chọn bộ siêu tham số có validation loss thấp nhất.
- Thực hiện độc lập cho 3 hàm ước lượng. 

**Giai đoạn 2: Cố định siêu tham số và thực hiện cross-fitting 5 fold**
- Giữ nguyên bộ siêu tham số đã chọn
- Huấn luyện trên 4 fold và dự đoán trên fold còn lại.

Đây là cách tìm bộ siêu tham số độc lập sau đó kết hợp để giảm số lần tune tham số. Thay vì chúng ta sử dụng tune tham số trong từng vòng lặp cross-fitting, số bộ siêu tham số sẽ là tổ hợp của giá trị ước lượng $\hat{e}, \hat{\mu_0}, \hat{\mu_1} = 3 \times 5 \times 15 \times 5 = 1125$ với 3 mô hình, 5 vòng cross-fitting, 15 bộ siêu tham số, 5 fold. 

#### Global cross fitting hay Nested cross fitting 
- Global cross fitting: dùng toàn bộ mẫu để tìm bộ siêu tham số sau đó dùng bộ siêu tham số để thực hiện cross fitting trên 5 fold => Giam thời gian tuning và tiết kiệm thời gian tính toán. Tuy nhiên, nó dùng thông tin của cả mẫu để thực hiện tìm bộ siêu tham số nên có thể gây ra hiện tượng leakage. 
- Nested cross fitting: chia thành 5 fold, mỗi fold dùng 80% để train và 20% dữ liệu để test và tìm ra bộ siêu tham số tối ưu. => không dùng thông tin của outer validation để lựa chọn bộ siêu tham số. Tuy nhiên, thời gian tính toán cao hơn và các outer fold có thể dùng những cấu hình khác nhau. 

Vì vậy, chúng ta không cố dịnh dùng phương pháp bất định mà sử dụng kết quả thu được từ 2 phương pháp để lựa chọn phương pháp phù hợp cho pipeline bằng cách chạy pilot trước khi đưa vào dữ liệu thực và gán benchmark.

=> Đánh đổi giữa hiệu suất ước lượng và chi phí tính toán. 

#### Kết quả
| cách tune | bias | SD | RMSE | coverage | giây mỗi mẫu |
|---|---|---|---|---|---|
| một lần mỗi mẫu | 0.008 | 0.086 | 0.086 | 0.979 | 11.668 |
| trong từng fold | 0.010 | 0.083 | 0.083 | 0.979 | 50.930 |

**kết quả từ file notebook role_test.ipynb**

Nhận thấy kết quả cho thấy phương pháp đầu cho bias thấp hơn. Tuy nhiên, về khoảng tin cậy cũng như RMSE không cho thấy được phương pháp nào đang tốt hơn. 

## 1. Thay đổi tập hiệu chỉnh kết hợp phương pháp mới

Phương pháp: đối với mỗi kịch bản, chúng ta bổ sung tập hiệu chỉnh như sau:
|Kịch bản| Tập hiệu chỉnh cũ| Tập hiệu chỉnh mới|
|------|----------|--------|
|`confounder`|{}, {C1}| giữ nguyên|
|`instrument`| {}, {C1}, {C1+Z} | {}, {C1}, {C1 + Z}, **{Z}** |
|`precision` | {}, {C1}, {C1+P} | {}, {C1}, {C1+P}, **{P}** |
|`mediator`| {}, {C1}, {C1+M} | {}, {C1}, {C1+M}, **{M}**  |
|`collider`| {}, {C1}, {C1+K}| {}, {C1}, {C1+K}, **{K}**|
|`m_bias` | {}, {K0}| {}, {K0}, **{V1}, {V2}, {V1+V2+K}, {V1+V2}, {V1+K}, {V2+K}** |
|`amplification`| {}, {Z} | giữ nguyên|
|`proxy`|{}, {W}| giữ nguyên|

### 1.2 Kết quả 
Chúng ta sẽ xét kết quả của những kịch bản thay đổi tập hiệu chỉnh và thêm phương pháp ước lượng, đối với những kịch bản giữ nguyên ta có thể tham khảo ở notebook cũ. 

**Confounder**

![alt text](figure/image-1.png)

**Nhận xét**: 
1.  Nhiễu do $C_1$ rất mạnh, bias khoảng 0.817. Khi hiệu chỉnh $C_1$, chúng ta loại bỏ gần hết bias. 
2. Về các phương pháp ước lượng ATE: phương pháp AIPTW và TMLE gần như trùng nhau và ổn định nhờ tính bền vững kép. DML ổn định nhất và IPTW là nhạy với learner nhất. 
3. Về phương pháp ước lượng nuisances: khi gbm kết hợp với các phương pháp ước lượng AIPW, TMLE và DML thì bias giảm chỉ còn 0.007-0.018 => kết hợp với tính bền vững kép và tính trực giao Neyman.
4. Naive thất bại, khi hiệu chỉnh đúng thì hết chệch và các phương pháp vững kép ít bị ảnh hưởng bởi learner. Sai số sau 100 lần lặp khoảng 0,006. 

Kịch bản cho thấy khi chọn dúng tập hiệu chỉnh quan trọng hơn nhiều so với chọn estimator hay learner. Khi chọn sai tập hiệu chỉnh thì không phương pháp nào có thể giảm được bias.

**Vậy sai lệch như thế nào với mức độ mạnh của confounder?**

![alt text](figure/image-16.png)

**Nhận xét:**

Ta thấy khi không hiệu chỉnh, ta thấy được xu hướng bias tăng theo độ mạnh của confounder lên treatment là g_c1 và outcome là b_c1. Tuy nhiên, khi hiệu chỉnh C1, xu hướng này không còn nữa, điều này cho thấy việc hiệu chỉnh C1 đã loại bỏ được phần lớn sai lệch hệ thống do confounder gây ra. Chúng ta nhìn vào biểu đồ bên phải, ta thấy bias dao động quanh mức 0 nhưng có giá trị âm hoặc dương. Điều này phù thuộc vào dao dộng Monte Carlo. Tuy nhiên, khi gamma tăng, phương sai của ước lượng tặng do overlap yếu. Ta có thể nhìn vào RMSE, mặc dù bias không có xu hướng nhưng RMSE vẫn nhận thấy được xu hướng tăng khi hệ số tăng. 

Vậy khi hiệu chỉnh đúng, mô hình không còn bị ảnh hưởng bởi các hệ số gamma hay beta lên mô hình. Khi đó, bias không còn bị ảnh hưởng bởi mức độ ảnh hưởng mà phù thuộc vào những yếu tố khác như: sai số hữu hạn mẫu, overlap kém, sai số ước lượng các nuisance,...

**Instrument**

![alt text](figure/image-4.png)

**Nhận xét**:
1. Khi hiệu chỉnh Z còn tệ hơn không hiệu chỉnh gì (0.854 > 0.673). Nguyên nhân là do hiện tượng khuếch đại độ chệch. Khi cố định Z, biến thiên còn lại của treatment A chịu ảnh hưởng của $C_1$ nhiều hơn.
2. Khi thêm biến Z vào tập hiệu chỉnh, bias không tăng đáng kể nhưng tăng RMSE. Đối với phương pháp IPTW, RMSE tăng từ 0,072 -> 0,137 (90%). Vì làm cho propensity score về gần 0 hoặc 1, mà IPTW ảnh hưởng từ propensity score nên trọng số cực đoan làm phương sai tăng mạnh. 
3. Khi tăng cỡ mẫu, coverage vẫn không thể chỉnh được việc chọn sai tập hiệu chỉnh. 

Khi hiệu chỉnh Z chung với confounder, không chệch đáng kể nhưng nhiễu hơn. Khi hiệu chỉnh mỗi Z thì kết quả chệch đánh kể. => Không nên hiệu chỉnh Z, khi vô tình hiệu chỉnh, DML hoặc RA ổn định hơn IPTW.

**Precision**

![alt text](figure/image-5.png)

**Nhận xét**:
1. Khi hiệu chỉnh P (bằng cách dùng mô hình ước lượng outcomem, đối với IPTW thì tính điểm xu hướng, tính trọng số rồi dùng hồi quy có trọng số để hiệu chỉnh precision), bias chỉ cao hơn khi không hiệu chỉnh khoảng 0,005 -> 0,013. Khi hiệu chỉnh cả $C_1, P$ có bias và RMSE giảm. Nguyên nhân do P giải thích một phần biến thiên của Y, nên nhiễu còn lại nhỏ hơn và P không liên quan đến treatment A nên không làm xấu overlap. 
2. glm, lasso, sl gần như tương đương do mô hình ít biến và đơn giản.
3. Khi hiệu chỉnh thêm P, phương sai của DML giảm khoảng 63%. 

**Mediator**

![alt text](figure/image-6.png)

**Nhận xét**:
1. Khi hiệu chỉnh mediator, bias giảm chỉ còn khoảng -0.15 do hai sai lệch triệt tiêu nhau: mất hiệu ứng gián tiếp và nhiễu từ confounder. Tuy nhiên, nó không phải là hiệu chỉnh tốt mặc dù bias khá nhỏ.
2. Khi hiệu chỉnh cả confounder và mediator, các phương pháp đều chệch lớn. Nguyên nhân là do cố định mediator đã chặn đường hiệu ứng trực tiếp từ treatment sang outcome, phần gián tiếp bị mất đi.
3. So sánh các phương pháp ước lượng nuisance: các phương pháp glm, lasso, sl gần như tương đương. 

**Collider**

![alt text](figure/image-7.png)

**Nhận xét**:
1. Khi hiệu chỉnh collider thì mọi phương pháp đều cho kết quả tệ. Khi cố định collider thì nó mở ra mối liên hệ giả giữa A và Y. Nó tệ hơn khi hiệu chỉnh cả confounder và collider {K, C_1}, vì có cả chệch do collider lẫn nhiễu từ C1, mà 2 độ chệch này không cộng trừ đơn giản.
2. Mặc dù ta thấy là gbm bớt sai hơn với RA, AIPW, TMLE. Nguyên nhân là do mô hình đang đơn giản, chưa khớp hoàn toàn nên chưa chặn hết collider.

Đúng như lý thuyết, chúng ta không nên đưa biến collider vào tập hiệu chỉnh, và khi hiệu chỉnh nhầm collider thì các phương pháp ước lượng cũng không thể khắc phục được sai lệch. 

Từ đây, chúng ta có 2 vấn đề: 1. Khi nào thì ước lượng đảo dấu (đưa về bài toán đánh giá điều kiện để bias giảm và bias tăng, được đề cập ở mục I.1.2) và 2. Bài toán xác định DAG (chúng ta nghiên cứu causal discovery).

**M-bias**

![alt text](figure/image-8.png)

**Nhận xét**:
1. Đây là trường hợp mà không cần hiệu chỉnh, naive cho kết quả tốt vì nó không có confounder giữa treatment A và outcome Y.
2. Khi hiệu chỉnh K0 thì mọi phương pháp đều lệch. Nguyên nhân là do cố định K0 mở đường giả giữa treatment A và outcome Y. Theo lý thuyết, thì mình thêm 2 biến là V1 và V2 để chặn đường đóng lại. Với các tập hợp lệ thì các phương pháp ước lượng ATE gần như ngang nhau, tuy nhiên IPTW thường sẽ nhiễu hơn một chút.
3. Các phương pháp ước lượng nuisance gần như không chệch (trừ hiệu chỉnh collider), do mô hình đơn giản, chưa khớp đủ khiến cho đường giả chưa được đóng hoàn toàn. 
 
Trong các tập hiệu chỉnh, chỉ khi hiệu chỉnh collider một mình thì kết quả chệch nhiều. Và các biến thêm vào như V1 và V2 có ảnh hưởng 1 chiều, tức là chỉ tác dụng treatment hoặc chỉ tác dụng outcome. 

**Amplification**

![alt text](figure/image-9.png)

**Nhận xét**:
1. Hiệu chỉnh Z còn tệ hơn naive. Nguyên nhân là Z chỉ giải thích phần biến thiên của A không bị nhiễu. Cố định Z thì biến thiên còn lại chịu ảnh hưởng của U nhiều hơn. 
2. Các phương pháp ước lượng ATE đều sai gần như nhau vì đây là lỗi DAG.
3. Chúng ta biết rằng, các ước lượng ATE đều sai, tuy nhiên thì sử dụng thêm các learner cũng không lhieesn bias tốt hơn. 
4. Vì chúng ta đang coi Z là biến hiệu chỉnh nên kết quả nó tệ, tuy nhiên, theo lý thuyết, biến Z được coi là biến công cụ, khi đó, chúng ta có thể dùng 2SLS có thể sẽ cho ra kết quả tốt hơn. (Tuy nhiên, chúng ta chưa dùng đến instrument nên tạm dừng ở đây).

**Proxy**

![alt text](figure/image-10.png)
**Nhận xét**:
1. Việc hiệu chỉnh W chỉ giảm 1 phần độ chệch, do W chỉ giải thích 1 phần thông tin về U. Những đối tượng có W giống nhau nhưng vẫn khác nhau về U, nên con đường từ biến ẩn U đến A và Y vẫn chưa đóng hẳn.
2. Các phương pháp ước lượng ATE gần như gần nhau. 
3. Việc đưa W vào tốt hơn naive nhưng vẫn chưa đủ nhỏ. Ngược với amplifcation, W giảm độ chệch còn Z làm nó tăng.

**Vậy, khi đã hiệu chỉnh sai, xác định sai DAG thì không có phương pháp ước lượng nào có thể giảm được độ chệch của mô hình. Vì vậy, chúng ta cần xác định đúng DAG => Đưa đến bài toán làm sao để xác định DAG và giảm thiểu tối đa mức độ sai lệch vai trò.**

## 2. Nhóm kịch bản mới
### 2.1 `omitted_confounder`
Kịch bản nhằm mục đích trả lời cho câu hỏi (1).
#### Cấu hình kịch bản
$$
\begin{aligned}
&C_1, C_2, \varepsilon \overset{\text{iid}}{\sim}N(0,1)\\
&\text{logit}e=\gamma_0 + C_1 + 0.1C_2 + \varepsilon\\
&A\sim\text{Bernoulli}(e)\\
&Y=\tau_dA + C_1 + 0.1C_2 + \varepsilon_Y, \quad \tau_d = 2\\
\end{aligned}
$$

**Quy trình sinh dữ liệu**: Sinh các confounders tuân theo phân phối chuẩn -> tính logit(e) -> sinh A bằng bernoulli(e) -> chọn $\tau=2$ và sinh Y bằng phương trình cho như trên. Đối với tập hiệu chỉnh, chúng ta sẽ đưa biến 
#### Tập hiệu chỉnh 
|Tập hiệu chỉnh | Câu hỏi quan tâm |
|----|----|
| {} | Nếu chúng ta không phát hiện được confounder thì mô hình sai như thế nào? Kịch bản khá giống với kịch bản của confounder|
| {$C_1$}| Nếu chúng ta hiệu chỉnh confounder có mức độ ảnh hưởng mạnh và bỏ sót confounder yếu thì mô hình sai lệch như thế nào? Liệu confounder yếu có quá ảnh hưởng đến sai lệch mô hình hay không?|
| {$C_2$} | Ngược lại với tập hiệu chỉnh trên. Liệu confounder yếu ảnh hưởng như thế nào và việc bỏ sót confounder mạnh có khiến mô hình sai lệch như thế nào?|
| {$C_1, C_2$} | Đây là tập hiệu chỉnh ta mong đợi. Vì vậy, đối với tập hiệu chỉnh này, chúng ta quan tâm đến mức độ sai lệch của mô hình với những phương pháp ước lượng khác nhau như thế nào?|

#### Kết quả
![alt text](figure/image-11.png)

**Nhận xét**:
1. Khi hiệu chỉnh thiếu biễn nhiễu mạnh là C1, mọi phương pháp đều chệch như naive. Nguyên nhân là do C1 là nhiễu chính, không phương pháp ước lượng ATE nào bù được biến bị thiếu. 
2. Khi hiệu chỉnh đủ biến, các phương pháp hầu như đều cho bias thấp hơn khi chỉ hiệu chỉnh 1 biến nhiễu mạnh. Tuy nhiên, với gbm kết hợp với RA và IPTW lại cho kết quả bias, RMSE chệch lớn hơn khi chỉ hiệu chỉnh mỗi biến nhiễu mạnh. Nguyên nhân có thể đến từ việc thêm biến nhiễu yếu mà mô hình đơn giản khiến cho nó khó học hơn. gbm kết hợp với AIPW, TMLE và DML lại cho kết quả ổn hơn do nó có tính bền vững kép.

Vậy để trả lời câu hỏi 1, việc chúng ta không hiệu chỉnh biến nhiễu yếu không khiến mô hình sai lệch hơn. Tuy nhiên, thực tế, chúng ta vẫn nên hiệu chỉnh mọi confounder chúng ta biết để tránh việc hiệu chỉnh thiếu biến nhiễu mạnh (mặc dù biến nhiễu yến có thể khiến mô hình khó học hơn).

### 2.2 `multiple_confounder`
#### Cấu hình kịch bản
$$
\begin{aligned}
&C_1, \cdots, C_{10}, \varepsilon \overset{\text{iid}}{\sim}N(0,1)\\
&\text{logit}e=\gamma_0 + \textstyle\sum_{j=1}^5 0.45 C_j + \textstyle\sum_{i=6}^{10}0.045C_i + \varepsilon\\
&A\sim\text{Bernoulli}(e)\\
&Y=\tau_dA + \textstyle\sum_{j=1}^5 C_j + \textstyle\sum_{i=6}^{10}0.1 C_i + \varepsilon_Y, \quad \tau_d = 2\\
\end{aligned}
$$

#### Tập hiệu chỉnh 
**Note**: Vì hạn chế của thời gian nên chúng ta tạm thời dùng tổ hợp tập điều chỉnh như sau. Nếu có thể, chúng ta sẽ quét tổ hợp tập hiệu chỉnh với số lượng biến thay đổi. Tuy nhiên, hệ số ảnh hưởng của các biến có mức độ tương tự nhau, vậy nên, chúng ta có thể đổi mức độ ảnh hưởng của biến nhiễu. 
|Tập hiệu chỉnh | Câu hỏi quan tâm |
|----|----|
| {} | Phần này là phần chung giữa các kịch bản về confounder. Tuy nhiên, với trường hợp nhiều biến với mức ảnh hưởng khác nhau thì mức độ sai lệch có khác biệt hay không?|
| {$C_1, \cdots, C_5$}| Nếu chúng ta hiệu chỉnh confounder có mức độ ảnh hưởng mạnh và bỏ sót confounder yếu thì mô hình sai lệch như thế nào? Liệu confounder yếu có quá ảnh hưởng đến sai lệch mô hình hay không? Và nếu chỉ hiệu chỉnh biến nhiễu mạnh thì liệu đã đủ để ước lượng ATE đáng tin cậy chưa?|
| {$C_6, \cdots, C_{10}$} | Ngược lại với tập hiệu chỉnh trên. Liệu confounder yếu ảnh hưởng như thế nào và việc bỏ sót confounder mạnh có khiến mô hình sai lệch như thế nào?|
| {$C_1, C_2, C_3, C_6, C_7$} | Nếu ta chỉ hiệu chỉnh 1 phần biến mạnh và 1 phần biến yếu, kết quả sai lệch mô hình sẽ như thế nào?|
| {$C_2, \cdots, C_{10}$}| Chúng ta sẽ bỏ sót 1 biến nhiễu mạnh và hiệu chỉnh toàn bộ những biến còn lại. Ta quan tâm rằng, liệu chúng ta hiệu chỉnh nhiều biến nhiễu yếu và bỏ sót một biến nhiễu mạnh thì so với trường hợp chúng ta bỏ sót toàn bộ biến nhiễu yếu, liệu hiệu chỉnh toàn bộ biến nhiễu yếu thì kiểm soát được 1 biến nhiễu mạnh hay không?|

#### Kết quả
![alt text](figure/image-12.png)

**Nhận xét**:
1. Khi càng nhiều biến nhiễu bị bỏ sót, mô hình sai lệch càng lớn.
2. Khi hiệu chỉnh toàn bộ biến nhiễu yếu, nhưng bỏ sót các biến nhiễu mạnh, mô hình cũng không khả quan hơn. Vậy nên, như kịch bản ở trên, các biến nhiễu yếu không ảnh hưởng quá lớn đến độ chệch mô hình, trong khi đó, các biến nhiễu mạnh bị bỏ sót khiến mô hình sai lệch rất lớn. Số lượng các biến nhiễu mạnh bị bỏ sót càng lớn thì mô hình càng chệch. 
3. Khi hiệu chỉnh toàn bộ biến nhiễu mạnh, mô hình vẫn cho kết quả tương đối. Tuy nhiên, vẫn không kiểm soát được hoàn toàn (so sánh kết quả giữa 5-0 và 5-5). Do vẫn có phần của biến nhiễu yếu. Ta thấy khi bỏ sót 5 biến nhiễu yếu, mô hình tăng từ 0.003 lên đến 0.019. Khi biến nhiễu yếu bị bỏ sót tăng, mô hình có sự chệch tăng theo. 
4. Đối với 2 kịch bản 3-2 và 4-5 (2 kịch bản đại diện) để kiểm tra việc mô hình sai lệch như thế nào khi bỏ sót 1 vài biến nhiễu. Khi bỏ sót càng nhiều biến nhiễu mạnh thì mô hình càng lệch.
5. Tuy nhiên, phương pháp IPTW cho kết quả tệ hơn với các phương pháp learner so với các phương pháp ước lượng ATE khác. Nguyên nhân có thể do các confounder mạnh khiến cho trọng số cực đoan (vì khi không hiệu chỉnh biến nhiễu mạnh thì IPTW kết hợp với các learner cho kết quả gần bằng với các phương pháp ước lượng khác).
6. Các phương pháp gbm kém ở mọi phương pháp, nguyên nhân có thể đến từ việc các bộ siêu tham số chưa đủ tối ưu.

**Khảo sát bias theo số lượng biến bị bỏ sót**
![alt text](figure/image-17.png)

**Nhận xét:**

Đúng như kỳ vọng, khi số lượng biến nhiễu mạnh bị bỏ sót càng lớn thì sai lệch mô hình càng cao. Nếu như các biến có mức độ ảnh hưởng tương tự nhau thì bias gần như tăng tuyến tính theo số lượng biến. Còn đối với biến nhiễu yếu, (cụ thể ở đây là 5) thì mô hình vẫn chưa có sự thay đổi lớn. 

### 2.3 `correlated_confounder`
#### Cấu hình kịch bản
$$
\begin{aligned}
&C_1,C_2, \epsilon_2\overset{\text{iid}}{\sim}N(0,1),\qquad C_2=\rho C_1+\sqrt{1-\rho^2}\,,\quad\rho=0.6\\
&\text{logit}e= \gamma_0 + 0.7C_1 + 0.7C_2\\
&A\sim\text{Bernoulli}(e)\\
&Y=\tau_dA+0.7C_1 + 0.7C_2+\varepsilon_Y, \quad \tau=2\\
\end{aligned}
$$

#### Tập hiệu chỉnh
|Tập hiệu chỉnh | Câu hỏi quan tâm |
|----|----|
| {} | Phần này là phần chung giữa các kịch bản về confounder. Tuy nhiên, với trường hợp các biến nhiễu có mối tương quan với nhau thì mô hình sai lệch như thế nào?|
| {$C_1$}| Nếu bỏ sót một confounder, nhưng các confounder còn lại có tương quan mạnh với nó, liệu sai lệch có giảm đi không?|
| {$C_2$} | Tương tự nhưng với biến phụ thuộc. Nếu bỏ sót một confounder, nhưng các confounder còn lại có tương quan mạnh với nó, liệu sai lệch có giảm đi không?|
| {$C_1, C_2$} | khi hiệu chỉnh đúng, mô hình có thể đáng tin cậy như thế nào?|

#### Kết quả
![alt text](figure/image-13.png)

**Nhận xét**:
1. Khi mà 2 biến có mối tương quan với nhau, chúng ta hiệu chỉnh 1 biến sẽ giảm được khoảng 75% độ chệch (từ 1,205 xuống 0,297). Nếu 2 biến độc lập lẫn nhau, việc hiệu chỉnh thiếu 1 biến sẽ giảm đi khoảng 1 nửa khi cả 2 biến đều có mức độ ảnh hưởng như nhau, nhưng ở đây, nó giảm khoảng 75%. 
2. Việc chỉ hiệu chỉnh 1 biến C1 chỉ giúp giảm sai lệch 1 phần nhưng không giúp giảm sai lệch tương đối như với tập hiệu chỉnh cả C1 và C2. 

**NOTE: thêm tập biến hiệu chỉnh mỗi C2 để đưa ra kết luận chính xác và làm bằng chứng cho kỳ vọng của 1 và duyệt nhiều mức độ tương quan hơn.**

**Khảo sát mức độ ảnh hưởng theo mức độ tương quan giữa 2 biến confounder**
![alt text](figure/image-18.png)

**Nhận xét:**

Khi không hiệu chỉnh đúng, mô hình gần như chệch theo mức độ tuyến tính. Khi hiệu chỉnh mỗi 1 biến thì mức độ tương quan càng lớn, mô hình càng chính xác (vì khi đó, biến confounder 1 đã giải thích phần lớn biến confounder 2). Và khi hiệu chỉnh đúng cả 2 biến, mô hình sai lệch không đáng kể. Tuy nhiên, đánh đổi thì độ lệch chuẩn càng cao đối với phương pháp IPTW. 

### 2.4 `opposite_confounder`
#### Cấu hình kịch bản

$$
\begin{aligned}
&C_1,C_2, \epsilon_2\overset{\text{iid}}{\sim}N(0,1)\\
&\text{logit}e= \gamma_0 + 0.7C_1 + 0.7C_2\\
&A\sim\text{Bernoulli}(e)\\
&Y=\tau_dA+0.7C_1 - 0.7C_2+\varepsilon_Y, \quad \tau=2\\
\end{aligned}
$$

#### Tập hiệu chỉnh 
|Tập hiệu chỉnh | Câu hỏi quan tâm |
|----|----|
| {} | Phần này là phần chung giữa các kịch bản về confounder. Tuy nhiên, với trường hợp các biến nhiễu có mức độ ảnh hưởng đến outcome có chiều ngược nhau thì mô hình sai lệch như thế nào? Liệu nó có triệt tiêu được bias theo cơ chế: $ \text{bias}_{\text{final}} = \text{bias}_{C_1} + \text{bias}_{C_2} \approx 0 $ hay không?|
| {$C_1$}| Việc hiệu chỉnh confounder có khiến mô hình sai lệch lớn hơn không hiệu chỉnh bất kỳ confounder nào hay không? Liệu nó còn làm mất đi cơ chế triệt tiêu hay không, vì trong trường hợp này, chúng ta đang sử dụng mức độ của 2 biến là bằng nhau. |
| {$C_2$} | Tương tự nhưng với biến có chiều ảnh hưởng âm. |
| {$C_1, C_2$} | khi hiệu chỉnh đúng, mô hình có thể đáng tin cậy như thế nào?|

**Note**: Như đã đề cập, vì 2 biến có mức độ ảnh hưởng bằng nhau nhưng ngược chiều nên khi hiệu chỉnh confounder 1 có thể cho kết quả tương tự với hiệu chỉnh confounder 2 nhưng khác dấu. Tuy nhiên, nếu mức độ khác nhau, thì liệu mức độ sai lệch mô hình có phụ thuộc vào mức độ chênh lệch ảnh hưởng của 2 mô hình hay không?

#### Kết quả
![alt text](figure/image-14.png)
![alt text](figure/image-15.png)

**Nhận xét**:
1. naive gần như không chệch vì hai nguồn nhiễu triệt tiêu nhau. Nếu hiệu chỉnh mỗi C1 sẽ tệ hơn naive vì nó làm lộ ra ảnh hưởng của nhiễu còn lại, tương tự khi hiệu chỉnh với C2.
2. Khi hiệu chỉnh cả C1 và C2, bias nhỏ hơn rất nhiều so với naive (0.001 << |-0.011|). 

**Bias thay đổi như thế nào khi mức độ tác động của một confounder gây nhiễu ngược chiều ngày càng yếu?**
![alt text](figure/image-19.png)

**Nhận xét:**

khi hiệu chỉnh confounder, bias tổng thể phụ thuộc và sự kết hợp giữa các thành phần sai lệch do từng confounder gây ra. Khi không hiệu chỉnh biến nào, bias dương và bias âm có thể triệt tiêu nhau. Khi hiệu chỉnh C1, bias tiến dần về 0 và khi hiệu chỉnh C2, bias gần như không thay đổi. Bên cạnh đó, SD và coverage còn bị ảnh hưởng của phương sai nên sẽ có đường zic-zac như vậy. 

