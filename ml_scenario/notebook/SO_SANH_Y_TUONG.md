# Kịch bản so sánh 6 phương pháp ước lượng ATE với các learner

**Mục tiêu.** Trả lời lần lượt hai câu hỏi:

1. Với mỗi phương pháp ước lượng, learner nào hợp nhất?
2. Trong từng loại dữ liệu, nên dùng cặp (phương pháp, learner) nào?

| Notebook | Nội dung |
|---|---|
| [SO_SANH_S1_S3.ipynb](SO_SANH_S1_S3.ipynb) | vòng 1: S1, S2, S3 với $n=1000$ |
| [SO_SANH_S2_S3_S6.ipynb](SO_SANH_S2_S3_S6.ipynb) | vòng 2, đợt 1: S2, S3, S6 với $n=2000$ |
| [SO_SANH_S4_S5_S7.ipynb](SO_SANH_S4_S5_S7.ipynb) | vòng 2, đợt 2: S4, S5, S7, S4L với $n=2000$; đọc lại raw của hai lần chạy trước |
| [SO_SANH_S4b_S8.ipynb](SO_SANH_S4b_S8.ipynb) | S4b (S4 lùi về $p=12$) và vòng 3 (S8), chung một phiên; đọc lại raw của ba lần chạy trước. Mục 9 gom cặp tốt nhất của mọi kịch bản |

Dữ liệu đi từ dễ đến khó: tuyến tính → phi tuyến → tương tác → thêm từng khó khăn → gộp hai khó khăn nặng nhất. Ở mọi kịch bản, ATE thật bằng **1**.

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
| `rf` | rừng ngẫu nhiên; chỉ có ở vòng 1 |
| `gbm` | XGBoost |
| `sl` | Super Learner, gộp `glm`, `lasso`, `rf`, `gbm` ở vòng 1 và `glm`, `lasso`, `gbm` từ vòng 2 (**không có** `mlp`) |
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
| IPTW, AIPW, TMLE | trọng số không nổ | trọng số thật lớn nhất chỉ $1+e^{2}\approx8.4$ (khi $\kappa=1$: $1+e^{4}\approx56$) |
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
| Sai số chuẩn tham chiếu | $\sqrt{V/n}$, $V=\sigma^2\big[2+2(\sinh\kappa/\kappa)^4\big]+\delta^2/3$ | $\sqrt{4.36/n}$, bằng 0.066 khi $n=1000$ và 0.047 khi $n=2000$ |

$V$ là cận phương sai khi không giả định gì về dạng hàm. Đây là mốc tham chiếu, không phải giới hạn tuyệt đối: phương pháp dùng thêm giả định (OLS giả định tuyến tính, DML-PLR giả định $\tau$ hằng) có thể thấp hơn.

## 4. Các kịch bản

| | Cỡ mẫu $n$ | Số lần lặp $R$ |
|---|---|---|
| Vòng 1 | 1000 | 144 (dừng vì hết giờ chạy) |
| Vòng 2, đợt 1 | 2000 | 200 |
| Vòng 2, đợt 2 | 2000 | 150 (để cả bốn kịch bản xong trong một phiên Kaggle) |
| S4b và vòng 3 (S8) | 2000 | 150 (để cả hai kịch bản xong trong một phiên Kaggle) |

### 4.1 Vòng 1: tăng dần độ phức tạp của dạng hàm

| Mã | Dạng của $T$ | Câu hỏi |
|---|---|---|
| **S1** | tuyến tính | khi `glm` đúng hoàn toàn, dùng học máy có mất gì không? |
| **S2** | phi tuyến | learner nào học được quan hệ cong? |
| **S3** | tương tác | learner nào học được quan hệ đổi chiều? |

### 4.2 Vòng 2: thêm từng khó khăn

**Năm điều chỉnh so với thiết kế ban đầu**, dựa trên kết quả vòng 1:

