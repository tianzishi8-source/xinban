"""多设备对战测试：本地数据库（PGlite，跑真正的 duel_* 函数），一个浏览器里开几台模拟设备。不碰线上。
运行：python3 tests/e2e/mp_e2e.py"""
import asyncio, json, os, subprocess, sys, urllib.request
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = "file://" + os.path.join(ROOT, "index.html"); PORT = 8790; API = f"http://127.0.0.1:{PORT}"
fails = []
def check(c, msg):
    print(("ok   " if c else "FAIL ") + msg)
    if not c: fails.append(msg)
def answer(code): return json.loads(urllib.request.urlopen(f"{API}/__ans?code={code}").read())
async def device(b, errs, tag):
    ctx = await b.new_context(viewport={"width": 420, "height": 860}); await ctx.add_init_script("try{localStorage.setItem('xb-utour','1')}catch(e){}"); pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(f"{tag}: {e}"))
    async def fwd(route):
        r = await route.fetch(url=API + "/rest/v1/rpc/" + route.request.url.rsplit("/", 1)[-1]); await route.fulfill(response=r)
    await pg.route("**/rest/v1/rpc/*", fwd)
    await pg.goto(URL); await pg.wait_for_timeout(600)
    await pg.evaluate("document.querySelectorAll('#accBox').forEach(e=>e.hidden=true)")
    await pg.click("#goDuel"); await pg.wait_for_timeout(300)
    return pg
async def join(pg, code, name):
    await pg.click("#mpJoinBtn"); await pg.fill("#mpCode", code); await pg.fill("#mpName", name); await pg.click("#mpGo")
async def qa(pg, n=None):
    if n: await pg.wait_for_function(f"MPS&&MPS.qno==={n}&&MPK==='q{n}'", timeout=15000)
    await pg.wait_for_selector("#mpQA:not([hidden])", timeout=15000)
async def main():
    srv = subprocess.Popen(["node", "supabase/tests/duel_server.mjs", str(PORT)], cwd=ROOT, stdout=subprocess.PIPE, text=True)
    srv.stdout.readline()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"]); errs = []
            host = await device(b, errs, "房主")
            await host.click("#mpNew"); await host.select_option("#mpTarget", "5"); await host.fill("#mpName", "主持"); await host.click("#mpGo")
            await host.wait_for_selector(".mpcode"); code = (await host.inner_text(".mpcode")).strip()
            check(len(code) == 4 and code.isdigit(), f"开房间出现 4 位房间码 {code}")
            p1 = await device(b, errs, "小明"); await join(p1, code, "小明")
            p2 = await device(b, errs, "小红"); await join(p2, code, "小红")
            await p1.wait_for_selector(".mpcode"); await host.wait_for_timeout(1200)
            t = await host.inner_text("#mpBox")
            check("主持" in t and "小明" in t and "小红" in t, "等候室里看到所有人")
            check(await host.locator("#mpStart").is_enabled() and await p1.locator("#mpStart").count() == 0, "只有房主有“开始”按钮")
            if os.environ.get("SHOT"): await host.screenshot(path="/tmp/mp_wait.png")
            await host.click("#mpStart")
            await asyncio.gather(qa(host), qa(p1), qa(p2))
            texts = [await d.inner_text(".qtext") for d in (host, p1, p2)]
            check(len(set(texts)) == 1 and texts[0], "三台设备看到同一道题")
            if os.environ.get("SHOT"): await p1.screenshot(path="/tmp/mp_q.png")
            a = answer(code)
            await p1.click(f'.mpopts .opt[data-v="{a}"]'); await p1.wait_for_timeout(400)
            check("答对了" in await p1.inner_text("#mpFb"), "小明先答对")
            await p2.click(f'.mpopts .opt[data-v="{a}"]'); await p2.wait_for_timeout(500)
            check("答对了！" not in await p2.inner_text("#mpFb") or "小明" in await p2.inner_text("#mpFb"), "小红后答对不算分")
            await host.wait_for_timeout(1000)
            check("小明 答对了" in await host.inner_text("#mpFb") and (await host.inner_text("#mpB")) == "1", "房主那边显示小明答对、橙营 1 分")
            # 下一题自动出现
            await asyncio.gather(qa(p1, 2), qa(p2, 2))
            # 答错只锁自己
            a = answer(code); wrong = [v for v in await p2.locator(".mpopts .opt").evaluate_all("e=>e.map(x=>x.dataset.v)") if v != a][0]
            await p2.click(f'.mpopts .opt[data-v="{wrong}"]'); await p2.wait_for_timeout(400)
            check("答错了" in await p2.inner_text("#mpFb"), "答错有提示，这题不能再答")
            # 掉线重连
            await p2.reload(); await p2.wait_for_timeout(1500)
            check(await p2.locator("#mp").is_visible(), "刷新后自动回到房间")
            await p1.click(f'.mpopts .opt[data-v="{a}"]')
            # 小明再答对 3 题 → 橙营 5 分获胜
            for n in (3, 4, 5):
                await qa(p1, n)
                await p1.click(f'.mpopts .opt[data-v="{answer(code)}"]')
            await host.wait_for_function("MPS&&MPS.status==='end'", timeout=8000); await p2.wait_for_timeout(1500)
            check("橙营得胜" in await host.inner_text("#mpBox") and "橙营得胜" in await p2.inner_text("#mpBox"), "先到 5 分，所有设备显示橙营得胜")
            if os.environ.get("SHOT"): await p2.screenshot(path="/tmp/mp_end.png")
            check("答对 5" in await host.inner_text(".mprank"), "结束页列出每人答对几题")
            # 大屏模式：房主不答题
            scr = await device(b, errs, "大屏")
            await scr.click("#mpNew"); await scr.check('input[name="mpMode"][value="screen"]'); await scr.click("#mpGo")
            await scr.wait_for_selector(".mpcode"); c2 = (await scr.inner_text(".mpcode")).strip()
            for d, n in ((p1, "甲"), (p2, "乙")):
                await d.click("#mpLeave") if await d.locator("#mpLeave").count() else None
                await d.wait_for_timeout(200); await join(d, c2, n)
            await scr.wait_for_timeout(1500); await scr.click("#mpStart"); await qa(scr)
            if os.environ.get("SHOT"): await scr.set_viewport_size({"width":1280,"height":760}); await scr.screenshot(path="/tmp/mp_big.png")
            check(await scr.locator(".mpbig").count() == 1 and await scr.locator(".mpopts.view").count() == 1, "大屏模式只显示题目，不能点")
            check(errs == [], f"没有页面错误 {errs[:3]}")
            await b.close()
    finally:
        srv.terminate()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
