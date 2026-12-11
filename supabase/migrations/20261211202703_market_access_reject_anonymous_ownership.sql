drop policy if exists ma_profiles_select_own on public.ma_profiles;
create policy ma_profiles_select_own on public.ma_profiles for select to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_profiles_insert_own on public.ma_profiles;
create policy ma_profiles_insert_own on public.ma_profiles for insert to authenticated
with check ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_profiles_update_own on public.ma_profiles;
create policy ma_profiles_update_own on public.ma_profiles for update to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false)
with check ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);

drop policy if exists ma_user_progress_select_own on public.ma_user_progress;
create policy ma_user_progress_select_own on public.ma_user_progress for select to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_user_progress_insert_own on public.ma_user_progress;
create policy ma_user_progress_insert_own on public.ma_user_progress for insert to authenticated
with check ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_user_progress_update_own on public.ma_user_progress;
create policy ma_user_progress_update_own on public.ma_user_progress for update to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false)
with check ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_user_progress_delete_own on public.ma_user_progress;
create policy ma_user_progress_delete_own on public.ma_user_progress for delete to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);

drop policy if exists ma_project_workspaces_select_own on public.ma_project_workspaces;
create policy ma_project_workspaces_select_own on public.ma_project_workspaces for select to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_project_workspaces_insert_own on public.ma_project_workspaces;
create policy ma_project_workspaces_insert_own on public.ma_project_workspaces for insert to authenticated
with check ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_project_workspaces_update_own on public.ma_project_workspaces;
create policy ma_project_workspaces_update_own on public.ma_project_workspaces for update to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false)
with check ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
drop policy if exists ma_project_workspaces_delete_own on public.ma_project_workspaces;
create policy ma_project_workspaces_delete_own on public.ma_project_workspaces for delete to authenticated
using ((select auth.uid()) = user_id and coalesce((select (auth.jwt()->>'is_anonymous')::boolean), false) = false);
