-- 2026-11-29 带领者设计作业
-- 设计：docs/superpowers/specs/2026-11-29-homework-design.md
-- 新表 homeworks（每个小组一份作业）代替 groups.hw_pack / hw_daily（上线时 4 个小组都没有设作业）；
-- 新表 activity_daily 按经文包、闯关/测验分开记练习秒数。usage_daily（总时长）不动。

create table public.homeworks (
  group_id   bigint primary key references public.groups (id) on delete cascade,
  mins       int check (mins is null or mins between 1 and 600),
  mins_pack  text,
  mins_mode  text not null default 'both' check (mins_mode in ('map', 'test', 'both')),
  lv_pack    text,
  lv_count   int check (lv_count is null or lv_count between 1 and 200),
  sched      text not null check (sched in ('daily', 'today', 'until')),
  start_day  date not null,
  end_day    date,
  updated_at timestamptz not null default now(),
  check (mins is not null or (lv_pack is not null and lv_count is not null)),
  check (sched = 'daily' or end_day is not null)
);
alter table public.homeworks enable row level security;

create table public.activity_daily (
  user_id bigint not null references public.users (id) on delete cascade,
  day     date not null,
  pack    text not null,
  mode    text not null check (mode in ('map', 'test')),
  seconds int not null default 0,
  primary key (user_id, day, pack, mode)
);
alter table public.activity_daily enable row level security;

-- 旧的作业字段和用到它们的函数
drop function if exists public.leader_set_homework(text, bigint, text, int);
drop function if exists public.leader_groups(text);
drop function if exists public.user_heartbeat(text, int);
do $$ begin
  if exists (select 1 from public.groups where hw_pack is not null or coalesce(hw_daily, 0) > 0) then
    raise exception '还有小组设着旧作业（groups.hw_pack/hw_daily），先处理再迁移';
  end if;
end $$;
alter table public.groups drop column hw_pack, drop column hw_daily;

create or replace function private.groups_json(p_uid bigint) returns json
language sql stable security definer set search_path = '' as $$
  select coalesce(json_agg(json_build_object('id', g.id, 'name', g.name) order by m.joined_at, g.id), '[]'::json)
  from public.group_members m join public.groups g on g.id = m.group_id where m.user_id = p_uid
$$;

-- 作业今天是否有效；有效时从哪天开始算
create or replace function private.hw_from(h public.homeworks, d date) returns date
language sql immutable as $$
  select case when h.sched = 'daily' then d
              when d between h.start_day and h.end_day then h.start_day end
$$;

create or replace function private.hw_secs(p_uid bigint, h public.homeworks, p_from date, p_to date, p_mode text default null) returns int
language sql stable security definer set search_path = '' as $$
  select coalesce(sum(a.seconds), 0)::int from public.activity_daily a
  where a.user_id = p_uid and a.day between p_from and p_to
    and (h.mins_pack is null or a.pack = h.mins_pack)
    and (case when p_mode is not null then a.mode = p_mode when h.mins_mode = 'both' then true else a.mode = h.mins_mode end)
$$;

-- 练习时长：总时长照旧记在 usage_daily；p_acts 按经文包和闯关/测验分开记
create or replace function public.user_heartbeat(p_token text, p_seconds int, p_acts jsonb default null) returns void
language plpgsql security definer set search_path = '' as $$
declare uid bigint := private.user_of(p_token); sec int := least(greatest(coalesce(p_seconds, 0), 0), 120);
begin
  insert into public.usage_daily as u (user_id, day, seconds, first_at, last_at)
  values (uid, private.today(), sec, now() - make_interval(secs => sec), now())
  on conflict (user_id, day) do update set seconds = least(u.seconds + excluded.seconds, 86400),
    first_at = coalesce(u.first_at, excluded.first_at), last_at = now();
  if jsonb_typeof(p_acts) = 'array' and jsonb_array_length(p_acts) <= 20 then
    insert into public.activity_daily as a (user_id, day, pack, mode, seconds)
    select uid, private.today(), left(x->>'p', 40), x->>'m', least(greatest(coalesce((x->>'s')::int, 0), 0), 120)
    from jsonb_array_elements(p_acts) x
    where coalesce(x->>'p', '') <> '' and x->>'m' in ('map', 'test') and coalesce((x->>'s')::int, 0) > 0
    on conflict (user_id, day, pack, mode) do update set seconds = least(a.seconds + excluded.seconds, 86400);
  end if;
  update public.users set last_seen = now() where id = uid;
