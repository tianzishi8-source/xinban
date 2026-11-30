-- 2026-11-30 过关作业两种：
--   'new'   每次新过几关（lv_count；从布置作业起新过的才算，原来的方式，默认）
--   'range' 指定第几关到第几关（lv_from–lv_to；这几关过了就算，不管什么时候过的）
-- 指定关卡时由组员的设备按已过关卡数上报（user_hw_report），作业检查照旧读 hw_days。
alter table public.homeworks add column lv_mode text not null default 'new' check (lv_mode in ('new', 'range')),
  add column lv_from int check (lv_from is null or lv_from between 1 and 500),
  add column lv_to int check (lv_to is null or lv_to between 1 and 500),
  add check (lv_mode = 'new' or (lv_from is not null and lv_to is not null and lv_to >= lv_from));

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
        'lv_pack', h.lv_pack, 'lv_count', h.lv_count, 'lv_mode', h.lv_mode, 'lv_from', h.lv_from, 'lv_to', h.lv_to,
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

drop function if exists public.leader_set_homework(text, bigint, int, text, text, text, int, text, date);
create or replace function public.leader_set_homework(p_token text, p_group bigint, p_mins int, p_mins_pack text, p_mins_mode text,
                                                      p_lv_pack text, p_lv_count int, p_sched text, p_end_day date, p_lv_mode text default 'new', p_lv_from int default null, p_lv_to int default null) returns json
language plpgsql security definer set search_path = '' as $$
declare d date := private.today(); mp text := nullif(left(trim(coalesce(p_mins_pack, '')), 40), ''); lp text := nullif(left(trim(coalesce(p_lv_pack, '')), 40), '');
        h public.homeworks; cnt int := p_lv_count;
begin
  if p_lv_mode = 'range' then
    if p_lv_from is null or p_lv_to is null or p_lv_from < 1 or p_lv_to > 500 or p_lv_to < p_lv_from or p_lv_to - p_lv_from >= 200 then raise exception 'BAD_INPUT'; end if;
    cnt := p_lv_to - p_lv_from + 1;
  end if;
  perform private.check_group(private.leader_of(p_token), p_group);
  if coalesce(p_lv_mode, '') not in ('new', 'range') or coalesce(p_mins_mode, '') not in ('map', 'test', 'both') or coalesce(p_sched, '') not in ('daily', 'today', 'until')
     or (p_mins is null and (lp is null or cnt is null))
     or (p_mins is not null and p_mins not between 1 and 600) or (cnt is not null and cnt not between 1 and 200)
     or (cnt is not null and lp is null)
     or (p_sched = 'until' and (p_end_day is null or p_end_day < d)) then
    raise exception 'BAD_INPUT';
  end if;
  insert into public.homeworks as x (group_id, mins, mins_pack, mins_mode, lv_pack, lv_count, lv_mode, lv_from, lv_to, sched, start_day, end_day, updated_at)
  values (p_group, p_mins, case when p_mins is null then null else mp end, p_mins_mode, case when cnt is null then null else lp end, cnt, case when cnt is null then 'new' else p_lv_mode end,
          case when cnt is not null and p_lv_mode = 'range' then p_lv_from end, case when cnt is not null and p_lv_mode = 'range' then p_lv_to end,
          p_sched, d, case p_sched when 'today' then d when 'until' then p_end_day end, now())
  on conflict (group_id) do update set mins = excluded.mins, mins_pack = excluded.mins_pack, mins_mode = excluded.mins_mode,
    lv_pack = excluded.lv_pack, lv_count = excluded.lv_count, lv_mode = excluded.lv_mode, lv_from = excluded.lv_from, lv_to = excluded.lv_to, sched = excluded.sched, end_day = excluded.end_day, updated_at = now(),
    start_day = case when x.sched = excluded.sched and x.sched = 'until' then x.start_day else excluded.start_day end
  returning * into h;
  return row_to_json(h);
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname in ('user_today', 'leader_set_homework')
  loop
    execute 'revoke all on function ' || f.sig || ' from public';
    execute 'grant execute on function ' || f.sig || ' to anon, authenticated';
  end loop;
end $$;
