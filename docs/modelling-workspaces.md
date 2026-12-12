# Saved modelling workspaces

The modelling workspace layer provides versioned, account-owned scenario storage for the CEA, Markov, PSA and budget-impact modules. Each workspace contains a stable ID, module type, name, editable input snapshot, assumptions, source notes and timestamps. Inputs are JSON-validated, finite-number-only and limited to 500 KB.

Signed-in workspaces are stored in `ma_model_workspaces`; row-level security restricts every operation to `auth.uid() = user_id`. Guests may work with temporary session-only scenarios and export/import JSON, but guest mode never calls Supabase. Workspace data is separate from the existing progress and HEOR project-studio tables.

The first integration exposes save/reopen/rename/duplicate/delete and portable JSON backup in the cost-effectiveness model. The same persistence contract supports Markov, PSA and BIM integrations in subsequent page-specific batches; it does not claim that every modelling screen has already been wired to saved workspaces.

A saved input snapshot is not a validated model, evidence register or reproducible submission by itself. Learners should document source provenance, structural assumptions, parameter distributions, perspective, currency, time horizon and model limitations. Outputs should be recalculated from inputs when reopened rather than trusted as stored results.

Apply the SQL migration in this PR to the selected shared Supabase project before deploying the account persistence path. It creates only the Market Access table and does not change global Auth settings or unrelated tables.
