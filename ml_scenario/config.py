"""
config.py - Cấu hình Monte Carlo dùng chung cho mọi notebook kịch bản.

Chỉ chứa tham số bắt buộc (seed, số lần lặp, ngân sách tune, phần cứng, đường dẫn).
Tham số của DGP (gamma, beta, tau, ...) nằm trong simulate/<nhóm>.py.
"""

from __future__ import annotations

import os
import zlib
from pathlib import Path

import numpy as np

# Đường dẫn: trên Kaggle thư mục code (/kaggle/input/...) chỉ đọc, nên ghi ra /kaggle/working
ROOT = Path(__file__).resolve().parent
OUT = Path("/kaggle/working") if Path("/kaggle/working").exists() else ROOT
DATA_DIR = OUT / "data"
RESULTS_DIR = OUT / "results"

# Monte Carlo
SEED = 20261021                          # seed gốc duy nhất; mọi seed con suy ra từ đây
R = int(os.getenv("R", 1000))            # số lần lặp; chạy thử nhanh: đặt biến môi trường R=20
N_GRID = (500, 1000, 2000)               # mặc định; notebook nào cần lưới khác thì tự khai báo
ALPHA = 0.05
Z = 1.959963984540054                    # phân vị chuẩn 1 - ALPHA/2, CI 95%

# Learner: ngân sách tune per rep
K_FOLDS = 5                              # cross-fitting nuisance
CV_FOLDS = 3                             # CV bên trong khi tune
N_ITER = 10                              # số cấu hình siêu tham số thử mỗi lần tune

# Phần cứng
try:
    import torch
    N_GPUS = torch.cuda.device_count()   # Kaggle T4 x2 -> 2; máy local RTX 3050 -> 1
except ImportError:
    N_GPUS = 0
N_JOBS = int(os.getenv("N_JOBS", os.cpu_count() or 1))


def seed_for(group: str, scenario: str, n: int, rep: int, stream: int = 0) -> np.random.SeedSequence:
    """
    Seed của một (nhóm, kịch bản, n, rep). Không phụ thuộc thứ tự chạy, n_jobs hay số GPU.
    stream: 0 = dữ liệu; 1 = learner (chia fold, tune, random_state); 2 = mẫu lớn tính truth/giới hạn.
    crc32 thay cho hash() (đổi theo phiên Python) và cho tổng ký tự (dễ trùng mã).
    """
    return np.random.SeedSequence([SEED, zlib.crc32(f"{group}/{scenario}".encode()), int(n), int(rep), int(stream)])


def device_for(rep: int) -> str:
    """Chia các rep đều cho các GPU: rep chẵn cuda:0, rep lẻ cuda:1 (khi có 2 GPU)."""
    return f"cuda:{rep % N_GPUS}" if N_GPUS else "cpu"
