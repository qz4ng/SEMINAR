"""
bcf.py - Bayesian causal forest (Hahn, Murray & Carvalho 2020) bằng stochtree: Y = mu(X, e) + tau(X) A + eps.

e chỉ là biến đầu vào thêm của rừng mu; mu và tau học trên toàn mẫu bằng MCMC, không cross-fit, không dùng w.
est = trung bình hậu nghiệm của mean_i tau(X_i), SE = SD hậu nghiệm. Hậu nghiệm này lấy trung bình trên đúng các X_i của mẫu,
nên khi tau(X) không đồng nhất SE không gồm dao động của X giữa các mẫu.
"""

from ._common import covariates, need

GFR, MCMC = 10, 300   # số vòng khởi động grow-from-root, số mẫu MCMC giữ lại (như notebook L0)


def estimate(a, y, X, nu, w=None):
    need(nu, "e")
    from stochtree import BCFModel
    model = BCFModel()
    model.sample(X_train=covariates(X), Z_train=a, y_train=y, propensity_train=nu["e"], num_gfr=GFR, num_mcmc=MCMC,
                 general_params={"random_seed": nu["seed"], "num_threads": 1})   # 1 luồng: các rep đã chạy song song
    draws = model.tau_hat_train.mean(axis=0)
    # shortcut: metrics dùng CI = est ± 1.96 SD hậu nghiệm; cần phân vị 2.5%-97.5% thì thêm cột ci_lo, ci_hi vào raw
    return float(draws.mean()), float(draws.std(ddof=1))
