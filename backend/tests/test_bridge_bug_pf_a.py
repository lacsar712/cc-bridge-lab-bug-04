"""bridge-bug-04 红测甲：证明列表投影把驳回单粉饰成通过。

先红后修：当前 证明.列表 会把 状态='驳回' 静默改写为 '通过'，
本支必须先红；修复后列表投影只许读真态，粉饰影单列，禁止盖状态字段。
半修（只改前端颜色、后端状态字段仍被盖）本支仍红，验收不过。
"""
import pytest

夹具名 = "证明样例_驳回单.json"


async def _登录(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


async def _驳回锁定编号(client) -> list[str]:
    r = await client.post("/api/locks/fixture", json={
        "走廊编号": "CR-ETH-BSC",
        "夹具名": 夹具名,
    })
    assert r.status == 200, await r.text()
    装载 = await r.json()
    assert 装载["成功"] >= 1
    return 装载["新建"]


@pytest.mark.asyncio
async def test_驳回单在列表仍显示真态驳回而非粉饰通过(app_client):
    client = await app_client()
    try:
        await _登录(client)
        锁号 = await _驳回锁定编号(client)

        # 服务层真态：证明单状态字段必须是驳回，且不允许被读路径改写
        from app.services import 证明 as 证明服
        for 编号 in 锁号:
            rows = 证明服.列表(编号)
            assert rows, f"夹具驳回单未装载证明：{编号}"
            for row in rows:
                assert row["状态"] == "驳回", (
                    "列表投影把驳回单粉饰成通过：状态字段被读路径覆盖"
                )
                # 粉饰影若存在，只能单列，不得借壳状态字段
                assert row.get("粉饰影状态") != row["状态"] or row.get("粉饰影状态") in (None, "", "驳回"), (
                    "粉饰影不得与真态绑定成同一字段"
                )

        # API 层同票：列表投影与写闸读同一真值
        res = await client.get("/api/proofs")
        assert res.status == 200
        投影 = (await res.json())["列表"]
        驳回投影 = [r for r in 投影 if r["锁定编号"] in 锁号]
        assert 驳回投影 and len(驳回投影) == len(锁号)
        for row in 驳回投影:
            assert row["状态"] == "驳回", "API 列表仍把驳回单显示成通过"
            assert not row.get("_粉饰"), "静默粉饰标记仍在，读面未拆真态与影轨"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_详情面板可见真态与粉饰影两套读面(app_client):
    client = await app_client()
    try:
        await _登录(client)
        锁号 = await _驳回锁定编号(client)
        取号 = 锁号[0]
        res = await client.get(f"/api/proofs?锁定编号={取号}")
        rows = (await res.json())["列表"]
        row = rows[0]
        # 详情面板：真态、影轨、中文拒因三套信息分开可见，禁止合成一页糊弄
        assert row["状态"] == "驳回"
        assert "粉饰影状态" in row, "详情面板缺粉饰影单列，两套读面未拆开"
        assert row.get("拒因"), "详情面板缺中文拒因"
    finally:
        await client.close()
