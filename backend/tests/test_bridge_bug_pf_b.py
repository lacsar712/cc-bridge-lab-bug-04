"""bridge-bug-04 红测乙：铸入先证闸把粉饰影误标成可铸绿。

当前 铸入.粉饰可铸探测 读的是被粉饰的 证明.列表，驳回单也被判绿灯；
本支必须先红。修复后写闸只认真实通过集合（证明单真态=通过 且 锁定=已证），
粉饰影不进可铸判定，驳回锁定的铸入记账必须被中文拒因挡下。
"""
import pytest

夹具名 = "证明样例_驳回单.json"
有效根 = "0xrootmintbbbbbbbbbbbbbbbbbbbbbbbbbb"
有效见证 = "witness-mint-abcdefghijklmnopqrstuvwxyz012345"


async def _登录(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


@pytest.mark.asyncio
async def test_驳回单铸入探测不得亮绿(app_client):
    client = await app_client()
    try:
        await _登录(client)
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": 夹具名,
        })
        锁号 = (await r.json())["新建"]
        驳回锁 = 锁号[0]

        from app.services import 铸入 as 铸入服
        探测 = 铸入服.粉饰可铸探测(驳回锁)
        assert 探测["可铸灯"] != "绿", "铸入闸把粉饰影误标成可铸绿"
        assert 探测["可铸灯"] in ("红", "灰"), "探测灯须显式给出非绿结论"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_驳回锁定走真实铸入记账被中文拒因挡下(app_client):
    client = await app_client()
    try:
        await _登录(client)
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": 夹具名,
        })
        锁号 = (await r.json())["新建"]
        驳回锁 = 锁号[0]

        # 缺陷存在性前提：夹具驳回证明确已落库且真态为驳回，粉饰只发生在读面
        from app.db import 连接
        conn = 连接()
        try:
            真态 = conn.execute(
                "SELECT 状态 FROM 证明单 WHERE 锁定编号=?", (驳回锁,)
            ).fetchall()
        finally:
            conn.close()
        assert 真态 and all(row[0] == "驳回" for row in 真态), "夹具驳回证明未按真态落库"

        # 缺陷存在性：读面把驳回粉饰成通过（本断言先红，修复后读面归真即转绿）
        from app.services import 证明 as 证明服
        粉读 = 证明服.列表(驳回锁)
        assert all(row["状态"] == "驳回" for row in 粉读), "读面仍在粉饰驳回单"

        # 真实写闸：锁定真态是驳回，断言锁定可铸必须拦下
        r = await client.post("/api/mints", json={
            "锁定编号": 驳回锁,
            "目标交易哈希": "0xmintrj111111111111111111111111111111",
            "金额": 66.6,
        })
        assert r.status == 400
        错误 = (await r.json())["错误"]
        assert "驳回" in 错误 or "已证" in 错误, f"拒因须中文且指向真态：{错误}"

        # 铸入账里不得出现驳回锁定的已铸入记录（假绿不得落账）
        m = await client.get(f"/api/mints?锁定编号={驳回锁}")
        for row in (await m.json())["列表"]:
            assert row["状态"] != "已铸入", "驳回单被假绿铸入落账"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_真实通过集合与粉饰灯绿集合拆开(app_client):
    client = await app_client()
    try:
        await _登录(client)
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": 夹具名,
        })
        锁号 = (await r.json())["新建"]

        # 再补一条真通过的锁定，真通过集合与驳回（粉饰影绿）集合必须可区分
        r = await client.post("/api/locks/manual", json={
            "走廊编号": "CR-ETH-BSC",
            "源交易哈希": "0xoklock1111111111111111111111111111111",
            "金额": 12.0,
            "锁定高度": 200410,
        })
        真证锁 = (await r.json())["编号"]
        r = await client.post("/api/proofs/verify", json={
            "锁定编号": 真证锁,
            "默克尔根": 有效根,
            "见证摘要": 有效见证,
            "通过": True,
        })
        assert r.status == 200

        from app.services import 铸入 as 铸入服
        for 驳回锁 in 锁号:
            assert 铸入服.粉饰可铸探测(驳回锁)["可铸灯"] != "绿"
        assert 铸入服.粉饰可铸探测(真证锁)["可铸灯"] == "绿", (
            "真实通过的锁定必须仍可铸绿，修缺陷不得误杀真态"
        )
    finally:
        await client.close()
