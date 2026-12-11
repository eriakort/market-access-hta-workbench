# Guided HEOR Project Studios

The five Big Projects are now structured as guided project studios. Each project uses the same auditable 12-work-product framework:

1. Decision problem and scope
2. PICO and clinical evidence
3. Conceptual model and pathway
4. Structural assumptions and rationale
5. Parameter and evidence register
6. Model implementation and reproducibility
7. Base-case results
8. Uncertainty and scenario analysis
9. Model QA and validation log
10. Decision and affordability interpretation
11. Executive recommendation / payer memo
12. Independent defence and reflection

A work product counts as drafted once it contains at least 40 non-whitespace characters. This is a workflow completeness gate only; it is not an assessment of methodological correctness, evidence certainty or professional competency.

## Review rubric

Learners self-review four domains on a 1–4 scale: decision quality, evidence quality, technical quality and interpretation quality. The interface explicitly labels these as self-ratings. Reviewer feedback and a reflection prompt can be captured alongside the work products.

## Portability and persistence

A workspace can be exported to versioned JSON and restored later. Imports are validated for schema version, project identity, known deliverable keys, text types and rubric rating ranges. Each project is isolated by a stable project identifier. Workspaces are automatically saved to the signed-in user's account in the `ma_project_workspaces` table, protected by Row Level Security. JSON export/import remains available as a portable backup. See [account authentication and setup](account-authentication.md). This batch intentionally does not invent an authentication or account-ownership model where the application has not configured one.

## Evidence integrity

The evidence register work product asks learners to document the parameter, value, unit, source, population, date, transformation, uncertainty and applicability. Model process completion must not be interpreted as evidence certainty. Project briefs remain teaching scenarios and should be supported by primary appraisal documents and cited evidence in learner submissions.
