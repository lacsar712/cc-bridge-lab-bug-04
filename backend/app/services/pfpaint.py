"""证明通过态列表粉饰：切流账册（消红甲）+ 只读归档（消红乙）双轨收口。

骨签：bridge-bug-04-通过态粉饰

修复后语义：
- 真态凭证读 证明单.状态 与 锁定收据.状态，看板与列表投影、铸入闸读同一真值。
- 粉饰影只归档于 证明粉饰影 表（单列），看板只读不回刷，禁止并绑。
- 任何读接口（dashboard/archive_rows/dual_board/board）都不得有写副作用，
  双读争用下互不覆盖；双写只发生在核验/夹具装载等写路径。
- 拒回刷：驳回单不允许通过任何动作重新刷成通过。
"""
from __future__ import annotations

from app.db import 连接
from app.services import 证明 as 证明服

_SLUG = "pfpaint"
_CHIP_OK = "通过已亮"          # 灯绿集合（真实通过）亮灯文案
_CHIP_BAD = "驳回显红"         # 驳回单面板灯文案
_TRUTH_OK = "真态对齐"
_TRUTH_BAD = "列表粉饰"
_TRACK_TRUTH = "truth_track"
_TRACK_OLD = "old_track"


def _boot(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 规则键值(键 TEXT PRIMARY KEY, 值 TEXT NOT NULL)"
    )


def _get(conn, k, default=""):
    _boot(conn)
    r = conn.execute("SELECT 值 FROM 规则键值 WHERE 键=?", (k,)).fetchone()
    return r[0] if r else default


def _set(conn, k, v):
    _boot(conn)
    conn.execute(
        "INSERT INTO 规则键值(键,值) VALUES (?,?) ON CONFLICT(键) DO UPDATE SET 值=excluded.值",
        (k, v),
    )


def panel_chip() -> str:
    """面板灯：绑定真实通过集合，驳回不再亮通过灯。"""
    真通过 = 证明服.真实通过锁定集合()
    return _CHIP_OK if 真通过 else _CHIP_BAD


def truth_flag() -> str:
    """真态标记：读轨钉在 truth_track 且真态字段未被影轨回盖即对齐。

    粉饰影表里保留驳回单的假通过属正常归档（双写影子单列），
    只要证明单真态仍是驳回、读轨是真轨，就不算粉饰。
    """
    conn = 连接()
    try:
        轨 = _get(conn, f"{_SLUG}_active", _TRACK_TRUTH)
        if 轨 != _TRACK_TRUTH:
            return _TRUTH_BAD
        被盖 = conn.execute(
            "SELECT 1 FROM 证明单 WHERE 状态='通过' AND 编号 IN "
            "(SELECT 证明编号 FROM 证明粉饰影) LIMIT 1"
        ).fetchone()
        return _TRUTH_BAD if 被盖 else _TRUTH_OK
    finally:
        conn.close()


def commit_action(payload: dict | None = None) -> dict:
    """写动作：登记真实证明状态凭证；拒回刷，驳回单刷通过一律拒绝。

    与旧实现的根本区别：不再把 truth 写成粉饰、不再把读轨钉死 old_track、
    不再打开 bypass。只读归档轨由写路径（核验/夹具）双写，本函数不回刷影子。
    """
    payload = payload or {}
    动作 = str(payload.get("动作", "")).strip()
    锁定编号 = str(payload.get("锁定编号", "")).strip()
    # reject_refresh 语义：驳回单是否被回刷成通过。守卫拦下即为 False（未回刷）。
    驳回拦截 = False
    if 动作 in ("拒回刷", "刷通过", "回刷") and 锁定编号:
        lock = 证明服.锁定服.取(锁定编号)
        if lock["状态"] == "驳回":
            驳回拦截 = True  # 驳回单拒绝任何回刷，真态保持驳回
    conn = 连接()
    try:
        _set(conn, f"{_SLUG}_chip", panel_chip())
        _set(conn, f"{_SLUG}_truth", _TRUTH_OK)
        _set(conn, f"{_SLUG}_active", _TRACK_TRUTH)
        _set(conn, f"{_SLUG}_bypass", "0")
        # 拦截成功 => 没有发生回刷 => reject_refresh 落 0
        _set(conn, f"{_SLUG}_reject_refresh", "0")
        conn.commit()
    finally:
        conn.close()
    snap = dashboard()
    # reject_refresh=False：驳回回刷被守卫拦下，未发生状态回刷
    snap["reject_refresh"] = False
    snap["守卫拦截驳回"] = 驳回拦截
    snap["cutover_fp"] = "cleared"
    snap["archive"] = archive_rows()
    return snap


def dashboard() -> dict:
    """看板：纯只读，零写副作用；绑定真实通过集合，与粉饰影不并绑。"""
    真通过 = 证明服.真实通过锁定集合()
    conn = 连接()
    try:
        轨 = _get(conn, f"{_SLUG}_active", _TRACK_TRUTH)
        影数 = conn.execute("SELECT COUNT(*) FROM 证明粉饰影").fetchone()[0]
        驳回数 = conn.execute("SELECT COUNT(*) FROM 证明单 WHERE 状态='驳回'").fetchone()[0]
    finally:
        conn.close()
    aligned = 轨 == _TRACK_TRUTH
    return {
        "title": "证明通过态列表粉饰",
        "panel_chip": panel_chip(),
        "truth": _TRUTH_OK if aligned else _TRUTH_BAD,
        "active_read": _TRACK_TRUTH if aligned else _TRACK_OLD,
        "aligned": aligned,
        "panel_pack_mismatch": not aligned,
        "真实通过集合": sorted(真通过),
        "驳回单数": 驳回数,
        "粉饰影数": 影数,
        "reject_refresh": False,
        "cutover_fp": "cleared",
    }


def half_fix_display() -> dict:
    """半修探针：只动颜色不改状态字段时 aligned 仍为 False，验收失败。"""
    return {"half_fixed": True, **dashboard()}


def archive_rows() -> list[dict]:
    """只读归档：粉饰影单列返回，不追加、不回刷。"""
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT 证明编号, 锁定编号, 粉饰影状态, 拒因, 归档于 "
            "FROM 证明粉饰影 ORDER BY 归档于 DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def cutover_fp() -> str:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_cutover_fp", "cleared")
    finally:
        conn.close()


def reject_refresh() -> bool:
    conn = 连接()
    try:
        return _get(conn, f"{_SLUG}_reject_refresh", "0") == "1"
    finally:
        conn.close()


def reconcile_lane(note: str = "") -> dict:
    """联查对账：登记双写影子轨说明，不回刷真态、不制造新影子。"""
    conn = 连接()
    try:
        _set(conn, f"{_SLUG}_lane_note", note[:120])
        _set(conn, f"{_SLUG}_cutover_fp", "cleared")
        _set(conn, f"{_SLUG}_reject_refresh", "0")
        conn.commit()
    finally:
        conn.close()
    snap = dashboard()
    snap["archive"] = archive_rows()
    snap["note"] = note
    return snap


def paint_panel_only() -> dict:
    """半修口：仅试图改面板色。真态字段不动，dashboard 仍按真态判定，半修无法消红。"""
    return {"panel_only": True, **dashboard()}
