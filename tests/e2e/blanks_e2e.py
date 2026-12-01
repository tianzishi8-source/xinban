"""闯关的“选”和“拼”不挖同样的空：拼会避开刚选过的词，标注词不够时用经文里别的词。运行：python3 tests/e2e/blanks_e2e.py"""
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
        pg = await b.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.add_init_script("localStorage.setItem('xb-utour','1')")
        await pg.route("**/rest/v1/rpc/*", lambda r: r.fulfill(status=200, content_type="application/json", body="null"))
        await pg.goto(URL); await pg.wait_for_timeout(800)
        for ref in ["罗 6:18", "约 3:16", "创 1:1", "赛 61:1"]:
            r = await pg.evaluate("""ref=>{const v=ALL.find(x=>x.ref===ref);if(!v)return null;
              M={v,ch:tok(v.zh),ps:phrases(v.zh),used:new Set(),erased:new Set()};
              const a=pickRand(3),bb=bankBlanks(4);
              const over=bb.filter(x=>a.some(y=>x.s<y.e&&y.s<x.e)).map(x=>x.t);
              const inVerse=bb.every(x=>M.ch.slice(x.s,x.e).join("")===x.t);
              return {keys:keysOf(v).length,a:a.map(x=>x.t),b:bb.map(x=>x.t),over,inVerse}}""", ref)
            if r is None: print("skip", ref); continue
            if ref == "赛 61:1":  # 只有 9 个字，除了标注词只剩“他们”，只能部分重复
                check("他们" in r["b"] and r["inVerse"], f"{ref}（很短）：拼先用没挖过的词 {r['b']}"); continue
            check(not r["over"] and r["inVerse"] and len(r["b"]) == 4, f"{ref}：选 {r['a']}，拼 {r['b']}，不重复")
        check(errs == [], f"没有页面错误 {errs[:2]}")
        await b.close()
    print("失败", len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
