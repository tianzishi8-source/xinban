import { test } from "node:test";
import assert from "node:assert/strict";
import { db, rpc, one } from "./harness.mjs";
const MIGS = ["migrations_2026-11-28_users_groups.sql", "migrations_2026-11-28b_security_fix.sql", "migrations_2026-11-29_leader_summary.sql", "migrations_2026-11-29_homework.sql", "migrations_2026-11-30_duel.sql", "migrations_2026-11-30b_duel10.sql"];
const Q = { type: "填空", html: "神爱<span>？</span>人", opts: ["世", "万", "众", "罪"] };
async function room(mode = "play", target = 7) {
  const pg = await db({ migrate: MIGS });
  const h = await rpc(pg, "duel_create", { p_mode: mode, p_target: target, p_name: "主持", p_token: null });
  return { pg, h, code: h.code };
}
const join = (pg, code, name, tok = null) => rpc(pg, "duel_join", { p_code: code, p_name: name, p_token: tok });
const state = (pg, code, seat) => rpc(pg, "duel_state", { p_code: code, p_seat: seat });
const next = (pg, code, seat, ans = "世") => rpc(pg, "duel_next", { p_code: code, p_seat: seat, p_q: JSON.stringify(Q), p_ans: ans });
const ans = (pg, code, seat, qno, c) => rpc(pg, "duel_answer", { p_code: code, p_seat: seat, p_qno: qno, p_choice: c });
const open = (pg, code) => pg.exec(`update public.duel_rooms set q_show = now() - interval '1 second' where code = '${code}'`);

test("开房间：4 位房间码；一起玩模式房主自己在蓝营", async () => {
  const { pg, h, code } = await room();
  assert.match(code, /^\d{4}$/); assert.ok(h.seat.length >= 20);
  const s = await state(pg, code, h.seat);
  assert.equal(s.host, true); assert.equal(s.status, "wait"); assert.equal(s.players.length, 1); assert.equal(s.players[0].team, "a");
});

test("大屏模式：房主不算选手；加入的人自动分到人少的营", async () => {
  const { pg, h, code } = await room("screen");
  const p1 = await join(pg, code, "小明"), p2 = await join(pg, code, "小红");
  assert.deepEqual([p1.team, p2.team].sort(), ["a", "b"]);
  assert.equal((await state(pg, code, h.seat)).players.length, 2);
});

test("加入：房间码不对、昵称为空、过期都报错；登录用户用自己的显示名", async () => {
  const { pg, code } = await room();
  await assert.rejects(join(pg, "0000" === code ? "0001" : "0000", "小明"), /NO_ROOM/);
  await assert.rejects(join(pg, code, "  "), /BAD_NAME/);
  const tok = (await rpc(pg, "user_login", { p_username: "km01", p_password: "123456" })).token;
  const me = await join(pg, code, "随便", tok);
  const s = await state(pg, code, me.seat);
  assert.equal(s.players.find(p => p.me).name, (await one(pg, "select name from public.users where username='km01'")).name);
  await pg.exec(`update public.duel_rooms set expires_at = now() - interval '1 minute' where code = '${code}'`);
  await assert.rejects(join(pg, code, "小红"), /NO_ROOM/);
});

test("每营最多 10 人；换营要对面有空位", async () => {
  const { pg, h, code } = await room("screen");
  for (let i = 0; i < 20; i++) await join(pg, code, "人" + i);
  await assert.rejects(join(pg, code, "多余"), /ROOM_FULL/);
  const s = await state(pg, code, h.seat);
  const a = s.players.filter(p => p.team === "a").length; assert.equal(a, 10);
  const pa = s.players.find(p => p.team === "a"), seat = (await one(pg, `select seat from public.duel_players where id=${pa.id}`)).seat;
  await assert.rejects(rpc(pg, "duel_team", { p_code: code, p_seat: seat, p_team: "b" }), /ROOM_FULL/);
});

test("开始：两营都要有人；只有房主能开始、出题", async () => {
  const { pg, h, code } = await room();
  await assert.rejects(rpc(pg, "duel_start", { p_code: code, p_seat: h.seat }), /NEED_PLAYERS/);
  const p = await join(pg, code, "小明");
  await assert.rejects(rpc(pg, "duel_start", { p_code: code, p_seat: p.seat }), /NOT_HOST/);
  await rpc(pg, "duel_start", { p_code: code, p_seat: h.seat });
  await assert.rejects(next(pg, code, p.seat), /NOT_HOST/);
  await assert.rejects(rpc(pg, "duel_next", { p_code: code, p_seat: h.seat, p_q: JSON.stringify(Q), p_ans: "不在选项里" }), /BAD_INPUT/);
  const q = await next(pg, code, h.seat);
  assert.equal(q.qno, 1);
});

