"""证明通过态列表粉饰审计汇总。"""
from __future__ import annotations

from app.services import pfpaint as core
from app.services import pfpaint_cutover as cut
from app.services import pfpaint_dualwrite as dual


def audit_summary():
    return {
        "core": core.dashboard(),
        "cutover": cut.board(),
        "dual": dual.dual_board(),
        "half": core.half_fix_display(),
    }
