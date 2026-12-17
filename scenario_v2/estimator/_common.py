"""_common.py - Phần dùng chung của các estimator: lỗi fit, kiểm tra rank/PS, Hájek, SE từ hàm ảnh hưởng."""

from __future__ import annotations

import numpy as np


class FitFailure(ValueError):
    """Fit không xác định hoặc không hội tụ; thông điệp là mã lý do, ghi vào cột status."""


def check_rank(x: np.ndarray) -> None:
    if np.linalg.matrix_rank(x) < x.shape[1]:
        raise FitFailure("rank_deficient")


def check_ps(e: np.ndarray) -> None:
    """Không clip âm thầm: e ngoài (0, 1) là lỗi; muốn cắt thì chọn balance trim / clip_ps / winsorize."""
    if not np.all(np.isfinite(e)) or np.any((e <= 0) | (e >= 1)):
        raise FitFailure("ps_at_boundary")


def need(nu: dict, part: str) -> None:
    """part = "e" hoặc "mu"; báo lại lý do lỗi của nuisance nếu nuisance đó fit thất bại."""
    keys = ("mu0", "mu1") if part == "mu" else (part,)
    if any(nu.get(k) is None for k in keys):
        raise FitFailure(nu.get("status", {}).get(part) or f"missing_{part}")


def se_from_if(psi: np.ndarray) -> float:
    return float(np.std(psi, ddof=1) / np.sqrt(len(psi)))


def hajek(y, w1, w0):
    """Hájek: chênh lệch trung bình có trọng số chuẩn hóa. Trả (est, psi plug-in, m1, m0)."""
    m1, m0 = (w1 @ y) / w1.sum(), (w0 @ y) / w0.sum()
    psi = w1 * (y - m1) / w1.mean() - w0 * (y - m0) / w0.mean()
    return float(m1 - m0), psi, m1, m0