| Điều chỉnh | Lý do |
|---|---|
| Tăng $n$ từ 1000 lên 2000, chạy lại S2 làm gốc | ở S2, các ứng viên đạt có $\lvert\text{độ chệch}\rvert/\mathrm{SD}$ từ 0.33 đến 0.40, gần ngưỡng 0.5, nên còn ít chỗ để thêm khó khăn |
| Chạy S6 trước | RMSE của AIPW, TMLE, DML-PLR chỉ chênh nhau nhiều nhất 0.002. Ba phương pháp dùng $\hat e$ theo cách khác nhau, nên cần đổi overlap để so |
| Thêm S4L: dữ liệu tuyến tính, 100 biến | `lasso` không đạt ở S2 vì dạng hàm cong, nên thêm biến thừa vào S2 không đo được lợi ích của việc chọn biến |
| Bỏ `rf`, kể cả trong `sl` | `rf` chiếm gần nửa thời gian chạy và học $\mu$ kém `gbm` ở cả ba kịch bản. Đổi lại, IPTW mất learner có RMSE nhỏ nhất ở S2 và S3, dù learner đó cũng không đạt |
| S8 chỉ gộp hai khó khăn thay vì bốn | ở S3, mới khó về dạng hàm mà không ứng viên nào đạt |

Vì `sl` đổi thành phần nên không so `sl` giữa hai vòng. `glm`, `lasso`, `gbm`, `oracle` giữ nguyên.

**Ba điều chỉnh sau đợt 1:**

| Điều chỉnh | Lý do |
|---|---|
| Đo độ chệch so với AIPW–`oracle` trên cùng các mẫu, và cộng sai số Monte Carlo vào ngưỡng 0.5 (mục 6) | 200 mẫu S2 của đợt 1 tình cờ lệch: AIPW–`oracle`, vốn không có độ chệch, cũng cho $+0.009$. Trên 12.000 mẫu khác, con số này là $+0.0004\pm0.0004$ |
| Giữ S2 làm gốc, không giảm độ khó | theo quy tắc cũ, S2 ở đợt 1 bị chấm là quá khó (0/6 phương pháp đạt). Theo quy tắc mới, 2/6 phương pháp đạt |
| S4L chỉ chạy `glm`, `lasso`, `oracle` | `gbm` và `sl` với 100 biến không chạy kịp trong một phiên. Ba learner này đủ trả lời câu hỏi của S4L |

Mỗi kịch bản chỉ đổi **một** thứ so với gốc của nó, nên so với gốc là biết khó khăn đó gây ra thay đổi gì.

| Đợt | Mã | Gốc | Khó khăn | Thay đổi | Hệ quả tính được |
|---|---|---|---|---|---|
| 1 | **S2** | | (làm gốc) | như vòng 1 | |
| 1 | **S3** | | dạng hàm đổi chiều | như vòng 1 | |
| 1 | **S6** | S2 | overlap kém | $\kappa=1$ | $e\in[0.018,\ 0.982]$, độ chệch thô tăng từ 0.62 lên 1.06, sai số chuẩn tham chiếu tăng 1.15 lần |
| 2 | **S4** | S2 | nhiều biến thừa | $p=20$ | 16 biến không liên quan gì đến $A$ và $Y$ |
| 2 | **S4L** | S1 | nhiều biến thừa, dữ liệu tuyến tính | $p=100$ | 96 biến không liên quan gì đến $A$ và $Y$ |
| 2 | **S5** | S2 | nhiễu lớn | $\sigma=2$ | $R^2$ giảm từ 0.57 xuống 0.25 |
| 2 | **S7** | S2 | hiệu ứng không đồng nhất | $\delta=1$ | $\tau(X)$ trải từ 0 đến 2, trung bình vẫn là 1 |
| 3 | **S4b** | S2 | nhiều biến thừa, mức nhẹ hơn | $p=12$ | 8 biến không liên quan gì đến $A$ và $Y$; S4 lùi về mức này theo mục 4.4 |

