"""带领者后台测试：本地 leader.html，服务器用假数据代替（不碰线上数据）。
每个被调用的函数名和参数名都和迁移文件里的真实签名核对。运行：python3 tests/e2e/leader_e2e.py"""
import asyncio, json, os, re, sys
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
URL = "file://" + os.path.join(ROOT, "leader.html")
import glob
SQL = "".join(open(f, encoding="utf-8").read() for f in sorted(glob.glob(os.path.join(ROOT, "supabase/migrations_2026-11-2[89]*.sql")) + glob.glob(os.path.join(ROOT, "supabase/migrations_2026-11-3*.sql")) + glob.glob(os.path.join(ROOT, "supabase/migrations_2026-12-*.sql"))))
SIGS = {m[1]: set(re.findall(r"(p_\w+)", m[2])) for m in re.finditer(r"create (?:or replace )?function public\.(\w+)\((.*?)\)\s*(?:returns|\n)", SQL, re.S)}
fails = []
def check(c, msg):
    print(("ok   " if c else "FAIL ") + msg)
    if not c: fails.append(msg)

def fixtures(admin, leader=True, bad_login=False):
    me = {"id": 9, "username": "zzlead", "name": "带领者甲", "is_leader": leader, "is_admin": admin, "pw_is_initial": False, "show_on_board": True, "email": None}
    G = [{"id": 1, "name": "G7", "prefix": "km", "invite_code": "ABCDEF", "hw": None, "members": 2, "leader_id": 9, "leader_name": "带领者甲", "created_at": "2026-11-01"}]
    acc = [{"id": 11, "name": "甲", "username": "km01", "password": "123456", "last_seen": None, "is_leader": False},
           {"id": 12, "name": "乙", "username": "km02", "password": "", "last_seen": None, "is_leader": False}]
    ov = [{"id": 11, "name": "甲", "username": "km01", "today_sec": 60, "week_sec": 60, "total_sec": 60, "passed": 1, "stars": 3, "adv": 0, "tests": 1, "best_score": 100, "last_score": 100, "last_seen": None}]
    return {
        "user_login": {"error": "BAD_LOGIN"} if bad_login else {"token": "T", "me": me},
        "leader_me": me if (leader or admin) else {"__error": "NOT_LEADER"},
        "leader_groups": G, "leader_accounts": acc, "leader_overview": ov, "leader_day": [], "leader_hw_day": [], "leader_writings": [],
        "leader_regen_code": "GHJKLM", "leader_clear_homework": None,
        "leader_set_homework": {"group_id": 1, "mins": 20, "mins_pack": None, "mins_mode": "test", "lv_pack": None, "lv_count": None, "sched": "until", "start_day": "2026-11-29", "end_day": "2026-12-06"}, "leader_reset_password": "654321", "leader_rename_user": None, "leader_remove_member": None,
        "leader_add_users": [{"name": "km03", "username": "km03", "password": "111111"}, {"name": "km04", "username": "km04", "password": "222222"}, {"name": "km05", "username": "km05", "password": "333333"}],
        "leader_user_summary": {"id": 11, "name": "甲", "username": "km01", "last_seen": None, "today_sec": 0, "week_sec": 60, "total_sec": 60, "passed": 1, "stars": 3, "adv": 0, "tests": 1, "best_score": 100, "last_score": 100},
        "leader_user_detail": {"today": "2026-11-28", "usage": [], "tests": [], "progress": []}, "leader_user_days": [],
        "admin_users": [{"id": 9, "username": "zzlead", "name": "带领者甲", "email": None, "is_leader": True, "is_admin": True, "show_on_board": True, "last_seen": None, "groups": None, "stars": 0},
                        {"id": 11, "username": "km01", "name": "甲", "email": None, "is_leader": False, "is_admin": False, "show_on_board": True, "last_seen": None, "groups": "G7", "stars": 3}],
        "admin_set_leader": None, "admin_add_member": None, "admin_transfer_group": None,
    }

