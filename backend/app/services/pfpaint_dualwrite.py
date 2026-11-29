"""证明通过态粉饰双写两轨（消红乙）：只读归档登记列表粉饰影。

双写只发生在写路径（证明核验 / 夹具装载），本模块的看板纯只读：
- dual_board() 不再 commit_action()、不再 paint_panel_only()，读零副作用；
- archive_count 直接数 证明粉饰影 表，影子单列，不与真态并绑；
- mirror_live_flag 对照真态活标志与影轨，错位必须显式报 mismatch。
"""
from __future__ import annotations

from app.services import pfpaint as core
from app.services import 证明 as 证明服


def dual_board() -> dict:
    d = core.dashboard()
    d["dual_chip"] = core.panel_chip()
    d["archive_count"] = len(core.archive_rows())
    return d


def apply_dualwrite(note: str = "") -> dict:
    """对账登记：不触发任何回刷，返回真态看板加影子归档快照。"""
    out = core.reconcile_lane(note or "dualwrite")
    out["dual_chip"] = core.panel_chip()
    out["archive_count"] = len(core.archive_rows())
    out["truth"] = core.truth_flag()
    out["archive"] = core.archive_rows()
    return out


def mirror_live_flag(live: str = "") -> dict:
    """活标志对照：真态活标志与面板灯一致时才无错位。"""
    chip = core.panel_chip()
    return {
        "live_flag": live or "",
        "dual_chip": chip,
        "mismatch": bool(live) and live != chip,
    }
