-- 2026-11-29 单人学习概况：带领者后台“全部用户”里点任何人，打开和“学习情况”一样的详细记录。
-- 权限和 leader_user_detail 一样：主账号能看任何人，带领者只能看自己小组的组员。只加函数，不动数据。
create or replace function public.leader_user_summary(p_token text, p_user bigint) returns json
language plpgsql stable security definer set search_path = '' as $$
begin
  if not private.can_view(private.leader_of(p_token), p_user) then raise exception 'FORBIDDEN'; end if;
  return (select json_build_object(
    'id', s.id, 'name', s.name, 'username', s.username, 'last_seen', s.last_seen,
    'today_sec', coalesce((select u.seconds from public.usage_daily u where u.user_id = s.id and u.day = private.today()), 0),
    'week_sec', coalesce((select sum(u.seconds)::int from public.usage_daily u where u.user_id = s.id and u.day > private.today() - 7), 0),
    'total_sec', coalesce((select sum(u.seconds)::int from public.usage_daily u where u.user_id = s.id), 0),
    'passed', (select count(*)::int from public.progress p where p.user_id = s.id and p.stars > 0
       and (p.unit_key like '%#%' or not exists (select 1 from public.progress q where q.user_id = s.id and q.unit_key like p.unit_key || '#%'))),
    'stars', coalesce((select sum(p.stars)::int from public.progress p where p.user_id = s.id and p.unit_key not like '%#%'), 0),
    'adv', (select count(*)::int from public.progress p where p.user_id = s.id and p.adv > 0),
    'tests', (select count(*)::int from public.tests t where t.user_id = s.id),
    'best_score', coalesce((select max(t.score) from public.tests t where t.user_id = s.id), 0),
    'last_score', coalesce((select t.score from public.tests t where t.user_id = s.id order by t.created_at desc limit 1), 0))
  from public.users s where s.id = p_user);
end $$;
revoke all on function public.leader_user_summary(text, bigint) from public;
grant execute on function public.leader_user_summary(text, bigint) to anon, authenticated;