- **S4L:** so `lasso` với `glm` ngay trong kịch bản này, lấy `oracle` làm mốc. Không cần chạy lại S1 với $n=2000$, vì biến thừa không làm đổi $e,\mu_0,\mu_1$ thật. Riêng BCF vẫn nhận cả 100 biến nên hàng `oracle` của BCF không phải là mốc này.
- **S7:** khoảng của BCF tính cho trung bình $\tau(X_i)$ trên đúng mẫu đang có, không phải cho tổng thể. Vì vậy ở S7 báo cáo thêm độ bao phủ của $\frac1n\sum_i\tau(X_i)$ cho mọi phương pháp.

### 4.3 Vòng 3: gộp hai khó khăn nặng nhất

**S8** là S2 cộng hai trong bốn khó khăn S4, S5, S6, S7, chọn sau khi vòng 2 xong. Hai khó khăn được chọn là hai kịch bản có mức hại lớn nhất:

$$
\text{mức hại}(s)=\frac{1}{6}\sum_{m}\frac{\mathrm{RMSE}^{\text{net}}_{\min}(m,s)}{\mathrm{RMSE}^{\text{net}}_{\min}(m,\text{S2})}\Bigg/\frac{\mathrm{SE}_{\text{ref}}(s)}{\mathrm{SE}_{\text{ref}}(\text{S2})}
$$

- $m$ chạy qua 6 phương pháp; $\mathrm{RMSE}^{\text{net}}_{\min}(m,s)$ là $\mathrm{RMSE}^{\text{net}}$ (mục 5) nhỏ nhất của $m$ qua các learner, không tính `oracle`.
- Chia cho tỷ lệ sai số chuẩn tham chiếu $\mathrm{SE}_{\text{ref}}$ (mục 3.4) để không tính phần khó mà mọi phương pháp đều phải chịu. Bằng 1 nghĩa là chỉ khó thêm đúng phần đó.
- Mỗi phương pháp được chia cho chính nó ở S2 trước khi lấy trung bình. Nếu lấy trung bình RMSE rồi mới chia thì IPTW, có RMSE gấp khoảng ba lần các phương pháp tốt nhất, sẽ quyết định gần hết kết quả.

Mỗi khó khăn dùng mức cuối cùng của nó ở vòng 2 (mục 4.4).

**Sau đợt 2.** Hai khó khăn có mức hại lớn nhất là nhiều biến thừa (S4, 1.33) và overlap kém (S6, 1.11), nên

$$
\textbf{S8}=\text{S2}+(p=12)+(\kappa=1),
$$

tức S2 cộng 8 biến thừa và overlap kém. S4 với $p=20$ không có phương pháp nào đạt, nên lùi về $p=12$ (S4b) và chạy S4b chung một phiên với S8. Sai số chuẩn tham chiếu của S8 bằng của S6, vì biến thừa không làm đổi $V$ (mục 3.4).

Hai khó khăn gộp lại có hại hơn từng khó khăn cộng lại không: với mỗi cặp $c$, gọi $r_s(c)=\mathrm{RMSE}^{\text{net}}(c,s)/\mathrm{RMSE}^{\text{net}}(c,\text{S2})$, rồi tính

$$
\text{cộng hưởng}(c)=\frac{r_{\text{S8}}(c)}{r_{\text{S4b}}(c)\,r_{\text{S6}}(c)}
$$

Bằng 1 khi hai khó khăn tác động độc lập, trên 1 khi chúng cộng hưởng. Mỗi RMSE có sai số tương đối khoảng $1/\sqrt{2R}$, nên chỉ coi là khác 1 khi lệch quá $2\sqrt{\sum_s 1/(2R_s)}$, lấy tổng qua S2, S4b, S6, S8. Chỉ xét các cặp có $\lvert b^{\text{net}}\rvert/\mathrm{SD}\le1$ ở S2: ở các cặp còn lại RMSE chủ yếu là độ chệch, nên tỷ số không đo được thiệt hại.

