# Kịch bản so sánh 6 phương pháp ước lượng ATE với 6 learner

**Mục tiêu.** Trả lời lần lượt hai câu hỏi:

1. Với mỗi phương pháp ước lượng, learner nào hợp nhất?
2. Trong từng loại dữ liệu, nên dùng cặp (phương pháp, learner) nào?

Notebook vòng 1 (S1 đến S3): [SO_SANH_S1_S3.ipynb](SO_SANH_S1_S3.ipynb).

Dữ liệu đi từ dễ đến khó: tuyến tính → phi tuyến → tương tác → thêm từng khó khăn → gộp tất cả. Ở mọi kịch bản, ATE thật bằng **1**.

## 1. Những gì được so sánh

| Phương pháp | Cần learner dự đoán | Ghi chú |
|---|---|---|
| **RA** | $\hat\mu_0,\hat\mu_1$ | trung bình của $\hat\mu_1-\hat\mu_0$ |
| **IPTW** | $\hat e$ | bản Hájek (trọng số chuẩn hóa) |
| **AIPW** | $\hat e,\hat\mu_0,\hat\mu_1$ | |
| **TMLE** | $\hat e,\hat\mu_0,\hat\mu_1$ | |
| **DML** | $\hat e,\hat m$ | bản PLR. Không dùng bản IRM vì công thức của nó trùng với AIPW có cross-fitting |
| **BCF** | $\hat e$ | $\hat e$ là một biến đầu vào; phần kết quả luôn do rừng Bayes tự học |

| Learner | Nội dung |
|---|---|
| `glm` | logistic cho $e$, OLS từng nhóm cho $\mu_0,\mu_1$; chỉ có số hạng bậc nhất |
| `lasso` | như `glm`, thêm phạt L1 |
| `rf` | rừng ngẫu nhiên |
| `gbm` | XGBoost |
| `sl` | Super Learner gộp `glm`, `lasso`, `rf`, `gbm` (**không có** `mlp`) |
| `oracle` | dùng hàm thật $e,\mu_0,\mu_1$, chỉ để đối chiếu |

Công thức từng phương pháp: [CAU_TRUC_MODULE.md](../CAU_TRUC_MODULE.md).

## 2. Điều kiện để so sánh công bằng

### 2.1 Giả định luôn đúng ở mọi kịch bản

| Giả định | Dữ liệu bảo đảm bằng cách nào |
|---|---|
| Nhất quán, không ảnh hưởng chéo | $Y=A\,Y(1)+(1-A)\,Y(0)$, các cá thể sinh độc lập |
| Không có biến gây nhiễu bị ẩn | mọi biến có trong $e$ và $\mu_0$ đều được đưa cho learner |
| Overlap | $X$ bị chặn nên $e(X)$ bị chặn, không bao giờ chạm 0 hay 1 |

Giả định "không có biến gây nhiễu bị ẩn" không bao giờ bị phá. Phá nó thì cả sáu phương pháp cùng nhắm sai giá trị, không còn gì để so sánh.

### 2.2 Điều kiện riêng của từng phương pháp

| Phương pháp | Cần gì | Dữ liệu đáp ứng bằng cách nào |
|---|---|---|
| RA | cả hai nhóm đều có người ở mọi vùng của $X$ | overlap ở mục 2.1 |
| IPTW, AIPW, TMLE | trọng số không nổ | trọng số thật lớn nhất chỉ $1+e^{2}\approx8.4$ (S6, S8: $1+e^{4}\approx56$) |
| DML-PLR | nhắm **ATO**, chỉ bằng ATE trong một số trường hợp | mọi kịch bản đều có ATO = ATE = 1 (mục 3.3) |
| BCF | nhiễu chuẩn, phương sai không đổi | $\varepsilon\sim\mathcal N(0,\sigma^2)$, $\sigma$ không phụ thuộc $X$ và $A$ |

Điều **được phép sai** là dự đoán của learner, ví dụ `glm` gặp dữ liệu phi tuyến. Đây chính là thứ cần so sánh.

### 2.3 Quy tắc xử lý chung

