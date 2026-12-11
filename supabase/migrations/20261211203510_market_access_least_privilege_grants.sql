revoke all on table public.ma_profiles, public.ma_user_progress, public.ma_project_workspaces
  from anon, authenticated, public;
grant select, insert, update on public.ma_profiles to authenticated;
grant select, insert, update, delete on public.ma_user_progress to authenticated;
grant select, insert, update, delete on public.ma_project_workspaces to authenticated;
