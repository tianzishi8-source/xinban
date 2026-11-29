"""练习计时上报测试：本地 index.html，服务器用假数据（不碰线上）。运行：python3 tests/e2e/beat_e2e.py"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = "file://" + os.path.join(ROOT, "index.html")
fails = []
def check(c, msg):
    print(("ok   " if c else "FAIL ") + msg)
    if not c: fails.append(msg)
HIDE = """()=>{Object.defineProperty(document,'visibilityState',{get:()=>'hidden',configurable:true});document.dispatchEvent(new Event('visibilitychange'))}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = await b.new_page(); beats = []; await pg.add_init_script("try{localStorage.setItem('xb-utour','1')}catch(e){}")
        async def route(r):
            fn = r.request.url.rsplit("/", 1)[-1]
            if fn == "user_heartbeat": beats.append(json.loads(r.request.post_data))
            await r.fulfill(status=200, content_type="application/json", body="null")
        await pg.route("**/rest/v1/rpc/**", route)
        await pg.goto(URL); await pg.wait_for_timeout(800)
        # 1. 积压很多：离开页面只发上限内的部分，剩下的留着，不丢
        await pg.evaluate("""()=>{ACC.tok='T';Q.sec=500;Q.a={'map\\t约翰福音':400,'test\\t约翰福音':50};actSec=5;saveQ()}""")
        await pg.evaluate(HIDE); await pg.wait_for_timeout(300)
        q = await pg.evaluate("()=>JSON.parse(localStorage.getItem('xb-q'))")
        check(len(beats) == 1 and all(a["s"] <= 120 for a in beats[0]["p_acts"]), "离开页面：发一次，每项不超过 120 秒")
        check(q["a"].get("map\t约翰福音") == 280, f"超出上限的 280 秒留在本地（实际 {q['a']}）")
        check(q["sec"] == 505 - beats[0]["p_seconds"] if beats else False, f"总时长扣掉已发的（实际 {q['sec']}）")
        # 2. 正在上报时离开页面：不重复发
        beats.clear()
        await pg.evaluate("""()=>{Object.defineProperty(document,'visibilityState',{get:()=>'visible',configurable:true});flushQ.busy=true;actSec=3}""")
        await pg.evaluate(HIDE); await pg.wait_for_timeout(300)
        check(beats == [], "正在上报时离开页面不再另发一次")
        await pg.evaluate("()=>{flushQ.busy=false}")
        # 3. 英文界面也按中文经文包名记时间
        k = await pg.evaluate("""()=>{LANG='en';setPack({kind:'text',key:'主祷文'});SCR='mem';const a=curAct();LANG='zh';return a}""")
        check(k == "map\t主祷文", f"英文界面记的是中文包名（实际 {k!r}）")
        await b.close()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