- **Cùng dữ liệu:** ở mỗi lần lặp, mọi cặp dùng chung mẫu, chung cách chia 5 fold và chung bộ biến gốc $X$. Không learner nào được cho biết dạng hàm thật.
- **Cross-fitting:** `lasso`, `rf`, `gbm`, `sl` dự đoán ngoài fold. `glm` khớp trên cả mẫu, vì mô hình tham số đơn giản không cần bước này.
- **Chặn $\hat e$ vào $[0.01,0.99]$** cho mọi cặp. $e$ thật luôn nằm bên trong khoảng này (S6 tăng mức thì hạ ngưỡng, xem mục 4.4), nên bước chặn chỉ sửa dự đoán sai, không đổi đích ước lượng. Báo cáo tỷ lệ bị chặn.
- **Không cắt bỏ cá thể** (trimming), vì cắt bỏ làm đổi đích ước lượng.
- **Lần lặp bị lỗi** được đếm vào tỷ lệ lỗi. Khi so hai cặp, chỉ dùng các lần lặp mà cả hai cùng chạy được.
- **RA với learner học máy không có công thức SE**, nên không có khoảng tin cậy. Vì vậy thứ hạng dựa trên RMSE (cặp nào cũng có); độ bao phủ chỉ xét ở cặp có SE.

## 3. Sinh dữ liệu

### 3.1 Khung chung

Mọi biến là điểm số từ $-1$ đến $1$, độc lập:

$$
X_1,\dots,X_p\overset{\text{iid}}{\sim}\mathrm{Uniform}(-1,1)
$$

L0 dùng $\mathcal N(0,1)$. Ở đây dùng Uniform để $X$ bị chặn, nhờ đó overlap được bảo đảm chắc chắn chứ không chỉ với đa số cá thể.

Từ bốn biến đầu tạo ra bốn **thành phần** $T_1,\dots,T_4$ (mục 3.2). Điều trị và kết quả dùng chung bốn thành phần này, nên cả bốn đều gây nhiễu:

$$
\begin{aligned}
\operatorname{logit}e(X)&=\kappa\,(T_1+T_2+T_3+T_4), & A\mid X&\sim\operatorname{Bernoulli}(e(X))\\
\mu_0(X)&=T_1+T_2+T_3+T_4\\
\tau(X)&=1+\delta\,T_1\\
Y&=\mu_0(X)+\tau(X)\,A+\varepsilon, & \varepsilon&\sim\mathcal N(0,\sigma^2)
\end{aligned}
$$

| Tham số | Ý nghĩa | Mặc định |
|---|---|---|
| $p$ | số biến đưa cho learner; từ $X_5$ trở đi là biến thừa | 4 |
| $\kappa$ | mức lệch giữa hai nhóm; càng lớn overlap càng kém | 0.5 |
| $\sigma$ | độ lệch chuẩn của nhiễu | 1 |
| $\delta$ | hiệu ứng thay đổi bao nhiêu theo $T_1$; 0 là mọi người như nhau | 0 |

Không có hệ số chặn vì $T_1+\dots+T_4$ đối xứng quanh 0, nên $P(A=1)=0.5$.

### 3.2 Ba dạng của $T$

| Dạng | $T_1$ | $T_2$ | $T_3$ | $T_4$ |
|---|---|---|---|---|
| **Tuyến tính** | $X_1$ | $X_2$ | $X_3$ | $X_4$ |
| **Phi tuyến** | $X_1$ | $X_2$ | $2\lvert X_3\rvert-1$ | $2\lvert X_4\rvert-1$ |
| **Tương tác** | $X_1\operatorname{sign}(X_2)$ | $2\lvert X_2\rvert-1$ | $X_3\operatorname{sign}(X_4)$ | $2\lvert X_4\rvert-1$ |

- $2\lvert X\rvert-1$ là **hình chữ V**: thấp nhất ở giữa, cao ở hai đầu. Ví dụ BMI: quá gầy và quá béo đều làm tăng nguy cơ.
- $X_1\operatorname{sign}(X_2)$ là **đổi chiều**: $X_1$ làm tăng kết quả khi $X_2>0$ và làm giảm khi $X_2<0$. Ví dụ tăng liều có lợi cho nhóm này nhưng có hại cho nhóm kia.

