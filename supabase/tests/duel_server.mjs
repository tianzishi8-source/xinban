// 本地对战服务器（只给页面测试用）：用 PGlite 跑真正的迁移和 duel_* 函数，模拟 Supabase 的 /rest/v1/rpc/<函数>。
// 用法：node supabase/tests/duel_server.mjs 8790     额外：GET /__ans?code=1234 返回这题的正确答案（测试用）
import { createServer } from "node:http";
import { db, rpc, one } from "./harness.mjs";
const pg = await db({ migrate: ["migrations_2026-11-28_users_groups.sql", "migrations_2026-11-28b_security_fix.sql", "migrations_2026-11-29_leader_summary.sql", "migrations_2026-11-29_homework.sql", "migrations_2026-11-30_duel.sql", "migrations_2026-11-30b_duel10.sql"] });
const H = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Content-Type": "application/json" };
createServer(async (req, res) => {
  if (req.method === "OPTIONS") { res.writeHead(204, H); return res.end(); }
  const u = new URL(req.url, "http://x");
  if (u.pathname === "/__ans") { const r = await one(pg, "select ans from public.duel_rooms where code=$1", [u.searchParams.get("code")]); res.writeHead(200, H); return res.end(JSON.stringify(r ? r.ans : null)); }
  let body = ""; for await (const c of req) body += c;
  const fn = u.pathname.split("/").pop(), args = body ? JSON.parse(body) : {};
  for (const k in args) if (args[k] && typeof args[k] === "object") args[k] = JSON.stringify(args[k]);
  try { const r = await rpc(pg, fn, args); res.writeHead(200, H); res.end(JSON.stringify(r ?? null)); }
  catch (e) { res.writeHead(400, H); res.end(JSON.stringify({ message: String(e.message || e).replace(/^.*?([A-Z_]{4,}).*$/s, "$1") })); }
}).listen(+process.argv[2] || 8790, () => console.log("ready"));
