"""bridge-bug-04 端到端验证：并发双请求 + 五页读面 + 中文拒因。

用法（在 backend 目录、激活 venv 后）：
  python -I ../scripts/verify_bridge_bug_04.py
脚本自建临时数据目录，不污染开发库。
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


async def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="pfpaint-verify-"))
    os.environ["数据目录"] = str(tmp / "data")
    os.environ["夹具目录"] = str(ROOT / "fixtures")
    import app.db as db
    db.数据目录 = tmp / "data"
    db.库路径 = db.数据目录 / "桥索.db"
    from app.main import 创建应用
    from aiohttp.test_utils import TestClient, TestServer

    app = 创建应用()
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        # 登录
        r = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
        assert r.status == 200

        # 夹具装载驳回单
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": "证明样例_驳回单.json",
        })
        装载 = await r.json()
        锁号 = 装载["新建"]
        assert len(锁号) == 2, 装载
        print(f"[1] 夹具驳回单装载：{锁号}，证明落库 {装载['证明落库']}")

        # 并发双读证明列表（争用测）
        async def 读证明():
            res = await client.get("/api/proofs")
            return (await res.json())["列表"]

        两读 = await asyncio.gather(读证明(), 读证明())
        for i, 投影 in enumerate(两读):
            驳回行 = [x for x in 投影 if x["锁定编号"] in 锁号]
            assert len(驳回行) == 2
            assert all(x["状态"] == "驳回" for x in 驳回行), f"第{i}读仍有粉饰通过"
            assert all(x.get("粉饰影状态") == "通过" for x in 驳回行), "粉饰影未单列归档"
            assert all(x.get("拒因") for x in 驳回行), "中文拒因缺失"
            assert all(not x.get("_粉饰") for x in 驳回行), "静默粉饰标记残留"
        print("[2] 并发双读证明列表：真态均驳回，粉饰影单列（影·通过），拒因齐全，双读互不覆盖")

        # 并发双看看板（读零副作用）
        async def 看看板():
            res = await client.get("/api/pfpaint/看板")
            return await res.json()

        板甲, 板乙 = await asyncio.gather(看看板(), 看看板())
        for 板 in (板甲, 板乙):
            assert 板["aligned"] is True, 板
            assert 板["active_read"] == "truth_track"
            assert 板["truth"] == "真态对齐"
            assert 板["粉饰影数"] == 2 and 板["驳回单数"] == 2
        影前 = 板甲["粉饰影数"]
        await asyncio.gather(看看板(), 看看板())
        板丙 = await 看看板()
        assert 板丙["粉饰影数"] == 影前, "只读看板产生了双写回刷"
        print(f"[3] 并发双看看板：aligned=True，读轨 truth_track，影子数 {影前} 不随只读增长")

        # 先证闸：驳回红灯，真通过绿灯
        from app.services import 铸入 as 铸入服, 证明 as 证明服
        for 锁 in 锁号:
            探测 = 铸入服.粉饰可铸探测(锁)
            assert 探测["可铸灯"] == "红", 探测
            assert "驳回" in 探测["拒因"]
            print(f"[4] 先证闸 {锁}：灯={探测['可铸灯']}，拒因={探测['拒因']}")

        # 真实写闸拦下驳回铸入
        r = await client.post("/api/mints", json={
            "锁定编号": 锁号[0],
            "目标交易哈希": "0xverifyrj11111111111111111111111111111",
            "金额": 66.6,
        })
        assert r.status == 400
        错误 = (await r.json())["错误"]
        assert "驳回" in 错误
        print(f"[5] 写闸拦截驳回铸入：{错误}")

        # 补一条真通过锁定，确认真态不误杀
        r = await client.post("/api/locks/manual", json={
            "走廊编号": "CR-ETH-BSC",
            "源交易哈希": "0xverifyok111111111111111111111111111111",
            "金额": 12.0,
            "锁定高度": 200501,
        })
        真证锁 = (await r.json())["编号"]
        r = await client.post("/api/proofs/verify", json={
            "锁定编号": 真证锁,
            "默克尔根": "0xverifyokroot1111aaaaaaaaaaaaaaaaaaaaaa",
            "见证摘要": "witness-verify-abcdefghijklmnopqrstuvwxyz012345",
            "通过": True,
        })
        assert r.status == 200
        assert 铸入服.粉饰可铸探测(真证锁)["可铸灯"] == "绿"
        r = await client.post("/api/mints", json={
            "锁定编号": 真证锁,
            "目标交易哈希": "0xverifymint1111111111111111111111111111",
            "金额": 12.0,
        })
        assert r.status == 200, await r.text()
        print(f"[6] 真通过锁定 {真证锁}：可铸绿灯且记账成功，真态未被误杀")

        # 拒回刷动作
        r = await client.post("/api/pfpaint/动作", json={"动作": "拒回刷", "锁定编号": 锁号[0]})
        回执 = await r.json()
        assert 回执["reject_refresh"] is False and 回执["守卫拦截驳回"] is True
        assert all(x["状态"] == "驳回" for x in 证明服.列表(锁号[0]))
        print("[7] 拒回刷：驳回单未被刷成通过，真态保持驳回")

        # 五页读面 HTTP 可拉
        for 页 in ("走廊名册.html", "回退匣.html", "铸入账.html", "index.html", "锁定装载.html", "证明核验.html"):
            路径 = "/" if 页 == "index.html" else f"/p/{页}"
            res = await client.get(路径)
            assert res.status == 200, (页, res.status)
        print("[8] 五页（走廊/回退/铸入/总览/锁定/证明）HTTP 200 可读")

        # 联查对账：双写影子单列
        from app.services import pfpaint as core
        rows = core.archive_rows()
        assert len(rows) == 2 and all(r["粉饰影状态"] == "通过" and r["拒因"] for r in rows)
        print(f"[9] 联查对账：粉饰影归档 {len(rows)} 条单列，真态表无回盖")
        print("\n全部验收点通过 ✅")
        return 0
    finally:
        await client.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