### 3.3 Vì sao ba dạng so sánh được với nhau

Nếu $X\sim\mathrm{Uniform}(-1,1)$ thì $2\lvert X\rvert-1$ và $X_1\operatorname{sign}(X_2)$ cũng đúng là $\mathrm{Uniform}(-1,1)$. Dấu của $X_2$ lại độc lập với độ lớn $\lvert X_2\rvert$, nên trong cả ba dạng, $T_1,\dots,T_4$ đều độc lập và có cùng phân phối này. Do đó $e$, $\mu_0$ và $Y$ có **phân phối y hệt nhau** ở ba dạng; chỉ khác quan hệ giữa chúng với $X$. Kết quả thay đổi giữa ba dạng là do learner học được dạng hàm hay không, không do overlap hay nhiễu khác đi.

ATO = ATE = 1 cả khi $\delta\ne0$. DML-PLR lấy trung bình $\tau(X)$ theo trọng số $e(1-e)$. Đổi dấu cả bốn $T$ thì $e(1-e)$ giữ nguyên còn $T_1$ đổi dấu, nên phần $\delta T_1$ triệt tiêu:

$$
\text{ATO}=\frac{E[e(1-e)\,\tau(X)]}{E[e(1-e)]}=1+\delta\,\frac{E[e(1-e)\,T_1]}{E[e(1-e)]}=1
$$

### 3.4 Các con số lấy từ đâu

| Đại lượng | Công thức | Mặc định |
|---|---|---|
| Khoảng của $e$ | $\operatorname{expit}(\pm4\kappa)$ | $[0.12,\ 0.88]$ |
| $\operatorname{Var}(\mu_0)$ | $4\times\tfrac13$ | 1.33 |
| $R^2$ của kết quả trong nhóm chứng | $1.33/(1.33+\sigma^2)$ | 0.57 |
| Độ chệch nếu chỉ lấy hiệu hai trung bình | $E[\mu_0\mid A{=}1]-E[\mu_0\mid A{=}0]$, tính trên mẫu 2 triệu dòng | 0.62 |
| Sai số chuẩn tham chiếu | $\sqrt{V/n}$, $V=\sigma^2\big[2+2(\sinh\kappa/\kappa)^4\big]+\delta^2/3$ | $\sqrt{4.36/n}$, bằng 0.066 khi $n=1000$ |

$V$ là cận phương sai khi không giả định gì về dạng hàm. Đây là mốc tham chiếu, không phải giới hạn tuyệt đối: phương pháp dùng thêm giả định (OLS giả định tuyến tính, DML-PLR giả định $\tau$ hằng) có thể thấp hơn.

## 4. Các kịch bản

Cỡ mẫu chính $n=1000$, $R=300$ lần lặp.

### 4.1 Vòng 1: tăng dần độ phức tạp của dạng hàm

| Mã | Dạng của $T$ | Câu hỏi |
|---|---|---|
| **S1** | tuyến tính | khi `glm` đúng hoàn toàn, dùng học máy có mất gì không? |
| **S2** | phi tuyến | learner nào học được quan hệ cong? |
| **S3** | tương tác | learner nào học được quan hệ đổi chiều? |

### 4.2 Vòng 2: thêm từng khó khăn

Cả bốn kịch bản xuất phát từ **S2** và chỉ đổi **một** thứ, nên so với S2 là biết khó khăn nào gây ra thay đổi.

| Mã | Khó khăn | Thay đổi | Hệ quả tính được |
|---|---|---|---|
| **S4** | nhiều biến thừa | $p=20$ | 16 biến không liên quan gì đến $A$ và $Y$ |
| **S5** | nhiễu lớn | $\sigma=2$ | $R^2$ giảm từ 0.57 xuống 0.25 |
| **S6** | overlap kém | $\kappa=1$ | $e\in[0.018,\ 0.982]$, độ chệch thô tăng từ 0.62 lên 1.06 |
| **S7** | hiệu ứng không đồng nhất | $\delta=1$ | $\tau(X)$ trải từ 0 đến 2, trung bình vẫn là 1 |

