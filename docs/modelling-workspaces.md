# Saved modelling workspaces

The modelling workspace layer provides versioned, account-owned scenario storage for the CEA, Markov, PSA and budget-impact modules. Each workspace contains a stable ID, module type, name, editable input snapshot, assumptions, source notes and timestamps. Inputs are JSON-validated, finite-number-only and limited to 500 KB.

Signed-in workspaces are stored in `ma_model_workspaces`; row-level security restricts every operation to `auth.uid() = user_id`. Guests may work with temporary session-only scenarios and export/import JSON, but guest mode never calls Supabase. Workspace data is separate from the existing progress and HEOR project-studio tables.

CEA, Markov cohort modelling, PSA and Budget Impact Modelling now expose save, reopen/recalculate, rename, duplicate, delete, and portable JSON import/export. Markov snapshots include editable state costs/utilities and both transition matrices; PSA snapshots include base-case inputs, parameter-uncertainty settings, simulation count and random seed; BIM snapshots include market, population, uptake, pricing and cost-offset assumptions. Workspaces restore inputs before widgets render, then recalculate outputs.

A saved input snapshot is not a validated model, evidence register or reproducible submission by itself. Learners should document source provenance, structural assumptions, parameter distributions, perspective, currency, time horizon and model limitations. Outputs should be recalculated from inputs when reopened rather than trusted as stored results.

The original `ma_model_workspaces` table migration has been applied and verified in the selected shared Supabase project. The partitioned-survival module adds one follow-up migration to extend the existing `model_type` check constraint; apply `20261212103000_add_partitioned_survival_workspace_type.sql` before saving partitioned-survival workspaces. This migration changes only the allowed module discriminator on the existing HEMA Workbench table; it does not change RLS, ownership policies, global Auth settings or unrelated tables.


## Module-specific snapshot behaviour

- **Markov:** Saves the editable state table, treatment and comparator transition matrices, cycle settings, starting states and willingness-to-pay threshold. Reopening restores the editor data and recalculates cohort traces and incremental results.
- **PSA:** Saves all base-case parameters, willingness-to-pay threshold, simulation count and seed. Reopening reruns the probabilistic analysis using the saved seed for reproducibility.
- **Budget Impact:** Saves the market/currency context, covered lives, epidemiology and eligibility assumptions, treated rate, market-specific list price, confidential discount, uptake path and cost-offset assumption. The displayed budget and PMPM results are recalculated.
- **Guest mode:** Uses session-only storage and never writes to Supabase. Export JSON before ending the session.


For PSA distribution assumptions, Monte Carlo precision, limitations and Markov validation rules, see [Model validation, PSA uncertainty and reproducibility](model-validation-and-psa.md).
