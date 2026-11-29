-- 2026-11-30 多设备对战（房间码）
-- 设计：docs/superpowers/specs/2026-11-29-multiplayer-duel-design.md
-- 只新增两张表和 duel_* 函数，不碰已有的表和成绩。

create table public.duel_rooms (
  code       text primary key check (code ~ '^\d{4}$'),
  host_seat  text not null,
  mode       text not null check (mode in ('play', 'screen')),
  target     int  not null check (target in (5, 7, 10)),
  status     text not null default 'wait' check (status in ('wait', 'play', 'end')),
  a          int  not null default 0,
  b          int  not null default 0,
  qno        int  not null default 0,
  q          jsonb,
  ans        text,
  q_show     timestamptz,
  q_end      timestamptz,
  q_done     boolean not null default false,
  q_winner   bigint,
  host_seen  timestamptz not null default now(),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '2 hours'
);
create table public.duel_players (
  id        bigint generated always as identity primary key,
  code      text not null references public.duel_rooms (code) on delete cascade,
  seat      text not null unique,
  name      text not null,
  team      text not null check (team in ('a', 'b')),
  user_id   bigint references public.users (id) on delete set null,
  correct   int not null default 0,
  locked_q  int not null default 0,
  joined_at timestamptz not null default now()
);
create index on public.duel_players (code);
alter table public.duel_rooms enable row level security;
alter table public.duel_players enable row level security;
revoke all on public.duel_rooms, public.duel_players from anon, authenticated;

-- 有效的房间（没过期），锁住以便修改
create or replace function private.duel_room(p_code text) returns public.duel_rooms
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms;
begin
  select * into r from public.duel_rooms where code = p_code and expires_at > now() for update;
  if r.code is null then raise exception 'NO_ROOM'; end if;
  return r;
end $$;

create or replace function private.duel_name(p_name text, p_token text) returns table (nm text, uid bigint)
language plpgsql security definer set search_path = '' as $$
declare u bigint; n text := left(trim(coalesce(p_name, '')), 12);
begin
  if coalesce(p_token, '') <> '' then
    begin u := private.user_of(p_token); exception when others then u := null; end;
    if u is not null then select left(x.name, 12) into n from public.users x where x.id = u; end if;
  end if;
  if n = '' then raise exception 'BAD_NAME'; end if;
  return query select n, u;
end $$;

create or replace function public.duel_create(p_mode text, p_target int, p_name text, p_token text default null) returns json
language plpgsql security definer set search_path = '' as $$
declare c text; s text := replace(gen_random_uuid()::text, '-', ''); n record;
begin
  if coalesce(p_mode, '') not in ('play', 'screen') or coalesce(p_target, 0) not in (5, 7, 10) then raise exception 'BAD_INPUT'; end if;
  delete from public.duel_rooms where expires_at < now();
  if p_mode = 'play' then select * into n from private.duel_name(p_name, p_token); end if;
  loop
    c := lpad((floor(random() * 10000))::int::text, 4, '0');
    exit when not exists (select 1 from public.duel_rooms where code = c);
  end loop;
  insert into public.duel_rooms (code, host_seat, mode, target) values (c, s, p_mode, p_target);
  if p_mode = 'play' then insert into public.duel_players (code, seat, name, team, user_id) values (c, s, n.nm, 'a', n.uid); end if;
  return json_build_object('code', c, 'seat', s);
end $$;

create or replace function public.duel_join(p_code text, p_name text, p_token text default null) returns json
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code); s text := replace(gen_random_uuid()::text, '-', ''); n record; na int; nb int; t text;
begin
  if r.status = 'end' then raise exception 'NO_ROOM'; end if;
  select * into n from private.duel_name(p_name, p_token);
  select count(*) filter (where team = 'a'), count(*) filter (where team = 'b') into na, nb from public.duel_players where code = r.code;
  if na >= 8 and nb >= 8 then raise exception 'ROOM_FULL'; end if;
  t := case when na <= nb then 'a' else 'b' end;
  insert into public.duel_players (code, seat, name, team, user_id) values (r.code, s, n.nm, t, n.uid) returning id into na;
  return json_build_object('seat', s, 'team', t, 'id', na);
end $$;

create or replace function public.duel_team(p_code text, p_seat text, p_team text) returns void
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code);
begin
  if p_team not in ('a', 'b') then raise exception 'BAD_INPUT'; end if;
  if (select count(*) from public.duel_players where code = r.code and team = p_team and seat <> p_seat) >= 8 then raise exception 'ROOM_FULL'; end if;
  update public.duel_players set team = p_team where code = r.code and seat = p_seat;
end $$;

create or replace function public.duel_start(p_code text, p_seat text) returns void
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code);
begin
  if r.host_seat <> p_seat then raise exception 'NOT_HOST'; end if;
  if r.status <> 'wait' then raise exception 'NOT_WAITING'; end if;
  if not exists (select 1 from public.duel_players where code = r.code and team = 'a')
     or not exists (select 1 from public.duel_players where code = r.code and team = 'b') then raise exception 'NEED_PLAYERS'; end if;
  update public.duel_rooms set status = 'play', host_seen = now() where code = r.code;
end $$;