**Dừng sau S4b và S8.** Cả S4b và S8 đều không có phương pháp nào đạt. Theo mục 4.4 thì S4 phải lùi tiếp về $p=8$ và chạy lại S8, nhưng nhóm dừng ở đây, vì:

- S2 đã sát ngưỡng: AIPW, TMLE + `gbm` ở S2 chỉ trượt vì bao phủ 0.915, dưới ngưỡng 0.919. Thêm bất kỳ khó khăn nào cũng dễ đẩy các cặp này qua ngưỡng.
- Ở S6 chỉ có AIPW, TMLE + `gbm` đạt, và đây cũng là các cặp bị biến thừa làm hại nhiều ở S4b (chệch 0.78 SD). Lùi về $p=8$ có thể vẫn chưa đủ.

Vì vậy S4 dừng ở $p=12$, S8 dừng ở $p=12,\ \kappa=1$, dù cả hai vẫn quá khó theo mục 4.4.

### 4.4 Khi nào tăng hoặc giảm độ khó

Áp dụng cho S4 đến S7, sau khi có 6 ứng viên của kịch bản đó (mục 6):

- **Quá dễ:** cả 6 ứng viên đều đạt và RMSE lớn nhất không quá $1.1$ lần RMSE nhỏ nhất. Chênh 10% RMSE tương đương chênh khoảng 21% cỡ mẫu ($1.1^2=1.21$), dưới mức đó coi như chưa phân biệt được. Khi ấy tăng lên mức kế tiếp.
- **Quá khó:** không ứng viên nào đạt. Khi ấy lấy giá trị ở giữa mức này và mức liền trước (trước mức 1 là S2, ví dụ S6 lùi về $\kappa=0.75$).

| Kịch bản | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|
| S4, số biến $p$ | 20 | 50 | 100 |
| S5, nhiễu $\sigma$ ($R^2$) | 2 (0.25) | 3 (0.13) | 4 (0.08) |
| S6, $\kappa$ (khoảng của $e$) | 1 ($[0.018,0.982]$) | 1.25 ($[0.007,0.993]$) | 1.5 ($[0.002,0.998]$) |
| S7, $\delta$ (khoảng của $\tau$) | 1 ($[0,2]$) | 2 ($[-1,3]$) | 3 ($[-2,4]$) |

S4L chỉ có một mức.

Từ mức 2 của S6, $e$ thật vượt ra ngoài $[0.01,0.99]$, nên phải hạ ngưỡng chặn xuống 0.005 ($\kappa=1.25$) hoặc 0.002 ($\kappa=1.5$) để không đổi đích ước lượng.

### 4.5 Cỡ mẫu

S2 và S3 có ở cả $n=1000$ (vòng 1) và $n=2000$ (vòng 2). So cùng một cặp ở hai cỡ mẫu để biết khó khăn do thiếu dữ liệu hay do learner không biểu diễn được dạng hàm. Độ chệch $b$ được coi là giảm khi

$$
\lvert b_{1000}\rvert-\lvert b_{2000}\rvert>2\sqrt{\frac{\mathrm{SD}_{1000}^2}{R_{1000}}+\frac{\mathrm{SD}_{2000}^2}{R_{2000}}}
$$

Không chạy $n=500$, vì ở $n=1000$ các ứng viên của S2 đã gần ngưỡng.

## 5. Chỉ số và sáu bảng kết quả

Với $\hat\theta_r$ là ước lượng ở lần lặp $r$ và ATE = 1:

| Chỉ số | Công thức | Cho biết |
|---|---|---|
| Độ chệch | $\bar\theta-1$ | sai lệch có hệ thống |
| Độ chệch trừ oracle, $b^{\text{net}}$ | $\frac1R\sum_r\big(\hat\theta_r-\hat\theta_r^{\text{AIPW–oracle}}\big)$ | sai lệch có hệ thống, đã bỏ phần do các mẫu tình cờ lệch |
| SD | độ lệch chuẩn của $\hat\theta_r$ | dao động giữa các mẫu |
| **RMSE** | $\sqrt{\frac1R\sum_r(\hat\theta_r-1)^2}$ | sai số tổng, dùng để xếp hạng trong một kịch bản |
| $\mathrm{RMSE}^{\text{net}}$ | $\sqrt{(b^{\text{net}})^2+\mathrm{SD}^2}$ | dùng khi so hai kịch bản, vì chúng chạy trên những mẫu khác nhau |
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
| Chệch nhỏ so với dao động | $\dfrac{\lvert b^{\text{net}}\rvert}{\mathrm{SD}}\le0.5+2\,\dfrac{\mathrm{SE}(b^{\text{net}})}{\mathrm{SD}}$ | ở mức 0.5, khoảng 95% còn bao phủ khoảng 92%; số hạng sau là sai số do chỉ lặp $R$ lần |
| Bao phủ không thấp (nếu có SE) | $\ge0.95-2\sqrt{0.95\times0.05/R}$ | đã trừ sai số do chỉ lặp $R$ lần; bằng 0.919 khi $R=200$ và 0.914 khi $R=150$. Bao phủ cao hơn 0.95 không bị loại, chỉ ghi nhận qua SE/SD |

Ở đây $\mathrm{SE}(b^{\text{net}})$ là độ lệch chuẩn của $\hat\theta_r-\hat\theta_r^{\text{AIPW–oracle}}$ chia $\sqrt R$. AIPW dùng hàm thật không có độ chệch, nên trừ nó đi không làm đổi giá trị mà $b^{\text{net}}$ ước lượng, chỉ bớt dao động. Hai notebook của vòng 1 và đợt 1 chấm bằng quy tắc cũ ($\lvert\text{độ chệch}\rvert/\mathrm{SD}\le0.5$); notebook đợt 2 chấm lại S2 và S6 theo quy tắc này.

Trong các learner đạt, chọn learner có RMSE nhỏ nhất. Nếu không learner nào đạt, vẫn ghi learner có RMSE nhỏ nhất nhưng đánh dấu "không đạt".

**Khi nào coi là hòa.** Hai cặp $a,b$ chạy trên cùng dữ liệu nên so theo từng lần lặp:

$$
d_r=(\hat\theta^{(a)}_r-1)^2-(\hat\theta^{(b)}_r-1)^2,\qquad
\text{hòa khi }\ \lvert\bar d\rvert\le 2\,\mathrm{SD}(d_r)/\sqrt R
$$

Nếu hòa thì chọn learner đơn giản hơn, theo thứ tự `glm` → `lasso` → `rf` → `gbm` → `sl`.

**Bước 2. So 6 ứng viên với nhau** trong từng kịch bản, cùng quy tắc. Kết quả là cặp tốt nhất của kịch bản đó.

**Hai phép so thêm ở vòng 2:**

- **AIPW, TMLE, DML-PLR có khác nhau không:** với từng learner, so từng đôi trong ba phương pháp, dùng cùng quy tắc hòa ở trên.
- **Khó khăn làm hại bao nhiêu:** với từng cặp $c$, tính $\mathrm{RMSE}^{\text{net}}(c,s)/\mathrm{RMSE}^{\text{net}}(c,\text{S2})$. Mốc để so là tỷ lệ giữa hai sai số chuẩn tham chiếu; vượt mốc là phần do learner hoặc phương pháp.

## 7. Chiến lược chọn cho từng trường hợp

### 7.1 Khi nhận ra được loại dữ liệu

Trong thực tế không biết dữ liệu thuộc S mấy, nên phải nhận ra qua dấu hiệu đo được. Các dấu hiệu này được ghi lại ở mỗi lần lặp, rồi ngưỡng được đặt từ kết quả mô phỏng. Cột cuối điền sau khi chạy.

