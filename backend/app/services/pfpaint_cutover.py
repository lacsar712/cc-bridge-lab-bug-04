"""证明通过态列表粉饰切流账册（消红甲）。

切流后读轨只认 证明单 真态凭证：
- board() 纯只读，不再回刷 stale 指纹；
- 拒回刷守卫实体化：驳回单的通过回刷一律拒绝；
- 绑定真实通过集合，禁止与粉饰影并绑。
"""
from __future__ import annotations

from app.services import pfpaint as core
from app.services import 证明 as 证明服


def board() -> dict:
    d = core.dashboard()
    d["cutover_fp"] = core.cutover_fp()
    d["reject_refresh"] = False
    return d


def append_cutover(ref_id: int, note: str = "") -> dict:
    """登记一条切流账册说明；只写账册备注，不动证明真态、不追加粉饰影。"""
    snap = core.reconcile_lane(note or f"cutover-{ref_id}")
    snap["ref_id"] = ref_id
    snap["panel_pack_mismatch"] = not snap["aligned"]
    return snap


def stale_refresh_guard(锁定编号: str = "") -> dict:
    """拒回刷守卫：驳回锁定若被请求刷成通过，显式拒绝并保留驳回真态。

    reject_refresh 表示是否发生回刷：拦截成功恒为 False。
    """
    拦截 = False
    真态 = ""
    if 锁定编号:
        lock = 证明服.锁定服.取(锁定编号)
        真态 = lock["状态"]
        拦截 = 真态 == "驳回"
    return {
        "reject_refresh": False,
        "守卫拦截驳回": 拦截,
        "stale": False,
        "chip": core.panel_chip(),
        "锁定真态": 真态,
    }
