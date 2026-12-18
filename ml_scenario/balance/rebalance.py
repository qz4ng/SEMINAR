"""rebalance.py - Kiểm tra -> áp method -> kiểm tra lại, cho phần khảo sát một mẫu trong notebook."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .check import balance_table
from .methods import apply, ipw_weights


def rebalance(a, e, covs: pd.DataFrame, method: str = "none", **kw):
    """Trả (b, bảng cân bằng trước/sau trên các quan sát được giữ). b như balance.apply."""
    b = apply(a, e, method, **kw)
    k = np.ones(len(a), bool) if b["keep"] is None else b["keep"]
    w = ipw_weights(a[k], b["e"][k]) if b["w"] is None else b["w"][k]
    return b, balance_table(covs[k], a[k], w)
