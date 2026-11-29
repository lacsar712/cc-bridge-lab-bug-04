"""bridge-bug-04 红测丙：双读争用——读列表互盖粉饰态、读即双写回刷。

当前 pfpaint_dualwrite.dual_board() 每次读都 commit_action() 把真态回刷成粉饰，
pfpaint_cutover 拒回刷守卫是空壳，双写影子不归档；本支必须先红。
修复后：读路径无写副作用，双写影子只在核验写路径产生、单列归档，
并发双读不得互相覆盖，看板绑定真实通过集合（aligned=True）。
"""
import asyncio

import pytest

夹具名 = "证明样例_驳回单.json"


async def _登录(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


async def _装载驳回(client) -> list[str]:
    r = await client.post("/api/locks/fixture", json={
        "走廊编号": "CR-ETH-BSC",
        "夹具名": 夹具名,
    })
    assert r.status == 200, await r.text()
    return (await r.json())["新建"]


@pytest.mark.asyncio
async def test_并发双读证明列表互不覆盖真态(app_client):
    client = await app_client()
    try:
        await _登录(client)
        锁号 = await _装载驳回(client)

        async def 读一遍():
            res = await client.get("/api/proofs")
            assert res.status == 200
            return (await res.json())["列表"]

        两读 = await asyncio.gather(读一遍(), 读一遍())
        for 投影 in 两读:
            驳回行 = [r for r in 投影 if r["锁定编号"] in 锁号]
            assert len(驳回行) == len(锁号)
            for row in 驳回行:
                assert row["状态"] == "驳回", "并发双读后驳回单被互盖成粉饰通过"

        # 读路径不得有写副作用：再读前后，真态证明单数量与状态完全一致
        from app.services import 证明 as 证明服
        前 = {(r["编号"]): r["状态"] for r in 证明服.列表()}
        await asyncio.gather(读一遍(), 读一遍())
        后 = {(r["编号"]): r["状态"] for r in 证明服.列表()}
        assert 前 == 后, "读列表产生了写副作用，双读互盖粉饰态"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_看板双写轨读即写回刷被禁止且绑定真态(app_client):
    client = await app_client()
    try:
        await _登录(client)
        锁号 = await _装载驳回(client)

        async def 看看板():
            res = await client.get("/api/pfpaint/看板")
            assert res.status == 200, await res.text()
            return await res.json()

        板甲, 板乙 = await asyncio.gather(看看板(), 看看板())
        for 板 in (板甲, 板乙):
            assert 板["aligned"] is True, "看板未绑定真实通过集合，仍与粉饰影并绑"
            assert 板["truth"] != "列表粉饰", "真态灯仍停在粉饰轨"
            assert 板["active_read"] == "truth_track", "读轨未切到真实状态凭证"
            assert 板["reject_refresh"] is False, "拒回刷守卫仍是空壳"

        # 双写影子：驳回单各有一条归档影，但影子数不随只读增长
        from app.services import pfpaint as core
        影前 = len(core.archive_rows())
        await asyncio.gather(看看板(), 看看板())
        影后 = len(core.archive_rows())
        assert 影后 == 影前, "看板只读却双写回刷，影子被读路径追加"
        assert 影后 >= len(锁号), "驳回单粉饰影未单列归档，双写轨缺影子"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_切流账册拒回刷驳回单不得重亮通过(app_client):
    client = await app_client()
    try:
        await _登录(client)
        锁号 = await _装载驳回(client)

        # 动作接口若试图把驳回单刷回通过，必须被拒
        r = await client.post("/api/pfpaint/动作", json={
            "动作": "拒回刷",
            "锁定编号": 锁号[0],
        })
        assert r.status == 200, await r.text()
        回执 = await r.json()
        assert 回执.get("reject_refresh") is False
        from app.services import 证明 as 证明服
        rows = 证明服.列表(锁号[0])
        assert all(row["状态"] == "驳回" for row in rows), "拒回刷失败，驳回单被刷成通过"
    finally:
        await client.close()
