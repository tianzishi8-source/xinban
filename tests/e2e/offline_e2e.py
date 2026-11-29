"""离线测试：本地起一个网站，打开一次后断网，再打开仍能用。运行：python3 tests/e2e/offline_e2e.py"""
import asyncio, os, sys, subprocess, time
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PORT = 8765; URL = f"http://localhost:{PORT}/index.html"
fails = []
def check(c, msg):
    print(("ok   " if c else "FAIL ") + msg)
    if not c: fails.append(msg)
async def main():
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
            ctx = await b.new_context(viewport={"width": 420, "height": 900}); pg = await ctx.new_page(); errs = []; await pg.add_init_script("try{localStorage.setItem('xb-utour','1')}catch(e){}")
            pg.on("pageerror", lambda e: errs.append(str(e)))
            # 已登录的用户（令牌是假的，离线时连不上服务器也不能出错）
            await pg.goto(URL); await pg.evaluate("localStorage.setItem('xb-tok',JSON.stringify('T'));localStorage.setItem('xb-name',JSON.stringify('小明'))")
            ok = await pg.evaluate("Promise.race([navigator.serviceWorker.ready.then(()=>true),new Promise(r=>setTimeout(()=>r(false),5000))])")
            check(ok, "第一次打开就装好离线缓存")
            await pg.wait_for_timeout(1500)
            await ctx.set_offline(True)
            await pg.reload(); await pg.wait_for_timeout(1500)
            check(await pg.locator("#goMem").is_visible(), "断网后重新打开，首页正常显示")
            imgs = await pg.evaluate("Promise.all([...new Set([...document.querySelectorAll('*')].map(e=>getComputedStyle(e).backgroundImage).filter(x=>x.includes('assets/')).map(x=>x.match(/url\\(\"?([^\")]+)/)[1]))].map(u=>fetch(u).then(r=>r.ok).catch(()=>false)))")
            check(len(imgs) > 0 and all(imgs), f"断网后图片也在（{len(imgs)} 张）")
            await pg.evaluate("document.querySelectorAll('#accBox,#enLoad').forEach(e=>e.hidden=true)")
            await pg.click("#goMem"); await pg.wait_for_timeout(800)
            check(await pg.evaluate("SCR") in ("map", "mem"), "断网时能进闯关")
            check(await pg.evaluate("document.querySelector('.unit,.node,[data-u]')!==null || SCR==='map'"), "关卡地图能显示")
            check(errs == [], f"没有页面错误 {errs[:2]}")
            await ctx.set_offline(False)
            wx = await b.new_context(user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 MicroMessenger/8.0.50"); wp = await wx.new_page(); await wp.add_init_script("try{localStorage.setItem('xb-utour','1')}catch(e){}")
            await wp.goto(URL); await wp.wait_for_timeout(800)
            check("在浏览器打开" in await wp.inner_text("body"), "微信里打开时提示：要离线用请在浏览器打开")
            await wp.click("#offTip button"); await wp.reload(); await wp.wait_for_timeout(800)
            check(await wp.locator("#offTip").count() == 0 or await wp.locator("#offTip").is_hidden(), "点“知道了”后不再提示")
            ip = await b.new_context(user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"); ipp = await ip.new_page(); await ipp.add_init_script("try{localStorage.setItem('xb-utour','1')}catch(e){}")
            await ipp.goto(URL); await ipp.wait_for_timeout(800)
            check("添加到主屏幕" in await ipp.inner_text("body"), "iPhone Safari 提示添加到主屏幕")
            await pg.reload(); await pg.wait_for_timeout(800)
            check(await pg.locator("#offTip").count() == 0 or await pg.locator("#offTip").is_hidden(), "电脑浏览器不提示")
            await b.close()
    finally:
        srv.terminate()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
