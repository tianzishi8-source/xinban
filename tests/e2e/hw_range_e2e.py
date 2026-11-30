"""过关作业“指定第几关到第几关”：这几关以前过了也算，完成就不锁；只认指定的关卡；自动上报给带领者。运行：python3 tests/e2e/hw_range_e2e.py"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = "file://" + os.path.join(ROOT, "index.html")
fails = []
def check(c, msg):
    print(("ok   " if c else "FAIL ") + msg)
    if not c: fails.append(msg)
HW = {"group_id": 4, "group": "G9", "sched": "today", "start_day": "2026-11-30", "end_day": "2026-11-30", "days_left": 0, "mins": None, "mins_pack": None, "mins_mode": "both", "mins_done": 0, "lv_pack": "福音的定义", "lv_count": 10, "first_since": []}
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page(); errs = []; reps = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('xb-utour','1')")
        async def route(r):
            fn = r.request.url.rsplit("/", 1)[-1]
            if fn == "user_hw_report": reps.append(json.loads(r.request.post_data))
            await r.fulfill(status=200, content_type="application/json", body="null")
        await pg.route("**/rest/v1/rpc/*", route)
        await pg.goto(URL); await pg.wait_for_timeout(800)
        setup = """(m)=>{ACC.tok='T';for(let i=1;i<=10;i++)MEM['福音的定义 L'+i]=3;TD.hw=[Object.assign(%s,m)];$('#accBox').hidden=true;show('home');drawHwBar();const h=hwState();return {ok:h.ok,done:h.done,target:h.target}}""" % json.dumps(HW, ensure_ascii=False)
        r = await pg.evaluate(setup, {"lv_mode": "new"})
        check(r["ok"] is False and r["done"] == 0 and r["target"] == 10, f"只算新过的：周末过的 10 关不算（{r}）")
        r = await pg.evaluate(setup, {"lv_mode": "range", "lv_from": 11, "lv_to": 20})
        check(r["ok"] is False and r["done"] == 0 and r["target"] == 10, f"指定第 11–20 关：过的是 1–10 关，不算（{r}）")
        r = await pg.evaluate(setup, {"lv_mode": "range", "lv_from": 1, "lv_to": 10})
        check(r["ok"] is True and r["done"] == 10 and r["target"] == 10, f"指定第 1–10 关：周末已过，算完成（{r}）")
        check(await pg.evaluate("hwStates().every(h=>h.ok)"), "完成后其他功能不锁")
        await pg.wait_for_timeout(500)
        check(any(x["p_pack"] == "福音的定义" and x["p_new"] == 10 and x["p_target"] == 10 for x in reps), f"打开就自动上报给带领者 {reps[-1:] }")
        check("10/10" in await pg.inner_text("#hwBar") and "1–10" in await pg.inner_text("#hwBar"), "首页作业条显示第 1–10 关 10/10")
        check(errs == [], f"没有页面错误 {errs[:2]}")
        await b.close()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
