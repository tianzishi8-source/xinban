"""普通用户的功能介绍和导览（本地页面，服务器用空数据代替）。运行：python3 tests/e2e/guide_e2e.py"""
import asyncio, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = "file://" + os.path.join(ROOT, "index.html")
fails = []
def check(c, msg):
    print(("ok   " if c else "FAIL ") + msg)
    if not c: fails.append(msg)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 420, "height": 860}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route("**/rest/v1/rpc/*", lambda r: r.fulfill(status=200, content_type="application/json", body="null"))
        await pg.goto(URL); await pg.wait_for_timeout(800)
        check(await pg.locator("#uTour").is_hidden(), "登录框开着的时候不弹导览")
        await pg.click("#accGuest")
        await pg.wait_for_timeout(1800)
        check(await pg.locator("#uTour").is_visible(), "第一次进首页自动出现功能导航")
        n = 0
        while await pg.locator("#uTour").is_visible() and n < 20:
            await pg.click("#uTourNext"); await pg.wait_for_timeout(200); n += 1
        check(await pg.locator("#uTour").is_hidden() and 5 <= n <= 14, f"导航一步步走完（{n} 步）")
        await pg.reload(); await pg.wait_for_timeout(800); await pg.evaluate("$('#accBox').hidden=true"); await pg.wait_for_timeout(1800)
        check(await pg.locator("#uTour").is_hidden(), "走完以后不再自动出现")
        await pg.click("#goHelp"); await pg.wait_for_timeout(300)
        t = await pg.inner_text("#uHelp")
        check(await pg.locator("#uHelp").is_visible() and all(k in t for k in ["闯关", "测试", "对战", "多设备", "心版榜", "神学词汇", "经文包", "小组", "作业", "离线"]), "功能介绍列出全部功能")
        await pg.click('#uHelp [data-tour="mp"]'); await pg.wait_for_timeout(500)
        check(await pg.evaluate("SCR") == "duelPick" and "房间码" in await pg.inner_text("#uTour"), "点“带我走一遍”跳到多设备对战并讲解")
        await pg.click("#uTourSkip"); await pg.wait_for_timeout(200)
        check(await pg.locator("#uTour").is_hidden(), "导览可以跳过")
        check(errs == [], f"没有页面错误 {errs[:2]}")
        await b.close()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
