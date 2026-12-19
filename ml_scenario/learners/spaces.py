"""spaces.py - Không gian siêu tham số của từng learner (ParameterSampler lấy N_ITER cấu hình mỗi lần tune)."""

SPACES = {
    "rf": {"min_samples_leaf": [1, 2, 5, 10, 20], "max_features": ["sqrt", 0.33, 0.5, 0.8, 1.0]},
    "gbm": {"max_depth": [2, 3, 4, 5, 6], "learning_rate": [0.01, 0.03, 0.05, 0.1, 0.2],
            "min_child_weight": [1, 3, 5, 10], "subsample": [0.6, 0.8, 1.0],
            "colsample_bytree": [0.6, 0.8, 1.0], "reg_lambda": [0.1, 1.0, 10.0]},
    "mlp": {"hidden": [(32,), (64,), (128,), (64, 32), (128, 64)], "lr": [3e-4, 1e-3, 3e-3],
            "weight_decay": [0.0, 1e-5, 1e-4, 1e-3], "dropout": [0.0, 0.1, 0.2], "batch_size": [64, 128, 256]},
}
ROUNDS = {"gbm": "n_estimators", "mlp": "epochs"}     # tham số do early stopping quyết định
MAX_ROUNDS = {"gbm": 2000, "mlp": 1000}               # trần khi tune có early stopping
PATIENCE = {"gbm": 50, "mlp": 20}                     # số vòng không cải thiện thì dừng
RF_TREES = 300
RF_TUNE_TREES = 100                                   # đủ để xếp hạng cấu hình khi tune; fit cuối dùng RF_TREES
SL_BASE = ("glm", "lasso", "rf", "gbm")               # learner con mặc định của super learner (vòng 1); không có mlp vì tune quá lâu
