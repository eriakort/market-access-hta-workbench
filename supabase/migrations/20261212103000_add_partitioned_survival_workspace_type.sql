-- Allow the oncology partitioned-survival module to use the existing
-- account-owned modelling workspace table. Existing rows remain valid.
alter table public.ma_model_workspaces
  drop constraint if exists ma_model_workspaces_model_type_check;

alter table public.ma_model_workspaces
  add constraint ma_model_workspaces_model_type_check
  check (model_type in (
    'cost_effectiveness',
    'markov',
    'psa',
    'budget_impact',
    'partitioned_survival'
  ));