-- 出下一题（只有房主）。题目由房主的设备生成；正确答案只存在这里。
create or replace function public.duel_next(p_code text, p_seat text, p_q jsonb, p_ans text) returns json
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code);
begin
  if r.host_seat <> p_seat then raise exception 'NOT_HOST'; end if;
  if r.status <> 'play' then raise exception 'NOT_PLAYING'; end if;
  if r.qno > 0 and not r.q_done and now() <= r.q_end then raise exception 'NOT_DONE'; end if;
  if jsonb_typeof(p_q -> 'opts') <> 'array' or jsonb_array_length(p_q -> 'opts') not between 2 and 6
     or not (p_q -> 'opts') ? coalesce(p_ans, '') or length(p_q::text) > 4000 then raise exception 'BAD_INPUT'; end if;
  update public.duel_rooms set qno = qno + 1, q = jsonb_build_object('type', p_q ->> 'type', 'html', p_q ->> 'html', 'opts', p_q -> 'opts', 'small', p_q -> 'small'),
    ans = p_ans, q_show = now() + interval '2.5 seconds', q_end = now() + interval '14.5 seconds', q_done = false, q_winner = null, host_seen = now()
  where code = r.code;
  return json_build_object('qno', r.qno + 1);
end $$;

create or replace function public.duel_answer(p_code text, p_seat text, p_qno int, p_choice text) returns json
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code); p public.duel_players; sc int;
begin
  select * into p from public.duel_players where code = r.code and seat = p_seat for update;
  if p.id is null then raise exception 'NOT_IN_ROOM'; end if;
  if r.status <> 'play' or p_qno <> r.qno or r.q_done or now() > r.q_end then return json_build_object('result', 'late'); end if;
  if now() < r.q_show then return json_build_object('result', 'early'); end if;
  if p.locked_q = r.qno then return json_build_object('result', 'locked'); end if;
  if p_choice = r.ans then
    update public.duel_players set correct = correct + 1 where id = p.id;
    if p.team = 'a' then update public.duel_rooms set a = a + 1, q_done = true, q_winner = p.id where code = r.code returning a into sc;
    else update public.duel_rooms set b = b + 1, q_done = true, q_winner = p.id where code = r.code returning b into sc; end if;
    if sc >= r.target then update public.duel_rooms set status = 'end' where code = r.code; end if;
    return json_build_object('result', 'right');
  end if;
  update public.duel_players set locked_q = r.qno where id = p.id;
  if not exists (select 1 from public.duel_players where code = r.code and locked_q <> r.qno) then
    update public.duel_rooms set q_done = true where code = r.code;
  end if;
  return json_build_object('result', 'wrong');
end $$;

-- 房间现在怎样。show_in / end_in 是离亮题、结束还有多少毫秒（各设备按自己的时钟换算，不用对表）。
-- 正确答案只在这题结束后给。
create or replace function public.duel_state(p_code text, p_seat text) returns json
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms; done boolean; me public.duel_players;
begin
  select * into r from public.duel_rooms where code = p_code;
  if r.code is null then raise exception 'NO_ROOM'; end if;
  if r.expires_at <= now() and r.status <> 'end' then update public.duel_rooms set status = 'end' where code = r.code; r.status := 'end'; end if;
  if r.host_seat = p_seat and r.status <> 'end' then update public.duel_rooms set host_seen = now() where code = r.code; end if;
  select * into me from public.duel_players where code = r.code and seat = p_seat;
  done := r.qno > 0 and (r.q_done or now() > r.q_end or r.status = 'end');
  return json_build_object('code', r.code, 'mode', r.mode, 'target', r.target, 'status', r.status, 'a', r.a, 'b', r.b,
    'host', r.host_seat = p_seat, 'host_away', r.status = 'play' and r.host_seen < now() - interval '8 seconds',
    'qno', r.qno, 'q', r.q, 'done', done, 'ans', case when done then r.ans end,
    'show_in', case when r.qno > 0 then (extract(epoch from r.q_show - now()) * 1000)::int end,
    'end_in', case when r.qno > 0 then (extract(epoch from r.q_end - now()) * 1000)::int end,
    'winner', (select name from public.duel_players where id = r.q_winner),
    'locked', me.id is not null and me.locked_q = r.qno and r.qno > 0,
    'players', coalesce((select json_agg(json_build_object('id', x.id, 'name', x.name, 'team', x.team, 'correct', x.correct, 'me', x.seat = p_seat) order by x.joined_at, x.id)
                         from public.duel_players x where x.code = r.code), '[]'::json));
end $$;

create or replace function public.duel_leave(p_code text, p_seat text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if exists (select 1 from public.duel_rooms where code = p_code and host_seat = p_seat) then
    update public.duel_rooms set status = 'end' where code = p_code;
  else
    delete from public.duel_players where code = p_code and seat = p_seat;
  end if;
end $$;

revoke all on all functions in schema private from public, anon, authenticated;
do $$ declare f record; begin
  for f in select p.oid::regprocedure sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname like 'duel\_%'
  loop
    execute 'revoke all on function ' || f.sig || ' from public';
    execute 'grant execute on function ' || f.sig || ' to anon, authenticated';
  end loop;
end $$;
