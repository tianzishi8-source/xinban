import { test } from "node:test";
import assert from "node:assert/strict";
import { db, rpc, one } from "./harness.mjs";
const MIGS = ["migrations_2026-11-28_users_groups.sql", "migrations_2026-11-28b_security_fix.sql", "migrations_2026-11-29_leader_summary.sql", "migrations_2026-11-29_homework.sql", "migrations_2026-11-30c_hw_range.sql"];
const login = async (pg, u, p = "123456") => (await rpc(pg, "user_login", { p_username: u, p_password: p })).token;
async function setup() {
  const pg = await db({ migrate: MIGS });
  const adm = await login(pg, "teacher"), k1 = await login(pg, "km01");
  const g7 = Number((await one(pg, "select id from public.groups where name='G7'")).id);
  const today = (await one(pg, "select private.today()::text d")).d;
  const set = (o) => rpc(pg, "leader_set_homework", { p_token: adm, p_group: g7, p_mins: null, p_mins_pack: null, p_mins_mode: "both", p_lv_pack: null, p_lv_count: null, p_sched: "daily", p_end_day: null, ...o });
  return { pg, adm, k1, g7, today, set };
}
const hw = async (pg, t) => (await rpc(pg, "user_today", { p_token: t })).hw;
const acts = (pg, t, a) => rpc(pg, "user_heartbeat", { p_token: t, p_seconds: 60, p_acts: JSON.stringify(a) });

test("没有作业时什么都没有", async () => {
  const { pg, k1 } = await setup();
  assert.deepEqual(await hw(pg, k1), []);
});

test("练习时长只算指定经文包和指定练习方式", async () => {
  const { pg, k1, set } = await setup();
  await set({ p_mins: 2, p_mins_pack: "约翰福音", p_mins_mode: "map" });
  await acts(pg, k1, [{ p: "约翰福音", m: "map", s: 40 }, { p: "罗马书", m: "map", s: 100 }, { p: "约翰福音", m: "test", s: 30 }]);
  assert.equal((await hw(pg, k1))[0].mins_done, 40);
  await set({ p_mins: 2, p_mins_pack: "约翰福音", p_mins_mode: "both" });
  assert.equal((await hw(pg, k1))[0].mins_done, 70);
  await set({ p_mins: 2, p_mins_pack: null, p_mins_mode: "both" });
  assert.equal((await hw(pg, k1))[0].mins_done, 170);
  assert.equal(Number((await one(pg, "select sum(seconds) s from public.usage_daily u join public.users x on x.id=u.user_id where x.username='km01'")).s), 120);
});

test("只限今天：过了今天就消失", async () => {
  const { pg, k1, set, g7 } = await setup();
  await set({ p_lv_pack: "约翰福音", p_lv_count: 3, p_sched: "today" });
  const h = (await hw(pg, k1))[0];
  assert.equal(h.sched, "today"); assert.equal(h.lv_count, 3); assert.equal(h.days_left, 0);
  await pg.exec(`update public.homeworks set start_day=start_day-1, end_day=end_day-1 where group_id=${g7}`);
  assert.deepEqual(await hw(pg, k1), []);
});

test("截止型：从布置那天累计，显示剩几天，过期后不再出现", async () => {
  const { pg, k1, set, g7, today } = await setup();
  const end = (await one(pg, "select (private.today()+3)::text d")).d;
  await set({ p_mins: 5, p_sched: "until", p_end_day: end });
  await pg.exec(`update public.homeworks set start_day=private.today()-1 where group_id=${g7};
    insert into public.activity_daily(user_id,day,pack,mode,seconds) select id, private.today()-1, '约翰福音','map',100 from public.users where username='km01';
    insert into public.activity_daily(user_id,day,pack,mode,seconds) select id, private.today()-5, '约翰福音','map',999 from public.users where username='km01';
    insert into public.plays(user_id,unit_key,mode,stars,misses,at) select id,'约 1:1','n',3,0, now()-interval '1 day' from public.users where username='km01';`);
  const h = (await hw(pg, k1))[0];
  assert.equal(h.days_left, 3); assert.equal(h.mins_done, 100); assert.ok(h.first_since.includes("约 1:1"));
  assert.equal(h.start_day < today, true);
  await pg.exec(`update public.homeworks set end_day=private.today()-1 where group_id=${g7}`);
  assert.deepEqual(await hw(pg, k1), []);
});

test("布置作业要有至少一项要求；截止型要有截止日；带领者不能给别的小组布置", async () => {
  const { pg, set, g7 } = await setup();
  await assert.rejects(set({}), /BAD_INPUT/);
  await assert.rejects(set({ p_mins: 5, p_sched: "until", p_end_day: null }), /BAD_INPUT/);
  await assert.rejects(set({ p_mins: 5, p_mins_mode: "fly" }), /BAD_INPUT/);
  const A = (await rpc(pg, "user_register", { p_username: "zzleada", p_name: "A", p_password: "abcdef" })).token;
  await pg.exec("update public.users set is_leader=true where username='zzleada'");
  await assert.rejects(rpc(pg, "leader_set_homework", { p_token: A, p_group: g7, p_mins: 5, p_mins_pack: null, p_mins_mode: "both", p_lv_pack: null, p_lv_count: null, p_sched: "daily", p_end_day: null }), /FORBIDDEN/);
  await assert.rejects(rpc(pg, "leader_clear_homework", { p_token: A, p_group: g7 }), /FORBIDDEN/);
});

