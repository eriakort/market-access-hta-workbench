-- User-owned saved CEA, Markov, PSA and BIM modelling scenarios.
create table if not exists public.ma_model_workspaces (
  user_id uuid not null references auth.users(id) on delete cascade,
  workspace_id text not null,
  model_type text not null check (model_type in ('cost_effectiveness','markov','psa','budget_impact')),
  name text not null check (char_length(name) between 1 and 100),
  payload jsonb not null check (jsonb_typeof(payload) = 'object'),
  schema_version integer not null default 1 check (schema_version = 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (user_id, workspace_id)
);
alter table public.ma_model_workspaces enable row level security;
drop policy if exists ma_model_workspaces_select_own on public.ma_model_workspaces;
create policy ma_model_workspaces_select_own on public.ma_model_workspaces
  for select to authenticated using (auth.uid() = user_id);
drop policy if exists ma_model_workspaces_insert_own on public.ma_model_workspaces;
create policy ma_model_workspaces_insert_own on public.ma_model_workspaces
  for insert to authenticated with check (auth.uid() = user_id);
drop policy if exists ma_model_workspaces_update_own on public.ma_model_workspaces;
create policy ma_model_workspaces_update_own on public.ma_model_workspaces
  for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists ma_model_workspaces_delete_own on public.ma_model_workspaces;
create policy ma_model_workspaces_delete_own on public.ma_model_workspaces
  for delete to authenticated using (auth.uid() = user_id);
revoke all on public.ma_model_workspaces from anon, authenticated, public;
grant select, insert, update, delete on public.ma_model_workspaces to authenticated;