end $$;

create or replace function public.user_today(p_token text) returns json
language plpgsql stable security definer set search_path = '' as $$
declare uid bigint := private.user_of(p_token); d date := private.today();
begin
  return json_build_object(
    'day', d,
    'hw', coalesce((select json_agg(json_build_object(
        'group_id', g.id, 'group', g.name, 'sched', h.sched, 'start_day', h.start_day, 'end_day', h.end_day,
        'days_left', case when h.sched = 'daily' then null else h.end_day - d end,
        'mins', h.mins, 'mins_pack', h.mins_pack, 'mins_mode', h.mins_mode,
        'mins_done', private.hw_secs(uid, h, private.hw_from(h, d), d),
        'lv_pack', h.lv_pack, 'lv_count', h.lv_count,
        'first_since', coalesce((select json_agg(k) from (select unit_key k from public.plays where user_id = uid group by unit_key
                                 having (min(at) at time zone 'Asia/Jakarta')::date >= private.hw_from(h, d)) x), '[]'::json))
        order by m.joined_at, g.id)
      from public.group_members m join public.groups g on g.id = m.group_id join public.homeworks h on h.group_id = g.id
      where m.user_id = uid and private.hw_from(h, d) is not null), '[]'::json),
    'first_today', coalesce((select json_agg(k) from (
        select unit_key k from public.plays where user_id = uid group by unit_key
        having (min(at) at time zone 'Asia/Jakarta')::date = d) x), '[]'::json),
    'recent', coalesce((select json_agg(k) from (
        select unit_key k from public.plays where user_id = uid group by unit_key
        having (min(at) at time zone 'Asia/Jakarta')::date between d - 3 and d - 1) x), '[]'::json),
    'review_done', exists (select 1 from public.review_days where user_id = uid and day = d),
    'pending', coalesce((select json_agg(unit_key) from public.reviews where user_id = uid and cleared_at is null), '[]'::json),
    'wrong_before', coalesce((select json_agg(unit_key) from public.reviews where user_id = uid and created_at > now() - interval '30 days'), '[]'::json));
end $$;

-- 旧页面转接：旧页面只认“经文包 + 每天关数”
create or replace function public.student_today(p_token text) returns json
language sql stable security definer set search_path = '' as $$
  select (t::jsonb || jsonb_build_object('hw_pack', t->'hw'->0->>'lv_pack', 'hw_daily', coalesce((t->'hw'->0->>'lv_count')::int, 0)))::json
  from (select public.user_today(p_token) t) x
$$;

create or replace function public.leaderboard_packs(p_token text) returns json
language plpgsql stable security definer set search_path = '' as $$
declare uid bigint := private.user_of(p_token); adm boolean; hw text;
begin
  select is_admin into adm from public.users where id = uid;
  select coalesce(h.lv_pack, h.mins_pack) into hw from public.group_members m join public.homeworks h on h.group_id = m.group_id
    where m.user_id = uid and private.hw_from(h, private.today()) is not null order by m.joined_at limit 1;
  return json_build_object('hw', hw, 'packs', coalesce((
    select json_agg(json_build_object('pack', pack, 'players', players, 'mine', mine) order by (pack = hw) desc, players desc, pack)
    from (select t.pack, count(distinct t.user_id) as players, bool_or(t.user_id = uid) as mine
          from public.tests t join public.users u on u.id = t.user_id
          where t.pack is not null and (u.show_on_board or u.id = uid or adm)
          group by t.pack) x), '[]'::json));
end $$;

-- ===== 带领者 =====
create or replace function public.leader_groups(p_token text)
returns table (id bigint, name text, prefix text, invite_code text, hw json,
               members int, leader_id bigint, leader_name text, created_at timestamptz)
language plpgsql stable security definer set search_path = '' as $$
declare uid bigint := private.leader_of(p_token); adm boolean := (select u.is_admin from public.users u where u.id = uid);
begin
  return query select g.id, g.name, g.prefix, g.invite_code,
    (select row_to_json(h) from public.homeworks h where h.group_id = g.id),
    (select count(*)::int from public.group_members m where m.group_id = g.id), g.leader_id, l.name, g.created_at
  from public.groups g left join public.users l on l.id = g.leader_id
  where adm or g.leader_id = uid order by g.name;
end $$;

create or replace function public.leader_set_homework(p_token text, p_group bigint, p_mins int, p_mins_pack text, p_mins_mode text,
                                                      p_lv_pack text, p_lv_count int, p_sched text, p_end_day date) returns json