S7: khoảng của BCF tính cho trung bình $\tau(X_i)$ trên đúng mẫu đang có, không phải cho tổng thể. Vì vậy ở S7 báo cáo thêm độ bao phủ của $\frac1n\sum_i\tau(X_i)$ cho mọi phương pháp.

### 4.3 Vòng 3: gộp tất cả

| Mã | Cấu hình |
|---|---|
| **S8** | S2 cộng cả bốn khó khăn: $p=20$, $\sigma=2$, $\kappa=1$, $\delta=1$ |

Nếu vòng 2 đã tăng hoặc giảm mức (mục 4.4) thì S8 dùng mức cuối cùng của từng khó khăn.

### 4.4 Khi nào tăng hoặc giảm độ khó

Áp dụng cho S4 đến S7, sau khi có 6 ứng viên của kịch bản đó (mục 6):

- **Quá dễ:** cả 6 ứng viên đều đạt và RMSE lớn nhất không quá $1.1$ lần RMSE nhỏ nhất. Chênh 10% RMSE tương đương chênh khoảng 21% cỡ mẫu ($1.1^2=1.21$), dưới mức đó coi như chưa phân biệt được. Khi ấy tăng lên mức kế tiếp.
- **Quá khó:** không ứng viên nào đạt. Khi ấy lấy giá trị ở giữa mức này và mức liền trước (trước mức 1 là S2).

| Kịch bản | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|
| S4, số biến $p$ | 20 | 50 | 100 |
| S5, nhiễu $\sigma$ ($R^2$) | 2 (0.25) | 3 (0.13) | 4 (0.08) |
| S6, $\kappa$ (khoảng của $e$) | 1 ($[0.018,0.982]$) | 1.25 ($[0.007,0.993]$) | 1.5 ($[0.002,0.998]$) |
| S7, $\delta$ (khoảng của $\tau$) | 1 ($[0,2]$) | 2 ($[-1,3]$) | 3 ($[-2,4]$) |

Từ mức 2 của S6, $e$ thật vượt ra ngoài $[0.01,0.99]$, nên phải hạ ngưỡng chặn xuống 0.005 ($\kappa=1.25$) hoặc 0.002 ($\kappa=1.5$) để không đổi đích ước lượng.

### 4.5 Cỡ mẫu

Chạy lại S1, S2, S3 với $n=500$ và $n=2000$, chỉ cho 6 ứng viên đã chọn.

## 5. Chỉ số và sáu bảng kết quả

Với $\hat\theta_r$ là ước lượng ở lần lặp $r$ và ATE = 1:

| Chỉ số | Công thức | Cho biết |
|---|---|---|
| Độ chệch | $\bar\theta-1$ | sai lệch có hệ thống |
| SD | độ lệch chuẩn của $\hat\theta_r$ | dao động giữa các mẫu |
| **RMSE** | $\sqrt{\frac1R\sum_r(\hat\theta_r-1)^2}$ | sai số tổng, dùng để xếp hạng |
| Độ bao phủ | tỷ lệ khoảng 95% chứa 1 | khoảng tin cậy có đáng tin không |
| SE/SD | SE trung bình chia SD | SE ước lượng cao hay thấp hơn thực tế |
| Tỷ lệ lỗi | số lần lặp lỗi $/R$ | độ ổn định |
| RMSE($\hat e$), RMSE($\hat\mu$) | so với $e,\mu_0,\mu_1$ thật | giải thích vì sao một learner hợp hay không hợp |

Mỗi phương pháp có **một bảng**, mỗi hàng là một learner. Mẫu cho một kịch bản:

| RA — S1 | Độ chệch | SD | RMSE | Độ bao phủ | SE/SD | Tỷ lệ lỗi | RMSE($\hat e$) | RMSE($\hat\mu$) |
|---|---|---|---|---|---|---|---|---|
| `glm` | | | | | | | | |
| `lasso` | | | | | | | | |
| `rf` | | | | | | | | |
| `gbm` | | | | | | | | |
| `sl` | | | | | | | | |
| `oracle` | | | | | | | | |

Lưu ý khi đọc bảng:

- **RA–`oracle`** cho đúng 1 ở mọi lần lặp khi $\delta=0$, vì $\mu_1-\mu_0=1$ với mọi người. Hàng này không dùng làm mốc so sánh.
- **Bảng BCF:** các hàng chỉ khác nhau ở $\hat e$ đưa vào.
- **`oracle`** không được chọn làm ứng viên, vì trong thực tế không có.

## 6. Chọn ứng viên

**Bước 1. Chọn learner cho từng phương pháp** (trong một bảng, một kịch bản). Một learner **đạt** khi có đủ:

| Điều kiện | Ngưỡng | Lý do |
|---|---|---|
| Ít lỗi | tỷ lệ lỗi $\le5\%$ | lỗi nhiều hơn thì các lần lặp còn lại không còn đại diện |
| Chệch nhỏ so với dao động | $\lvert\text{độ chệch}\rvert/\mathrm{SD}\le0.5$ | ở mức 0.5, khoảng 95% còn bao phủ khoảng 92% |
| Bao phủ không thấp (nếu có SE) | $\ge0.925$ | $0.95-2\sqrt{0.95\times0.05/300}$, tức đã trừ sai số do chỉ lặp 300 lần. Bao phủ cao hơn 0.95 không bị loại, chỉ ghi nhận qua SE/SD |

Trong các learner đạt, chọn learner có RMSE nhỏ nhất. Nếu không learner nào đạt, vẫn ghi learner có RMSE nhỏ nhất nhưng đánh dấu "không đạt".

**Khi nào coi là hòa.** Hai cặp $a,b$ chạy trên cùng dữ liệu nên so theo từng lần lặp:

$$
d_r=(\hat\theta^{(a)}_r-1)^2-(\hat\theta^{(b)}_r-1)^2,\qquad
\text{hòa khi }\ \lvert\bar d\rvert\le 2\,\mathrm{SD}(d_r)/\sqrt R
$$

Nếu hòa thì chọn learner đơn giản hơn, theo thứ tự `glm` → `lasso` → `rf` → `gbm` → `sl`.

**Bước 2. So 6 ứng viên với nhau** trong từng kịch bản, cùng quy tắc. Kết quả là cặp tốt nhất của kịch bản đó.

## 7. Chiến lược chọn cho từng trường hợp

### 7.1 Khi nhận ra được loại dữ liệu

Trong thực tế không biết dữ liệu thuộc S mấy, nên phải nhận ra qua dấu hiệu đo được. Các dấu hiệu này được ghi lại ở mỗi lần lặp, rồi ngưỡng được đặt từ kết quả mô phỏng. Cột cuối điền sau khi chạy.

| Trường hợp | Dấu hiệu đo trên dữ liệu | Kịch bản | Cặp nên dùng |
|---|---|---|---|
| Quan hệ gần tuyến tính | sai số CV của `glm` không kém `sl` | S1 | |
| Quan hệ cong hoặc đổi chiều | sai số CV của `sl` thấp hơn `glm` rõ rệt | S2, S3 | |
| Nhiều biến so với cỡ mẫu | $p/n$ lớn, `lasso` bỏ nhiều biến | S4 | |
| Kết quả khó dự đoán | $R^2$ ngoài mẫu của $\hat\mu$ thấp | S5 | |
| Hai nhóm ít giống nhau | $\hat e$ gần 0 hoặc 1, cỡ mẫu hiệu dụng của trọng số thấp | S6 | |
| Hiệu ứng khác nhau giữa các nhóm người | kiến thức chuyên môn; độ trải của $\hat\mu_1-\hat\mu_0$ | S7 | |

### 7.2 Khi không nhận ra được

Chọn cặp **ít tệ nhất trong trường hợp xấu nhất**. Với mỗi cặp $c$ và kịch bản $s$:

$$
\text{thua kém}(c,s)=\frac{\mathrm{RMSE}(c,s)}{\min_{c'}\mathrm{RMSE}(c',s)},\qquad
c^\ast=\arg\min_c\ \max_s\ \text{thua kém}(c,s)
$$

Giá trị 1 nghĩa là tốt nhất ở kịch bản đó; 1.3 nghĩa là RMSE cao hơn cặp tốt nhất 30%. Tính trên cả 30 cặp (6 phương pháp × 5 learner, không có `oracle`), qua S1 đến S8.
