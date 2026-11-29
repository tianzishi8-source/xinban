-- 2026-11-29 主账号改名：登录名 teacher → host，显示名 → Pouring（主账号本人要求）。只改这一行，密码和记录不变。
update public.users set username = 'host', name = 'Pouring'
where username = 'teacher' and is_admin;
