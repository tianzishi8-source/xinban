-- 2026-11-30 多设备对战：每营上限 8 人改为 10 人（共 20 人）。只改 duel_join / duel_team 两个函数。
create or replace function public.duel_join(p_code text, p_name text, p_token text default null) returns json
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code); s text := replace(gen_random_uuid()::text, '-', ''); n record; na int; nb int; t text;
begin
  if r.status = 'end' then raise exception 'NO_ROOM'; end if;
  select * into n from private.duel_name(p_name, p_token);
  select count(*) filter (where team = 'a'), count(*) filter (where team = 'b') into na, nb from public.duel_players where code = r.code;
  if na >= 10 and nb >= 10 then raise exception 'ROOM_FULL'; end if;
  t := case when na <= nb then 'a' else 'b' end;
  insert into public.duel_players (code, seat, name, team, user_id) values (r.code, s, n.nm, t, n.uid) returning id into na;
  return json_build_object('seat', s, 'team', t, 'id', na);
end $$;

create or replace function public.duel_team(p_code text, p_seat text, p_team text) returns void
language plpgsql security definer set search_path = '' as $$
declare r public.duel_rooms := private.duel_room(p_code);
begin
  if p_team not in ('a', 'b') then raise exception 'BAD_INPUT'; end if;
  if (select count(*) from public.duel_players where code = r.code and team = p_team and seat <> p_seat) >= 10 then raise exception 'ROOM_FULL'; end if;
  update public.duel_players set team = p_team where code = r.code and seat = p_seat;
end $$;