language plpgsql security definer set search_path = '' as $$
declare d date := private.today(); mp text := nullif(left(trim(coalesce(p_mins_pack, '')), 40), ''); lp text := nullif(left(trim(coalesce(p_lv_pack, '')), 40), '');
        h public.homeworks;
begin
  perform private.check_group(private.leader_of(p_token), p_group);
  if coalesce(p_mins_mode, '') not in ('map', 'test', 'both') or coalesce(p_sched, '') not in ('daily', 'today', 'until')
     or (p_mins is null and (lp is null or p_lv_count is null))
     or (p_mins is not null and p_mins not between 1 and 600) or (p_lv_count is not null and p_lv_count not between 1 and 200)
     or (p_lv_count is not null and lp is null)
     or (p_sched = 'until' and (p_end_day is null or p_end_day < d)) then
    raise exception 'BAD_INPUT';
  end if;
  insert into public.homeworks as x (group_id, mins, mins_pack, mins_mode, lv_pack, lv_count, sched, start_day, end_day, updated_at)
  values (p_group, p_mins, case when p_mins is null then null else mp end, p_mins_mode, case when p_lv_count is null then null else lp end, p_lv_count,
          p_sched, d, case p_sched when 'today' then d when 'until' then p_end_day end, now())
  on conflict (group_id) do update set mins = excluded.mins, mins_pack = excluded.mins_pack, mins_mode = excluded.mins_mode,
    lv_pack = excluded.lv_pack, lv_count = excluded.lv_count, sched = excluded.sched, end_day = excluded.end_day, updated_at = now(),
    start_day = case when x.sched = excluded.sched and x.sched = 'until' then x.start_day else excluded.start_day end
  returning * into h;
  return row_to_json(h);
end $$;

create or replace function public.leader_clear_homework(p_token text, p_group bigint) returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform private.check_group(private.leader_of(p_token), p_group);
  delete from public.homeworks where group_id = p_group;
end $$;

-- 作业检查：某一天每个组员的情况（截止型按布置那天累计到这一天）
create or replace function public.leader_hw_day(p_token text, p_group bigint, p_day date) returns json
language plpgsql stable security definer set search_path = '' as $$
declare h public.homeworks; f date;
begin
  perform private.check_group(private.leader_of(p_token), p_group);
  select * into h from public.homeworks where group_id = p_group;
  if h.group_id is not null then f := private.hw_from(h, p_day); end if;
  return coalesce((select json_agg(json_build_object(
      'id', s.id, 'username', s.username,
      'map_sec', case when f is null then null else private.hw_secs(s.id, h, f, p_day, 'map') end,
      'test_sec', case when f is null then null else private.hw_secs(s.id, h, f, p_day, 'test') end,
      'mins_sec', case when f is null then null else private.hw_secs(s.id, h, f, p_day) end,
      'levels', case when f is null or h.lv_pack is null then null else coalesce(hd.new_levels, 0) end,
      'done', case when f is null then null else
                (h.mins is null or private.hw_secs(s.id, h, f, p_day) >= h.mins * 60)
                and (h.lv_count is null or coalesce(hd.new_levels, 0) >= least(h.lv_count, coalesce(hd.target, h.lv_count))) end,
      'asked', r.asked, 'wrong', r.wrong,
      'pending', (select count(*) from public.reviews v where v.user_id = s.id and v.cleared_at is null)))
    from public.users s join public.group_members m on m.user_id = s.id and m.group_id = p_group
    left join lateral (select x.new_levels, x.target from public.hw_days x
                       where x.user_id = s.id and x.pack = coalesce(h.lv_pack, '') and x.day between coalesce(f, p_day) and p_day
                       order by x.day desc limit 1) hd on true
    left join public.review_days r on r.user_id = s.id and r.day = p_day), '[]'::json);
end $$;

-- ===== 权限 =====
revoke all on all functions in schema private from public, anon, authenticated;
do $$ declare f record; begin
  for f in select p.oid::regprocedure sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname in ('user_heartbeat', 'user_today', 'student_today', 'leaderboard_packs',
                 'leader_groups', 'leader_set_homework', 'leader_clear_homework', 'leader_hw_day')
  loop
    execute 'revoke all on function ' || f.sig || ' from public';
    execute 'grant execute on function ' || f.sig || ' to anon, authenticated';
  end loop;
end $$;
