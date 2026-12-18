"""
mlp.py - MLP PyTorch bọc theo giao diện sklearn (fit / predict / predict_proba), chạy trên device cho trước.
Chuẩn hóa X (và y với regression) theo phần train. Early stopping: patience trên eval_set, khôi phục trọng số tốt nhất.
Tái lập: torch.manual_seed + use_deterministic_algorithms (cần CUBLAS_WORKSPACE_CONFIG, đặt trước khi import torch).
"""

from __future__ import annotations

import copy
import os

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin, RegressorMixin

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")


class _TorchMLP(BaseEstimator):
    _clf = True

    def __init__(self, hidden=(64,), lr=1e-3, weight_decay=0.0, dropout=0.0, batch_size=128, epochs=300,
                 patience=20, early_stop=False, device="cpu", random_state=0):
        self.hidden, self.lr, self.weight_decay, self.dropout = hidden, lr, weight_decay, dropout
        self.batch_size, self.epochs, self.patience, self.early_stop = batch_size, epochs, patience, early_stop
        self.device, self.random_state = device, random_state

    def _tensor(self, X):
        import torch
        X = (np.asarray(X, np.float32) - self.x_mean_) / self.x_std_
        return torch.as_tensor(X, dtype=torch.float32, device=self.device)

    def _target(self, y):
        import torch
        y = np.asarray(y, np.float32)
        if not self._clf:
            y = (y - self.y_mean_) / self.y_std_
        return torch.as_tensor(y, dtype=torch.float32, device=self.device)

    def fit(self, X, y, eval_set=None):
        import torch
        from torch import nn
        torch.manual_seed(self.random_state)
        torch.use_deterministic_algorithms(True, warn_only=True)
        X = np.asarray(X, np.float32)
        self.x_mean_, self.x_std_ = X.mean(0), X.std(0) + 1e-8
        y = np.asarray(y, np.float32)
        self.y_mean_, self.y_std_ = float(y.mean()), float(y.std() + 1e-8)
        if self._clf:
            self.classes_ = np.array([0, 1])
        layers, width = [], X.shape[1]
        for h in self.hidden:
            layers += [nn.Linear(width, h), nn.ReLU(), nn.Dropout(self.dropout)]
            width = h
        self.net_ = nn.Sequential(*layers, nn.Linear(width, 1)).to(self.device)
        opt = torch.optim.AdamW(self.net_.parameters(), lr=self.lr, weight_decay=self.weight_decay)
        loss_fn = nn.BCEWithLogitsLoss() if self._clf else nn.MSELoss()
        Xt, yt = self._tensor(X), self._target(y)
        val = (self._tensor(eval_set[0]), self._target(eval_set[1])) if (self.early_stop and eval_set) else None
        gen = torch.Generator().manual_seed(self.random_state)
        best, best_state, wait = np.inf, None, 0
        self.best_epoch_ = self.epochs - 1
        for epoch in range(self.epochs):
            self.net_.train()
            for idx in torch.randperm(len(Xt), generator=gen).split(self.batch_size):
                idx = idx.to(self.device)
                opt.zero_grad()
                loss_fn(self.net_(Xt[idx]).squeeze(1), yt[idx]).backward()
                opt.step()
            if val is None:
                continue
            self.net_.eval()
            with torch.no_grad():
                v = float(loss_fn(self.net_(val[0]).squeeze(1), val[1]))
            if v < best - 1e-7:
                best, best_state, wait, self.best_epoch_ = v, copy.deepcopy(self.net_.state_dict()), 0, epoch
            else:
                wait += 1
                if wait >= self.patience:
                    break
        if best_state is not None:
            self.net_.load_state_dict(best_state)
        return self

    def _raw(self, X):
        import torch
        self.net_.eval()
        with torch.no_grad():
            return self.net_(self._tensor(X)).squeeze(1).double().cpu().numpy()


class MLPClassifier(ClassifierMixin, _TorchMLP):
    _clf = True

    def predict_proba(self, X):
        p = 1.0 / (1.0 + np.exp(-self._raw(X)))
        return np.column_stack([1 - p, p])

    def predict(self, X):
        return (self.predict_proba(X)[:, 1] > 0.5).astype(int)


class MLPRegressor(RegressorMixin, _TorchMLP):
    _clf = False

    def predict(self, X):
        return self._raw(X) * self.y_std_ + self.y_mean_
