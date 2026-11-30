"""界面语言 CN/EN：右上角单独切换，和经文版本互不影响；游戏页和带领者后台共用设置。运行：python3 tests/e2e/i18n_e2e.py"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import leader_e2e as L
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
        await pg.add_init_script("localStorage.setItem('xb-utour','1');localStorage.setItem('xb-guest','true')")
        await pg.route("**/rest/v1/rpc/*", lambda r: r.fulfill(status=200, content_type="application/json", body="null"))
        await pg.route("**/functions/v1/esv", lambda r: r.fulfill(status=200, content_type="application/json", body='{"texts":{}}'))
        await pg.goto(URL); await pg.wait_for_timeout(800)
        check("闯关" in await pg.inner_text("#goMem") and await pg.get_attribute('#uiSw [data-u="zh"]', "aria-pressed") == "true", "默认中文界面，右上角 CN 选中")
        await pg.click('#langSw [data-l="en"]'); await pg.wait_for_timeout(800)
        check("闯关" in await pg.inner_text("#goMem"), "选 ESV 经文，界面仍是中文")
        await pg.click('#uiSw [data-u="en"]'); await pg.wait_for_timeout(500)
        check("Levels" in await pg.inner_text("#goMem") and await pg.evaluate("document.documentElement.lang") == "en", "点 EN 界面变英文")
        check(await pg.inner_text("#uiSw") == "CN\nEN" or await pg.inner_text("#uiSw") == "CNEN", "CN / EN 两个按钮都显示")
        await pg.click('#langSw [data-l="zh"]'); await pg.wait_for_timeout(800)
        check("Levels" in await pg.inner_text("#goMem") and await pg.evaluate("LANG") == "zh", "英文界面也能选和合本，界面不变")
        await pg.click("#goDuel"); await pg.wait_for_timeout(400)
        check("Quiz battle" in await pg.inner_text("#duelPick"), "对战页是英文")
        await pg.evaluate("show('home')"); await pg.reload(); await pg.wait_for_timeout(1200)
        check("Levels" in await pg.inner_text("#goMem"), "刷新后界面仍是英文")
        await pg.click('#uiSw [data-u="zh"]'); await pg.wait_for_timeout(600)
        check("闯关" in await pg.inner_text("#goMem") and "Levels" not in await pg.inner_text("#goMem"), "点 CN 还原中文")
        check(errs == [], f"游戏页没有页面错误 {errs[:2]}")
        await b.close()
        # 带领者后台
        b, pg, calls, errs = await L.run(p, admin=True)
        check(await pg.inner_text("#vHw") == "作业检查" and await pg.get_attribute('#uiSw [data-u="zh"]', "aria-pressed") == "true", "后台默认中文，CN / EN 切换里 CN 选中")
        await pg.click('#uiSw [data-u="en"]'); await pg.wait_for_timeout(500)
        check(await pg.inner_text("#vHw") == "Homework check" and await pg.get_attribute('#uiSw [data-u="en"]', "aria-pressed") == "true", "后台点 EN 变英文")
        check(await pg.evaluate("localStorage.getItem('xb-ui')") == '"en"' and await pg.evaluate("localStorage.getItem('xb-lang')") in (None, '"zh"'), "后台和游戏共用界面语言，不改经文版本")
        await pg.click("#vStats"); await pg.wait_for_timeout(500)
        check("分钟" not in await pg.inner_text("#statsView"), "学习情况里的分钟数也是英文")
        await pg.click('#uiSw [data-u="zh"]'); await pg.wait_for_timeout(500)
        check(await pg.inner_text("#vHw") == "作业检查", "后台点 CN 切回中文")
        check(errs == [], f"后台没有页面错误 {errs[:2]}")
        await b.close()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