test("作业检查：每人闯关、测验分钟和过关数，两项都达到才算完成；取消作业后组员那边没有了", async () => {
  const { pg, adm, k1, set, g7, today } = await setup();
  await set({ p_mins: 1, p_mins_pack: "约翰福音", p_mins_mode: "both", p_lv_pack: "约翰福音", p_lv_count: 2 });
  await acts(pg, k1, [{ p: "约翰福音", m: "map", s: 50 }, { p: "约翰福音", m: "test", s: 20 }]);
  await rpc(pg, "user_hw_report", { p_token: k1, p_pack: "约翰福音", p_new: 1, p_target: 2 });
  let rows = await rpc(pg, "leader_hw_day", { p_token: adm, p_group: g7, p_day: today });
  let me = rows.find(r => r.username === "km01");
  assert.equal(me.map_sec, 50); assert.equal(me.test_sec, 20); assert.equal(me.mins_sec, 70); assert.equal(me.levels, 1); assert.equal(me.done, false);
  await rpc(pg, "user_hw_report", { p_token: k1, p_pack: "约翰福音", p_new: 2, p_target: 2 });
  rows = await rpc(pg, "leader_hw_day", { p_token: adm, p_group: g7, p_day: today });
  assert.equal(rows.find(r => r.username === "km01").done, true);
  assert.equal(rows.find(r => r.username === "km02").done, false);
  const g = (await rpc(pg, "leader_groups", { p_token: adm })).find(x => x.id === g7);
  assert.equal(g.hw.lv_count, 2);
  assert.equal((await rpc(pg, "student_today", { p_token: k1 })).hw_pack, "约翰福音");
  await rpc(pg, "leader_clear_homework", { p_token: adm, p_group: g7 });
  assert.deepEqual(await hw(pg, k1), []);
  assert.equal((await rpc(pg, "leader_groups", { p_token: adm })).find(x => x.id === g7).hw, null);
});

test("作业检查：截止型过关按截止期内最近一次上报算；全都背过（目标 0）算完成", async () => {
  const { pg, adm, k1, set, g7 } = await setup();
  const end = (await one(pg, "select (private.today()+3)::text d")).d;
  await set({ p_lv_pack: "约翰福音", p_lv_count: 2, p_sched: "until", p_end_day: end });
  await pg.exec(`update public.homeworks set start_day=private.today()-2 where group_id=${g7};
    insert into public.hw_days(user_id,day,pack,new_levels,target) select id, private.today()-2, '约翰福音', 2, 2 from public.users where username='km01';`);
  const day = async (u) => (await rpc(pg, "leader_hw_day", { p_token: adm, p_group: g7, p_day: (await one(pg, "select private.today()::text d")).d })).find(r => r.username === u);
  const r = await day("km01");
  assert.equal(r.levels, 2); assert.equal(r.done, true);
  await set({ p_lv_pack: "约翰福音", p_lv_count: 2, p_sched: "daily" });
  await rpc(pg, "user_hw_report", { p_token: k1, p_pack: "约翰福音", p_new: 0, p_target: 0 });
  assert.equal((await day("km01")).done, true);
});

test("过关作业两种：每次新过几关（默认）或指定第几关到第几关；旧的调用方式照样能用", async () => {
  const { pg, adm, k1, set, g7 } = await setup();
  await set({ p_lv_pack: "福音的定义", p_lv_count: 10, p_sched: "today" });
  let w = (await rpc(pg, "user_today", { p_token: k1 })).hw[0];
  assert.equal(w.lv_mode, "new"); assert.equal(w.lv_from, null);
  await set({ p_lv_pack: "福音的定义", p_lv_count: null, p_sched: "today", p_lv_mode: "range", p_lv_from: 1, p_lv_to: 10 });
  w = (await rpc(pg, "user_today", { p_token: k1 })).hw[0];
  assert.deepEqual([w.lv_mode, w.lv_from, w.lv_to, w.lv_count], ["range", 1, 10, 10]);
  const g = (await rpc(pg, "leader_groups", { p_token: adm })).find(g => g.id === g7).hw;
  assert.deepEqual([g.lv_mode, g.lv_from, g.lv_to], ["range", 1, 10]);
  await assert.rejects(set({ p_lv_pack: "福音的定义", p_sched: "today", p_lv_mode: "range", p_lv_from: 5, p_lv_to: 3 }), /BAD_INPUT/);
  await assert.rejects(set({ p_lv_pack: "福音的定义", p_sched: "today", p_lv_mode: "range", p_lv_from: 0, p_lv_to: 3 }), /BAD_INPUT/);
  await assert.rejects(set({ p_lv_pack: null, p_sched: "today", p_lv_mode: "range", p_lv_from: 1, p_lv_to: 3 }), /BAD_INPUT/);
  await assert.rejects(set({ p_lv_pack: "福音的定义", p_lv_count: 10, p_lv_mode: "bad" }), /BAD_INPUT/);
  await rpc(pg, "user_hw_report", { p_token: k1, p_pack: "福音的定义", p_new: 10, p_target: 10 });
  const d = (await one(pg, "select private.today()::text d")).d;
  assert.equal((await rpc(pg, "leader_hw_day", { p_token: adm, p_group: g7, p_day: d })).find(r => r.username === "km01").done, true);
});
