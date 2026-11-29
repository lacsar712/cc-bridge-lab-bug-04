"""跨链证明核验。

bridge-bug-04 修复约定：
- 真轨：证明单.状态 只存核验写入的真实状态（通过/驳回），任何读路径不得改写。
- 影轨：证明粉饰影 表单列归档旧「列表粉饰」留下的假通过，带中文拒因，永不回盖真态。
- 列表投影与铸入写闸读同一真值（证明单真态 + 锁定真态），粉饰影不进任何写闸判定。
"""
from __future__ import annotations

import uuid

from app.db import 连接
from app.services import 锁定 as 锁定服
from app.services import 校验 as 校
from app.services.时间 import 此刻

粉饰影亮灯 = "通过"  # 影轨归档的旧粉饰值：驳回单曾被刷成的假通过


def 列表(锁定编号: str | None = None) -> list[dict]:
    """读真态投影：状态字段原样返回，粉饰影以独立列附带，两套读面不并绑。"""
    conn = 连接()
    try:
        sql = (
            "SELECT p.*, s.粉饰影状态 AS 粉饰影状态, s.拒因 AS 拒因 "
            "FROM 证明单 p LEFT JOIN 证明粉饰影 s ON s.证明编号 = p.编号"
        )
        args: tuple = ()
        if 锁定编号:
            sql += " WHERE p.锁定编号=?"
            args = (锁定编号,)
        sql += " ORDER BY p.核验于 DESC"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def 取(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 证明单 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError(f"证明单不存在：{编号}")
        return dict(row)
    finally:
        conn.close()


def 真实通过锁定集合() -> set[str]:
    """真实通过集合：只认真态证明单，粉饰影不计入。铸入闸与此集合绑定。"""
    conn = 连接()
    try:
        rows = conn.execute(
            "SELECT DISTINCT 锁定编号 FROM 证明单 WHERE 状态='通过'"
        ).fetchall()
        return {r[0] for r in rows}
    finally:
        conn.close()


def 可铸灯(锁定编号: str) -> str:
    """先证闸灯：绿只发给锁定已证且持有真实通过证明的锁定；驳回显式红，其余灰。"""
    lock = 锁定服.取(锁定编号)
    if lock["状态"] == "驳回":
        return "红"
    if lock["状态"] == "已证" and 锁定编号 in 真实通过锁定集合():
        return "绿"
    return "灰"


def 归档粉饰影(conn, 编号: str, 锁定编号: str, 拒因: str = "", 于: str | None = None) -> None:
    """双写影轨：驳回单的旧粉饰假通过单列归档。须在调用方事务内执行，只读不改真态。"""
    conn.execute(
        "INSERT INTO 证明粉饰影(证明编号, 锁定编号, 粉饰影状态, 拒因, 归档于) "
        "VALUES (?,?,?,?,?) ON CONFLICT(证明编号) DO UPDATE SET "
        "粉饰影状态=excluded.粉饰影状态, 拒因=excluded.拒因",
        (编号, 锁定编号, 粉饰影亮灯, (拒因 or "").strip(), 于 or 此刻()),
    )


def 核验(payload: dict, 核验人: str) -> dict:
    锁定编号 = str(payload.get("锁定编号", "")).strip()
    lock = 锁定服.取(锁定编号)
    校.断言锁定可证(lock["状态"])
    根 = 校.检查哈希(str(payload.get("默克尔根", "")), "默克尔根")
    见证 = 校.检查见证(str(payload.get("见证摘要", "")))
    通过 = bool(payload.get("通过", True))
    备注 = str(payload.get("备注", "")).strip()
    拒因 = str(payload.get("拒因", "")).strip()
    编号 = "PF-" + uuid.uuid4().hex[:8].upper()
    状态 = "通过" if 通过 else "驳回"
    锁定新状态 = "已证" if 通过 else "驳回"
    conn = 连接()
    try:
        exist = conn.execute(
            "SELECT 编号 FROM 证明单 WHERE 锁定编号=? AND 状态='通过'", (锁定编号,)
        ).fetchone()
        if exist and 通过:
            raise ValueError("该锁定已有通过证明，勿重复核验")
        conn.execute(
            "INSERT INTO 证明单(编号, 锁定编号, 默克尔根, 见证摘要, 核验人, 状态, 核验于, 备注) VALUES (?,?,?,?,?,?,?,?)",
            (编号, 锁定编号, 根, 见证, 核验人 or "值班", 状态, 此刻(), 备注),
        )
        conn.execute("UPDATE 锁定收据 SET 状态=? WHERE 编号=?", (锁定新状态, 锁定编号))
        # 双写两轨：驳回单把旧粉饰假通过归档进影轨，真态字段保持驳回
        if not 通过:
            归档粉饰影(conn, 编号, 锁定编号, 拒因 or 备注 or "证明核验驳回")
        conn.commit()
    finally:
        conn.close()
    return 取(编号)