test("读房间状态不泄露正确答案；亮题前交答案无效", async () => {
  const { pg, h, code } = await room();
  const p = await join(pg, code, "小明");
  await rpc(pg, "duel_start", { p_code: code, p_seat: h.seat }); await next(pg, code, h.seat);
  const s = await state(pg, code, p.seat);
  assert.equal(s.ans, null); assert.ok(!JSON.stringify(s).includes('"世"') || !JSON.stringify(s.q).includes("ans"));
  assert.ok(s.show_in > 1000);
  assert.equal((await ans(pg, code, p.seat, 1, "世")).result, "early");
});

test("第一个答对的人给自己的营加分；后答对的算晚了；答错只锁自己", async () => {
  const { pg, h, code } = await room("screen");
  const a1 = await join(pg, code, "甲"), b1 = await join(pg, code, "乙"), a2 = await join(pg, code, "丙");
  await rpc(pg, "duel_start", { p_code: code, p_seat: h.seat }); await next(pg, code, h.seat); await open(pg, code);
  const blueFirst = a1.team === "a" ? a1 : b1;
  const wrongOne = blueFirst === a1 ? a2 : a1;
  assert.equal((await ans(pg, code, wrongOne.seat, 1, "万")).result, "wrong");
  assert.equal((await ans(pg, code, wrongOne.seat, 1, "世")).result, "locked");
  const other = [a1, b1, a2].find(x => x !== wrongOne);
  assert.equal((await ans(pg, code, other.seat, 1, "世")).result, "right");
  const third = [a1, b1, a2].find(x => x !== wrongOne && x !== other);
  assert.equal((await ans(pg, code, third.seat, 1, "世")).result, "late");
  const s = await state(pg, code, h.seat);
  assert.equal(s.done, true); assert.equal(s.ans, "世"); assert.equal(s[other.team], 1);
  assert.equal(s.players.find(p => p.id === other.id).correct, 1); assert.equal(s.winner, s.players.find(p => p.id === other.id).name);
});

test("题目没结束不能出下一题；时间到或全都答错后可以", async () => {
  const { pg, h, code } = await room();
  const p = await join(pg, code, "小明");
  await rpc(pg, "duel_start", { p_code: code, p_seat: h.seat }); await next(pg, code, h.seat); await open(pg, code);
  await assert.rejects(next(pg, code, h.seat), /NOT_DONE/);
  await ans(pg, code, h.seat, 1, "万"); await ans(pg, code, p.seat, 1, "众");
  assert.equal((await state(pg, code, p.seat)).done, true);
  assert.equal((await next(pg, code, h.seat)).qno, 2);
  await pg.exec(`update public.duel_rooms set q_show = now() - interval '20 second', q_end = now() - interval '1 second' where code = '${code}'`);
  const s = await state(pg, code, p.seat); assert.equal(s.done, true); assert.equal(s.ans, "世");
  assert.equal((await next(pg, code, h.seat)).qno, 3);
});

test("先到目标分的营获胜，房间结束", async () => {
  const { pg, h, code } = await room("play", 5);
  const p = await join(pg, code, "小明");
  await rpc(pg, "duel_start", { p_code: code, p_seat: h.seat });
  for (let i = 1; i <= 5; i++) { await next(pg, code, h.seat); await open(pg, code); assert.equal((await ans(pg, code, p.seat, i, "世")).result, "right"); }
  const s = await state(pg, code, h.seat);
  assert.equal(s.status, "end"); assert.equal(s.b, 5);
  await assert.rejects(next(pg, code, h.seat), /NOT_PLAYING/);
});

test("对战不进榜单、不动成绩表", async () => {
  const { pg, h, code } = await room();
  const before = await one(pg, "select (select count(*) from public.tests) t, (select count(*) from public.plays) p, (select count(*) from public.usage_daily) u");
  const p = await join(pg, code, "小明");
  await rpc(pg, "duel_start", { p_code: code, p_seat: h.seat }); await next(pg, code, h.seat); await open(pg, code); await ans(pg, code, p.seat, 1, "世");
  assert.deepEqual(await one(pg, "select (select count(*) from public.tests) t, (select count(*) from public.plays) p, (select count(*) from public.usage_daily) u"), before);
});

test("离开：选手离开就从名单消失；房主离开房间结束；匿名角色不能直接读表", async () => {
  const { pg, h, code } = await room();
  const p = await join(pg, code, "小明");
  await rpc(pg, "duel_leave", { p_code: code, p_seat: p.seat });
  assert.equal((await state(pg, code, h.seat)).players.length, 1);
  await rpc(pg, "duel_leave", { p_code: code, p_seat: h.seat });
  assert.equal((await state(pg, code, h.seat)).status, "end");
  const g = await one(pg, "select has_table_privilege('anon','public.duel_rooms','select') r");
  assert.equal(g.r, false);
});
