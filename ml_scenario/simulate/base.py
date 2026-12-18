"""
base.py - Phần dùng chung khi sinh dữ liệu: sigmoid, hiệu chỉnh hệ số chặn, ghi/đọc data/.

Hợp đồng của mọi kịch bản: sim.generate(scenario, n, seed) -> DataFrame gồm
    covariate, A, Y  (dữ liệu quan sát)
    e, tau           (sự thật: PS thật, hiệu ứng từng đơn vị; không bao giờ đưa vào learner)
    mu0, Y0, Y1      (nếu kịch bản có, dùng cho learner oracle và kiểm tra)
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .. import config

N_REF = 200_000          # mẫu tham chiếu để hiệu chỉnh hệ số chặn
REF_SEED = 12345         # seed cố định của mẫu tham chiếu, độc lập với Monte Carlo


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))


def calibrate_intercept(lin: np.ndarray, target: float, iters: int = 60) -> float:
    """Chia đôi: chọn g0 sao cho mean(sigmoid(g0 + lin)) = target."""
    lo, hi = -50.0, 50.0
    for _ in range(iters):
        mid = (lo + hi) / 2
        if sigmoid(mid + lin).mean() < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def data_path(group: str, scenario: str, n: int) -> Path:
    return config.DATA_DIR / group / scenario / f"n{n}.parquet"


def write(sim, scenario: str, n: int, R: int | None = None, overwrite: bool = False, chunk: int = 100) -> Path:
    """
    sim là module simulate/<nhóm>.py. Sinh R rep với seed config.seed_for(sim.GROUP, scenario, n, rep, stream=0)
    và ghi một file parquet (cột rep).
    Ghi theo từng khối rep để không giữ cả R rep trong RAM; ghi ra file tạm rồi đổi tên,
    nên file dở dang (phiên bị ngắt) không bao giờ bị coi là đã xong.
    File đã có đủ R*n dòng (và overwrite=False) thì bỏ qua. File có R khác (vd. còn lại từ lần chạy thử R=20)
    thì sinh lại: dữ liệu chỉ phụ thuộc seed nên không mất gì.
    """
    R, group = (config.R if R is None else R), sim.GROUP
    path = data_path(group, scenario, n)
    if path.exists() and not overwrite and pq.ParquetFile(path).metadata.num_rows == R * n:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    writer = None
    try:
        for start in range(0, R, chunk):
            parts = [sim.generate(scenario, n, config.seed_for(group, scenario, n, rep)).assign(rep=rep)
                     for rep in range(start, min(start + chunk, R))]
            table = pa.Table.from_pandas(pd.concat(parts, ignore_index=True), preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(tmp, table.schema, compression="zstd")
            writer.write_table(table)
    finally:
        if writer is not None:
            writer.close()
    tmp.replace(path)
    return path


def load(sim, scenario: str, n: int) -> pd.DataFrame:
    """Đọc mọi rep của (kịch bản, n). Dùng df.groupby("rep") để lấy từng rep."""
    return pq.read_table(data_path(sim.GROUP, scenario, n)).to_pandas()


def size_gb(n_grid, R: int, n_cols: int, n_scenarios: int = 1) -> float:
    """Ước lượng dung lượng chưa nén của data/ (float64): R * sum(n) * số cột * 8 byte."""
    return n_scenarios * R * sum(n_grid) * n_cols * 8 / 1e9