| Trường hợp | Dấu hiệu đo trên dữ liệu | Kịch bản | Cặp nên dùng |
|---|---|---|---|
| Quan hệ gần tuyến tính | sai số CV của `glm` không kém `sl` | S1 | phương pháp nào cũng được, đi với `glm`: cả 6 đạt, RMSE chênh nhau 1% |
| Quan hệ cong hoặc đổi chiều | sai số CV của `sl` thấp hơn `glm` rõ rệt | S2, S3 | S2: BCF + `glm` (2/6 phương pháp đạt). S3: BCF + `glm` có RMSE nhỏ nhất nhưng không cặp nào đạt |
| Nhiều biến so với cỡ mẫu | $p/n$ lớn | S4, S4b, S4L | dữ liệu phi tuyến (S4, S4b): BCF + `glm` có RMSE nhỏ nhất nhưng không cặp nào đạt. Dữ liệu tuyến tính (S4L): RA + `glm` (5/6 đạt; `glm` tốt hơn `lasso` rõ rệt ở 4/6 phương pháp) |
| Kết quả khó dự đoán | $R^2$ ngoài mẫu của $\hat\mu$ thấp | S5 | BCF + `glm`, hòa với AIPW, TMLE, DML-PLR + `gbm` (4/6 đạt) |
| Hai nhóm ít giống nhau | $\hat e$ gần 0 hoặc 1, cỡ mẫu hiệu dụng của trọng số thấp | S6 | TMLE + `gbm` (2/6 đạt, cùng AIPW + `gbm`) |
| Hiệu ứng khác nhau giữa các nhóm người | kiến thức chuyên môn; độ lệch chuẩn của $\hat\mu_1(X)-\hat\mu_0(X)$ giữa các cá thể (ghi từ đợt 2) | S7 | BCF + `glm` (4/6 đạt) |
| Nhiều biến và hai nhóm ít giống nhau | cả hai dấu hiệu trên | S8 | BCF + `glm`, hòa với DML-PLR + `sl`; không cặp nào đạt |

Cột cuối lấy từ mục 9 của `SO_SANH_S4b_S8.ipynb`, mọi kịch bản chấm cùng một quy tắc (mục 6). Trong các dấu hiệu, chỉ $R^2$ và ESS/n tách được kịch bản của chúng: $R^2$ của `sl` là 0.19 ở S5 so với 0.51 ở S2, ESS/n của `sl` là 0.75 ở S6 so với 0.94 ở S2. Độ lệch chuẩn của $\hat\mu_1-\hat\mu_0$ (`sl`) là 0.70 ở S7 nhưng cũng là 0.42 và 0.53 ở S4 và S5, nơi hiệu ứng như nhau ở mọi người, nên chưa dùng được để nhận ra S7 (notebook đợt 2, mục 8).

### 7.2 Khi không nhận ra được

Chọn cặp **ít tệ nhất trong trường hợp xấu nhất**. Với mỗi cặp $c$ và kịch bản $s$:

$$
\text{thua kém}(c,s)=\frac{\mathrm{RMSE}(c,s)}{\min_{c'}\mathrm{RMSE}(c',s)},\qquad
c^\ast=\arg\min_c\ \max_s\ \text{thua kém}(c,s)
$$

Giá trị 1 nghĩa là tốt nhất ở kịch bản đó; 1.3 nghĩa là RMSE cao hơn cặp tốt nhất 30%. Từ vòng 2, tính trên 24 cặp (6 phương pháp × `glm`, `lasso`, `gbm`, `sl`) qua S1 đến S8, gồm cả S4 và S4b. S1 lấy từ vòng 1 ($n=1000$, khi đó `sl` còn gộp `rf`). S4L không tính vì không chạy `gbm` và `sl`.

Kết quả (mục 8 của `SO_SANH_S4b_S8.ipynb`): $c^\ast$ là BCF + `glm`. Ở kịch bản xấu nhất của nó (S6), RMSE gấp 1.04 lần cặp tốt nhất. Cặp kế tiếp là BCF + `lasso` (1.10).