async def run(p, admin, leader=True, bad_login=False, key=None, tour=False):
    calls = []
    b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = await (await b.new_context(viewport={"width": 1100, "height": 900})).new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
    F = fixtures(admin, leader, bad_login)
    async def handle(route):
        fn = route.request.url.rsplit("/", 1)[-1]; body = json.loads(route.request.post_data or "{}"); calls.append((fn, body))
        v = F.get(fn, None)
        if isinstance(v, dict) and "__error" in v:
            await route.fulfill(status=400, content_type="application/json", body=json.dumps({"message": v["__error"]})); return
        await route.fulfill(status=200, content_type="application/json", body=json.dumps(v))
    await pg.route("**/rest/v1/rpc/*", handle)
    if not tour: await pg.add_init_script("try{localStorage.setItem('xb-leader-tour','1')}catch(e){}")
    await pg.goto(URL + (f"#k={key}" if key else "")); await pg.wait_for_timeout(800)
    if key: await pg.wait_for_timeout(800); return b, pg, calls, errs
    await pg.fill("#user", "zzlead"); await pg.fill("#pass", "123456"); await pg.click("#authGo"); await pg.wait_for_timeout(1200)
    return b, pg, calls, errs

async def main():
    async with async_playwright() as p:
        # 普通用户进不来
        b, pg, calls, errs = await run(p, admin=False, leader=False)
        check("你还不是带领者" in await pg.inner_text("#authMsg"), "普通用户登录时提示“你还不是带领者”")
        check(await pg.locator("#app").is_hidden(), "普通用户看不到后台")
        await b.close()
        # 带领者
        b, pg, calls, errs = await run(p, admin=False)
        check(await pg.locator("#app").is_visible(), "带领者能进入后台")
        check("ABCDEF" in await pg.inner_text("#codeBox"), "显示小组邀请码")
        check(await pg.locator("#gList .gbtn").all_inner_texts() == ["G7\n2 人"], f"左栏列出我带领的小组 {await pg.locator('#gList .gbtn').all_inner_texts()}")
        check((await pg.inner_text("#gName")) == "G7 · 2 人", "右侧标题显示小组名和人数")
        check(await pg.locator("#goalMin").count() == 0 and "没有作业" in await pg.inner_text("#hwDesc"), "作业检查不再有“每天至少 15 分钟”，没作业时写明")
        await pg.click("#vSet"); await pg.wait_for_timeout(300)
        check(await pg.locator("#setView #hwForm").is_visible() and await pg.locator("#hwView").is_hidden(), "作业设置有自己的页签")
        check("现在没有作业" in await pg.inner_text("#hwNow") and await pg.locator("#hwClear").is_hidden(), "默认没有作业")
        await pg.click("#hwForm button[type=submit]"); await pg.wait_for_timeout(200)
        check("至少勾选一项" in await pg.inner_text("#hwMsg"), "什么要求都没选时提示")
        await pg.fill("#hwMin", "20"); await pg.select_option("#hwMinMode", "test"); await pg.fill("#hwEnd", "2026-12-06")
        opts = await pg.evaluate("[...document.querySelectorAll('#hwList option')].map(o=>o.value)")
        check(all(k in opts for k in ["主祷文", "使徒信经", "福音的定义"]), "作业经文包列表里有祷文、信经和福音的定义")
        await pg.fill("#hwMinPack", "约汉福音"); await pg.click("#hwForm button[type=submit]"); await pg.wait_for_timeout(200)
        check("从列表里选" in await pg.inner_text("#hwMsg") and not any(c[0] == "leader_set_homework" for c in calls), "经文包打错字时不保存，提示从列表里选")
        await pg.fill("#hwMinPack", "")
        await pg.click("#hwForm button[type=submit]"); await pg.wait_for_timeout(500)
        sh = [c for c in calls if c[0] == "leader_set_homework"]
        check(bool(sh) and sh[-1][1] == {"p_token": "T", "p_group": 1, "p_mins": 20, "p_mins_pack": None, "p_mins_mode": "test", "p_lv_pack": None, "p_lv_count": None, "p_sched": "until", "p_end_day": "2026-12-06", "p_lv_mode": "new", "p_lv_from": None, "p_lv_to": None},
              f"布置作业：只算测验 20 分钟，不限经文包，截止 12/6 {sh[-1][1] if sh else None}")
        check("截止到 2026-12-06" in await pg.inner_text("#hwNow") and await pg.locator("#hwClear").is_visible(), "保存后显示现在的作业")
        await pg.fill("#hwLvPack", "福音的定义"); await pg.select_option("#hwLvMode", "range")
        check(await pg.locator("#hwLvRangeRow").is_visible() and await pg.locator("#hwLvNewRow").is_hidden(), "选“指定第几关到第几关”时显示起止关卡")
        await pg.fill("#hwLvFrom", "1"); await pg.fill("#hwLvTo", "10"); await pg.click("#hwUseMin")
        await pg.click("#hwForm button[type=submit]"); await pg.wait_for_timeout(500)
        sh = [c for c in calls if c[0] == "leader_set_homework"]
        a1 = sh[-1][1]
        check(a1.get("p_lv_mode") == "range" and a1.get("p_lv_from") == 1 and a1.get("p_lv_to") == 10 and a1.get("p_lv_count") is None and a1.get("p_lv_pack") == "福音的定义" and a1.get("p_mins") is None, f"布置“福音的定义第 1–10 关” {a1}")
        await pg.select_option("#hwLvMode", "range"); await pg.fill("#hwLvPack", "福音的定义"); await pg.fill("#hwLvFrom", "8"); await pg.fill("#hwLvTo", "3"); n0 = len(calls)
        await pg.click("#hwForm button[type=submit]"); await pg.wait_for_timeout(300)
        check(len([c for c in calls[n0:] if c[0] == "leader_set_homework"]) == 0 and "第几关到第几关" in await pg.inner_text("#hwMsg"), "起止关卡填反了不保存")
        await pg.select_option("#hwLvMode", "new"); await pg.click("#hwUseLv")
        await pg.click("#hwClear"); await pg.wait_for_timeout(400)
        check(any(c[0] == "leader_clear_homework" and c[1] == {"p_token": "T", "p_group": 1} for c in calls) and "现在没有作业" in await pg.inner_text("#hwNow"), "可以取消作业")
        await pg.click("#vHw"); await pg.wait_for_timeout(300)
        await pg.click("#regenCode"); await pg.wait_for_timeout(500)
        check("GHJKLM" in await pg.inner_text("#codeBox"), "重新生成后显示新邀请码")
        check(await pg.locator("#vUsers").is_hidden(), "带领者看不到“全部用户”")
        await pg.click("#vAcct"); await pg.wait_for_timeout(600)
        check(await pg.locator("#acctView .tip").count() >= 2, "账号页有登录名、显示名的虚线框提示")
        await pg.fill("#addCount", "3"); await pg.click("#addGo"); await pg.wait_for_timeout(600)
        add = [c for c in calls if c[0] == "leader_add_users"]
        check(bool(add) and add[-1][1].get("p_count") == 3 and add[-1][1].get("p_group") == 1, "按人数批量建账号（p_count=3）")
        check("111111" in await pg.inner_text("#newAccts"), "批量建账号后显示新账号和初始密码")
        await pg.click('#acctTbl tr[data-id="11"] [data-op="pw"]'); await pg.wait_for_timeout(600)
        check("654321" in await pg.inner_text("#acctTbl"), "重置密码后显示新密码")
        txt = await pg.inner_text("body")
        bad = [w for w in ["老师", "班级", "学生"] if w in txt]
        check(not bad, f"页面上不再出现旧叫法 {bad}")
        check(errs == [], f"页面没有报错 {errs[:2]}")
        all_calls = calls; await b.close()
        # 主账号
        b, pg, calls, errs = await run(p, admin=True)
        check(await pg.locator("#vUsers").is_visible(), "主账号看得到“全部用户”")
        await pg.click("#vUsers"); await pg.wait_for_timeout(600)
        check("km01" in await pg.inner_text("#usersTbl"), "“全部用户”列出用户")
        sel = '#usersTbl tr[data-id="11"] select[data-g]'
        check(await pg.locator(sel).input_value() == "" and await pg.locator(sel + ' option[value="1"]').is_disabled(), "小组下拉默认“选小组…”，已在的组不能选")
        await pg.click('#usersTbl tr[data-id="11"] button[data-op="add"]'); await pg.wait_for_timeout(200)
        check(not any(c[0] == "admin_add_member" for c in calls) and "先选" in await pg.inner_text("#appMsg"), "没选小组点“加进小组”只提示")
        await pg.fill("#uq", "km"); await pg.press("#uq", "Enter"); await pg.wait_for_timeout(500)
        check(any(c[0] == "admin_users" and c[1].get("p_q") == "km" for c in calls), "可以搜索用户")
        check(await pg.locator("#gHead").is_hidden(), "“全部用户”页不显示小组标题")
        await pg.click('#usersTbl tr[data-id="9"] td:first-child'); await pg.wait_for_timeout(800)
        check(any(c[0] == "leader_user_summary" and c[1].get("p_user") == 9 for c in calls) and await pg.locator("#detail").is_visible(), "“全部用户”里点一行打开这个人的详细记录")
        await pg.click('#usersTbl tr[data-id="11"] [data-op="lead"]'); await pg.wait_for_timeout(500)
        check(any(c[0] == "admin_set_leader" and c[1] == {"p_token": "T", "p_user": 11, "p_on": True} for c in calls), "可以指定带领者")
        check(errs == [], f"主账号页面没有报错 {errs[:2]}")
        # 把当前小组交给带领者（km01 不是带领者，所以用 fixture 里把他改成带领者再画一次）
        await pg.evaluate("USERS[1].is_leader=true;USERS[1].groups=null;drawUsers()")
        await pg.select_option('#usersTbl tr[data-id="11"] select[data-g]', "1"); await pg.click('#usersTbl tr[data-id="11"] [data-op="give"]'); await pg.wait_for_timeout(500)
        check(any(c[0] == "admin_transfer_group" and c[1].get("p_group") == 1 and c[1].get("p_leader") == 11 for c in calls), "主账号可以把小组交给带领者")
        all_calls += calls; await b.close()
        # 登录失败用 {error} 返回时也能提示
        b, pg, calls, errs = await run(p, admin=False, bad_login=True)
        check("登录名或密码不对" in await pg.inner_text("#authMsg"), "登录名或密码不对时有提示")
        await b.close()
        # 专属链接（没有登录凭证）：主账号也看不到“全部用户”，不会被踢出
        b, pg, calls, errs = await run(p, admin=True, key="k" * 24)
        check(await pg.locator("#app").is_visible() and await pg.locator("#vUsers").is_hidden(), "专属链接打开时不显示“全部用户”")
        await b.close()
        # 使用说明：第一次进来有导览；功能介绍按钮；每个功能旁的说明
        b, pg, calls, errs = await run(p, admin=False, tour=True)
        check(await pg.locator("#tour").is_visible() and "小组" in await pg.inner_text("#tour"), "第一次进来自动出现导览")
        n = 0
        while await pg.locator("#tour").is_visible() and n < 15:
            await pg.click("#tourNext"); await pg.wait_for_timeout(250); n += 1
        check(await pg.locator("#tour").is_hidden() and 3 <= n <= 12, f"导览一步步走完（{n} 步）")
        await pg.reload(); await pg.wait_for_timeout(1500)
        check(await pg.locator("#tour").is_hidden(), "走完以后再进来不再自动出现")
        check("组员在游戏" in await pg.inner_text("#gHead"), "邀请码旁边有说明：组员怎么用邀请码加入")
        check("新建" in await pg.inner_text(".side"), "左栏有说明：怎么新建小组")
        await pg.click("#helpBtn"); await pg.wait_for_timeout(300)
        hp = await pg.inner_text("#helpPanel")
        check(await pg.locator("#helpPanel").is_visible() and all(k in hp for k in ["邀请码", "组员账号", "作业设置", "作业检查", "学习情况", "造句"]), "功能介绍列出每个功能")
        check("全部用户" not in hp, "带领者的功能介绍里没有主账号才有的“全部用户”")
        await pg.click('#helpPanel [data-tour="acct"]'); await pg.wait_for_timeout(400)
        check(await pg.locator("#helpPanel").is_hidden() and await pg.get_attribute("#vAcct", "aria-pressed") == "true" and "批量建账号" in await pg.inner_text("#tour"), "功能介绍里的链接跳到“组员账号”的导览")
        await pg.click("#tourSkip"); await pg.wait_for_timeout(200)
        check(await pg.locator("#tour").is_hidden(), "导览可以随时跳过")
        check(errs == [], f"使用说明没有页面错误 {errs[:2]}")
        all_calls += calls; await b.close()
        b, pg, calls, errs = await run(p, admin=True)
        await pg.click("#helpBtn"); await pg.wait_for_timeout(300)
        check("全部用户" in await pg.inner_text("#helpPanel") and "带领者" in await pg.inner_text("#helpPanel"), "主账号的功能介绍里有“全部用户”和怎么设带领者")
        # 每个调用都和真实函数签名一致
        bad = [(f, sorted(set(a) - SIGS.get(f, set()))) for f, a in all_calls if f not in SIGS or set(a) - SIGS[f]]
        check(not bad, f"所有调用的函数名和参数名都存在于数据库 {bad[:4]}")

if __name__ == "__main__": asyncio.run(main())
if __name__ == "__main__": print("\n%d 项失败" % len(fails)); sys.exit(1 if fails else 0)
