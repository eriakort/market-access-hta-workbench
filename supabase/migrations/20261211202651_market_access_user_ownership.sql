create table if not exists public.ma_profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  username text,
  display_name text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index if not exists ma_profiles_username_ci_uq
  on public.ma_profiles (lower(username))
  where username is not null and length(trim(username)) > 0;
alter table public.ma_profiles enable row level security;
drop policy if exists ma_profiles_select_own on public.ma_profiles;
create policy ma_profiles_select_own on public.ma_profiles
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists ma_profiles_insert_own on public.ma_profiles;
create policy ma_profiles_insert_own on public.ma_profiles
  for insert to authenticated with check ((select auth.uid()) = user_id);
drop policy if exists ma_profiles_update_own on public.ma_profiles;
create policy ma_profiles_update_own on public.ma_profiles
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

create table if not exists public.ma_user_progress (
  user_id uuid primary key references auth.users(id) on delete cascade,
  payload jsonb not null default '{}'::jsonb,
  schema_version integer not null default 1 check (schema_version = 1),
  updated_at timestamptz not null default now()
);
alter table public.ma_user_progress enable row level security;
drop policy if exists ma_user_progress_select_own on public.ma_user_progress;
create policy ma_user_progress_select_own on public.ma_user_progress
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists ma_user_progress_insert_own on public.ma_user_progress;
create policy ma_user_progress_insert_own on public.ma_user_progress
  for insert to authenticated with check ((select auth.uid()) = user_id);
drop policy if exists ma_user_progress_update_own on public.ma_user_progress;
create policy ma_user_progress_update_own on public.ma_user_progress
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
drop policy if exists ma_user_progress_delete_own on public.ma_user_progress;
create policy ma_user_progress_delete_own on public.ma_user_progress
  for delete to authenticated using ((select auth.uid()) = user_id);

create table if not exists public.ma_project_workspaces (
  user_id uuid not null references auth.users(id) on delete cascade,
  project_id text not null check (length(project_id) between 1 and 100),
  project_name text not null,
  payload jsonb not null,
  updated_at timestamptz not null default now(),
  primary key (user_id, project_id)
);
alter table public.ma_project_workspaces enable row level security;
drop policy if exists ma_project_workspaces_select_own on public.ma_project_workspaces;
create policy ma_project_workspaces_select_own on public.ma_project_workspaces
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists ma_project_workspaces_insert_own on public.ma_project_workspaces;
create policy ma_project_workspaces_insert_own on public.ma_project_workspaces
  for insert to authenticated with check ((select auth.uid()) = user_id);
drop policy if exists ma_project_workspaces_update_own on public.ma_project_workspaces;
create policy ma_project_workspaces_update_own on public.ma_project_workspaces
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
drop policy if exists ma_project_workspaces_delete_own on public.ma_project_workspaces;
create policy ma_project_workspaces_delete_own on public.ma_project_workspaces
  for delete to authenticated using ((select auth.uid()) = user_id);

grant select, insert, update on public.ma_profiles to authenticated;
grant select, insert, update, delete on public.ma_user_progress to authenticated;
grant select, insert, update, delete on public.ma_project_workspaces to authenticated;
