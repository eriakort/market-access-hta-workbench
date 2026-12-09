# Market Access & HTA Workbench — Independent Review and Upgrade Roadmap

**Prepared:** December 2026
**Scope:** Review the current app against what HEOR / Market Access employers and payers actually demand, then specify upgrades.
**Status of current build:** verified. `pytest` → **91 passed** on Python 3.10/3.12 (see `tests/`).

---

## 1. Method

1. **Code review** of the whole repository: `app.py` (~1,100 lines), `ma/` (`ui.py`, `interview.py`, `quiz.py`, `progress.py`, `pages/`), `data/*.csv` (4 files), `tests/` (8 files).
2. **Demand-side research** — live job postings, hiring commentary and competency frameworks:
   - Amgen, *Senior Manager, Obesity and Related Conditions Coverage and Value Strategy* (US, remote, posted Oct 2026, $144,225–195,129) — read in full. Notably the closest live analogue to this app's focus drug (tirzepatide/obesity).
   - Boehringer Ingelheim *Market Access Manager*; Merck *Director, Market Access* (HIV/vaccines).
   - UK market commentary: market access named one of the most competitive hiring segments in UK life sciences (2026 recruitment outlook); GLP-1 pipeline cited as the biggest demand driver of the 2026 hiring cycle across commercial/medical/regulatory functions.
   - ISPOR **HEOR Competencies Framework** and **Top 10 HEOR Trends** (horizon-scanning resource).
   - Tirrell et al., *"Accessing the risks"* (Health Policy, 2026) — mixed-methods study of how market access teams manage HTA uncertainty under ISO 31000.
3. **Artefact and rule research** — what the deliverables actually look like:
   - **AMCP Format for Formulary Submissions v5.0** (2024): dossier structure, Appendix A pre-approval information exchange (PIE), PIE Act (Dec 2022), digital therapeutics, RWE.
   - **NICE**: thresholds raised to **£25,000–£35,000 per QALY** (in force from April 2026, PMG36 updated) — the app already models the severity modifier, but the threshold data needs to reflect this.
   - **EU HTA Regulation (2021/2282)**: Joint Clinical Assessment live for oncology and ATMPs from 12 Jan 2025, further waves after.
4. **AI-in-HEOR research** — ELEVATE-GenAI reporting guideline (Fleurence et al., *Value in Health*, 2025) and a 2025 scoping review of AI in HEOR output.
5. **Learning-science research** — spacing + retrieval practice (Carpenter, Pan & Butler, 2022 review), transfer-of-learning evidence (Butler, 2010).

Sources are listed in §9.

---

## 2. What the app is today (verified inventory)

| Module | What it does | Assessment |
|---|---|---|
| Interview Prep Hub | 8 timed cases (Pharma / Consultancy / Payer-HTA), prep timer, model outlines, pitfalls, 5-part rubric (1–4 scale), question bank with Leitner boxes, JSON progress export/import | **Strongest asset.** Rare in the market: it is a *practice* tool, not a reading list. |
| Policy Radar | Sourced quiz + flashcards (US, UK, DE, FR, EU) | Good provenance discipline; content surface is narrow (see §4.1). |
| HTA Comparator | 9 payer systems side by side: status, eligibility, thresholds, restrictions | Good. Static table — no decision task attached. |
| Price Threshold & ICER | ICER vs country benchmarks, NICE severity modifier (×1.2/×1.7 from absolute/proportional shortfall), solve-for-discount and max net price | Deterministic only. No uncertainty. |
| BIM Simulator | Near-term budget impact / PMPM, uptake, discounts, cost offsets | Useful; not linked to the ICER or to GTN. |
| ERP Cascade | External reference pricing domino effects with per-country rules table | Genuinely differentiated; few commercial tools teach this interactively. |
| Launch Sequencing Sketch | Heuristic ordering of markets | **Thinnest module.** |
| EU JCA & PICO Scoping | Sourced JCA brief + PICO consolidation simulator | Ahead of the market. Most professionals are still learning this. |
| Payer Objection Simulator | Rule-based practice on common HTA challenges | Right instinct, shallow: no negotiation state, no scoring, no follow-ups. |

**Engineering quality is above typical prototype level** and should be preserved:

- All policy numbers live in CSV with `source_title`, `source_url`, `status_as_of`, `last_verified`, `verified` — plus a startup validation gate and a 180-day staleness flag. This is the app's real moat; almost no competitor learning tool has it.
- Shared design system in `ma/ui.py` with WCAG-AA-checked tones.
- 91 tests including a smoke test that renders every module, currency and ERP regression coverage, and data-file format/source validation.
- Calculation transparency: everything editable, nothing hidden.

---

## 3. What the market actually asks for (evidence)

### 3.1 The live Amgen posting is the single best specification available

It is a US payer coverage + value-strategy role for **obesity**, i.e. exactly this app's therapeutic area. Distilled, it asks the candidate to:

- Own the **integrated US coverage strategy** across commercial, Medicare and Medicaid, including payer segmentation and account priorities.
- Define the **desired coverage and utilisation-management position**: formulary tier, prior authorisation, step therapy, reauthorisation, quantity limits, clinical criteria — and assess patient-journey and business implications.
- Run **PA/UM analysis**: criteria benchmarking, documentation burden, patient-flow impact, approval/denial patterns, administrative friction, alternative policy scenarios.
- Hand **approved coverage, PA, step and reauthorisation assumptions to the Pricing Lead for gross-to-net (GTN) and contract modelling**, and "explain changes and uncertainty without transferring ownership of the access analysis."
- Lead the **US payer value story** and customer-specific value communication, connecting clinical profile, burden of disease, health-economic evidence, patient experience and **affordability** to payer decision needs.
- Build and govern **payer-facing materials**: value dossiers, payer presentations, **objection handlers**, coverage resources, FAQs, training content, account-planning aids.
- Lead **payer/employer/market research** to test coverage barriers, evidence needs, benefit-management expectations and value messages.
- Partner with HEOR/RWE on **evidence priorities and evidence gaps**.
- Track **access KPIs** by segment and customer; diagnose barriers from formulary, claims, field and customer insight.
- **Present concise coverage, evidence and value recommendations**, making dependencies, uncertainties and decisions explicit.
- Preferred: knowledge of **pharmacy vs medical benefit**, formulary decision-making, PA/step/reauthorisation, benefit design, access operations; ability to interpret trials, RWE and economic analyses; compliant materials and field pull-through.

### 3.2 What the wider market adds

- **Tooling** that recurs in HEOR analyst roles: TreeAge Pro or Excel/VBA cost-effectiveness models, probabilistic sensitivity analysis, systematic review, dossier production.
- **HTA submission craft** per body: NICE reference case, G-BA/AMNOG (added-benefit, appropriate comparator), HAS (ASMR), AIFA, CDA-AMC, SMC, PBAC.
- **Uncertainty management as a named skill**: the 2026 Health Policy study frames HTA navigation explicitly as risk management (ISO 31000) — i.e. identifying, quantifying, communicating and mitigating access risk.
- **Negotiation** as a distinct capability: global value story, local route to access; payer negotiation courses are now a standard offering.
- **AI literacy with governance**: ELEVATE-GenAI (2025) exists precisely because HEOR teams now use LLMs in reviews and dossiers and need reporting standards; AI output in HEOR is growing fast while the field debates whether it is "faster but not truer".
- **Global demand**: postings are as likely to be Taipei, Dubai or Riyadh as Basel or Philadelphia — the competency core travels, the payer mechanics do not.

### 3.3 Requirement → current app coverage

Scoring: ✅ covered, ◐ partial, ✗ missing. "Weight" reflects how often the requirement appears in the postings reviewed.

| # | Requirement (from postings/frameworks) | Weight | Coverage | Where |
|---|---|---|---|---|
| 1 | Explain ICER vs threshold and defend a price | High | ✅ | ICER Calculator |
| 2 | Budget impact / affordability narrative | High | ✅ | BIM Simulator |
| 3 | Cross-market HTA mechanics | High | ✅ | HTA Comparator, JCA module |
| 4 | EU JCA / PICO consolidation | Medium (rising) | ✅ | JCA module |
| 5 | External reference pricing | Medium | ✅ | ERP Cascade |
| 6 | Structured case interview performance | High | ✅ | Interview Prep Hub |
| 7 | **US payer coverage & UTM design** (tier, PA, step, reauth, QL, criteria) | Very high | ✗ | — |
| 8 | **GTN / rebate / contract modelling** (WAC→net, 340B, Medicaid best price, Part D, IRA MFP) | Very high | ✗ | — |
| 9 | **Value dossier production** (GVD / AMCP 5.0, incl. PIE) | Very high | ✗ | — |
| 10 | **Payer value story + objection handlers as artefacts** | High | ◐ | Objection simulator (no artefact) |
| 11 | **Uncertainty quantification** (PSA, tornado, CEAC, scenario, DSA) | Very high | ✗ | — |
| 12 | **Model structure** (Markov / partitioned survival, extrapolation, validation) | Very high | ✗ | — |
| 13 | **Evidence synthesis** (search strategy, PRISMA, ITC/NMA feasibility) | High | ◐ | PICO scoping only |
| 14 | **RWE design & bias** (target trial emulation, confounding, immortal time) | High | ✗ | — |
| 15 | **Negotiation / contracting** (ZOPA, BATNA, outcomes-based agreements) | High | ✗ | — |
| 16 | **Market-specific submission writing** (NICE/G-BA/HAS/AIFA/AMCP) | High | ◐ | Comparator only |
| 17 | **Access KPI / performance analytics** | Medium | ✗ | — |
| 18 | **AI-assisted work with governance** | Rising | ✗ | — |
| 19 | **Self-assessment against a competency framework** | Medium | ✗ | — |
| 20 | Portfolio of produced artefacts for interviews | Medium | ✗ | — |

**Headline:** the app is excellent on **analytic fundamentals (1–6)** and nearly empty on **access operations, evidence craft, contracting and artefacts (7–20)** — which is precisely where the postings concentrate. That is the upgrade thesis: *keep the calculators, add the job.*

---

## 4. Findings against the existing code

### 4.1 Content depth and freshness risks

- **Policy Radar** is the only place with source-dated content, and it covers five systems. France, Italy, Spain, Ireland and Canada appear in the Comparator but have no quiz content — learners can read them but not be tested on them.
- **NICE threshold change (April 2026, £25k–35k)** must be reflected in `data/thresholds.csv` and in the quiz, otherwise the app teaches a superseded reference case. Verify `last_verified` on every threshold row.
- **EU JCA waves**: oncology + ATMPs from Jan 2025, with later tranches. The brief in `data/jca_facts.csv` should state which wave a product falls into, because that is the decision professionals actually face.
- **US content is the weakest relative to demand.** No IRA negotiated-price/MFP mechanics, no Part D redesign, no 340B, no Medicaid best price, no PIE. These dominate US market-access interviews.
- **Tirzepatide-only** means every case inherits one archetype (chronic, high-prevalence, huge budget impact, obesity politics). Rare disease, oncology and ATMP archetypes behave completely differently (severity modifier, CDF, outcomes-based agreements, small-population evidence).

### 4.2 Learning design

- Spaced repetition is implemented (Leitner, `MAX_BOX = 3`) but **only for interview questions**. Calculations, thresholds and policy facts are not in the review queue, so the highest-decay knowledge — numbers — is the least rehearsed.
- The **5-part rubric** is good, but there is no **calibration**: no model answer to compare against, no scoring consistency check, no record of which rubric dimension is systematically weakest. `progress.record_case` stores scores but nothing aggregates them into a diagnosis.
- **No interleaving**: modules are siloed. Real work interleaves price → payer → evidence → contract. There is no session that forces that.
- **No transfer task**: retrieval practice improves transfer only when learners are made to apply knowledge to novel scenarios; the app mostly asks for recall and single-number solves.
- **Objection Simulator is single-turn** — no follow-up, no state, no consequence. Payer conversations are multi-turn and adversarial; that is the skill being hired.
- **No writing practice.** Every hire is judged on written artefacts (dossier sections, value story, objection handler, one-page recommendation). The app produces no prose and gives no feedback on prose.

### 4.3 Engineering opportunities

- Model logic lives inside `app.py` render functions; it is testable only through the smoke test. Extracting to `ma/model.py` would let golden-file tests lock ICER/BIM/ERP numerics and enable a model-reuse layer for the new modules.
- No export of anything except interview progress JSON. Adding CSV/XLSX export of model outputs and Markdown export of artefacts turns practice into portfolio.
- No deployment configured. A learning tool that requires `streamlit run` locally will be used once. **Deploy it.**
- Progress is per-session JSON with no cross-module schema. Extending `ma/progress.py` to a single versioned state (with migration) is the prerequisite for a dashboard, daily queue and competency tracking.

---

## 5. Upgrade roadmap

Priorities are set by **job-market weight ÷ effort**. Effort is engineering time for one competent developer.

### P0 — do next (highest interview value per day of work)

**P0.1 Deploy the app + add a Capability Dashboard** — *0.5 day*
Streamlit Community Cloud or the AppJet deployment; public URL; then a home dashboard showing per-module mastery, staleness count, review queue size and "next best action". Rationale: nothing else matters if the tool isn't reachable in a browser tab.
*Accept:* URL live; dashboard renders from `ma/progress.py` state; smoke test extended.

**P0.2 US Payer Coverage & UTM Lab** — *3–4 days* — closes gap #7, the single biggest gap
New `ma/pages/coverage_lab.py` + `data/payer_universe.csv` (segment, archetype, benefit type, typical tier, PA/step norms, source + dates). Learner designs a coverage position for a product in a chosen segment: tier, PA criteria (free-text with required elements), step therapy, quantity limits, reauthorisation interval, site of care. The app then:
- scores the position against a rules table (e.g. PA criteria missing documented diagnosis → flag; step-through requirement incompatible with label → flag),
- computes patient-flow consequences (eligible → prior-auth submitted → approved → persistent at 6/12 months) with editable approval/abandonment rates,
- estimates administrative burden (forms × volume × minutes) and surfaces the trade-off against net cost,
- asks for a 150-word coverage rationale, then shows a model rationale.
*Accept:* deterministic tests for the flow maths; archetype rules unit-tested; state persists.

**P0.3 Gross-to-Net & Contracting Waterfall** — *2–3 days* — closes gap #8
`ma/pages/gtn.py`: WAC → invoice price → statutory discounts (Medicaid best price, 340B, IRA MFP where applicable) → commercial rebates by tier → copay support → chargebacks → net price and GTN %. Side-by-side scenarios (with/without contract, with/without outcomes-based rebate). Explicitly teach *why* the Pricing Lead needs coverage assumptions (the Amgen posting makes this a named hand-off).
*Accept:* waterfall reconciles to net price within tolerance; scenario table exported as CSV; unit tests on each lever.

**P0.4 Uncertainty Engine (PSA) bolted onto the ICER module** — *2 days* — closes gap #11
Extract ICER/BIM maths into `ma/model.py`; add distributions for each input (cost, utility, event rates), run 5,000 iterations, output **scatter plot, CEAC, tornado (deterministic sensitivity)** and "probability cost-effective at threshold X". This is the difference between "can compute an ICER" and "can defend one" — and it is the standard expectation in HEOR analyst postings.
*Accept:* PSA reproducible under a fixed seed; CEAC monotonic; golden-file test pins the point estimate.

**P0.5 Multi-turn Payer Objection & Negotiation Simulator** — *3 days* — closes gaps #10 and #15
Replace the rule-based single-turn simulator with a stateful conversation: payer archetype (budget-maximiser, clinical-evidence sceptic, political-risk payer), opening position, your move (evidence / price / contract / restriction), payer counter derived from a rules table plus remaining-evidence budget. Track ZOPA, concessions, and whether the final position is contractible. Score on evidence use, concession discipline, affordability framing and clarity. Add an **outcomes-based agreement designer** (rebate trigger, measurement window, data source, admin burden, gaming risk).
*Accept:* scripted deterministic conversations replay in tests; scoring is reproducible; no LLM required for the core path.

**P0.6 Artefact Builder: GVD / AMCP 5.0 / Payer Value Deck** — *2–3 days* — closes gaps #9 and #20
`ma/pages/artefacts.py` + `data/dossier_sections.csv` (AMCP 5.0 and GVD section list, with per-section required elements, plus PIE appendix). Learner drafts each section (short form), the app scores completeness against required elements, flags missing evidence and produces an **evidence-gap register**. Export the whole artefact as Markdown — an interview portfolio item.
*Accept:* completeness scoring unit-tested; Markdown export round-trips; PIE section enforces pre-approval framing.

**P0.7 Fix the content base** — *1 day*
Refresh `data/thresholds.csv` for the £25k–35k NICE thresholds; add US policy rows (IRA MFP, Part D redesign, 340B, Medicaid best price, PIE Act); add JCA wave field; extend Policy Radar to the 4 markets currently uncovered. Every new row carries source + `last_verified`.
*Accept:* startup validation passes; staleness dashboard shows zero overdue rows in the touched files.

### P1 — the differentiators

**P1.1 Markov cohort model builder** — *4–5 days* — gap #12
Visual state/transition editor (3–6 states), cycle length, half-cycle correction, discounting per market, outputs: cost, QALYs, ICER, per-cycle table. Include a **model validation checklist** self-audit (Philips/AdViSHE-style: structure, data, extrapolation, consistency, transparency) with scoring — this is a skill rarely taught and heavily probed in interviews.

**P1.2 Evidence Synthesis Lab** — *3–4 days* — gap #13
PICO → search-strategy builder (Boolean/MeSH with feedback), PRISMA flow reconciliation (records → screened → included, with arithmetic checks), then an **ITC feasibility triage**: given a trial table, decide whether a naive comparison, MAIC or NMA is defensible, and justify it. Include a simplified NMA trainer on toy data (network graph + inconsistency warning).

**P1.3 RWE Design & Bias Lab** — *3–4 days* — gap #14
Scenario: emulate a target trial from claims. Learner picks eligibility, index date, comparator, outcome, adjustment set. App injects classic pitfalls and shows the bias direction (immortal time, prevalent-user, confounding by indication, informative censoring) plus the STaRT-RWE-style checklist result.

**P1.4 Submission Writing Mode (per market)** — *4 days* — gap #16
For each of NICE / G-BA / HAS / AIFA / CDA-AMC / SMC / AMCP: a 3-part prompt (position, evidence, ask) with market-specific constraints (reference case, appropriate comparator, ASMR scale, added-benefit categories), rubric-scored against a model answer, with the key differences surfaced. This is the module that makes the app feel like job training rather than exam prep.

**P1.5 Competency Framework Self-Assessment + auto-curriculum** — *2 days* — gap #19
`data/competencies.csv` built from the ISPOR HEOR Competencies Framework statements (ingest the published list; do not paraphrase from memory). 1–4 self-rating, then the app maps weak statements to modules and generates a 4-week plan with daily 15-minute review blocks that **interleave** modules and pull all numeric facts into one Leitner queue (extends `ma/progress.py`).

**P1.6 AI feedback layer with governance** — *2–3 days* — gap #18
Optional, provider-agnostic critique of written answers against the rubric, with strict guardrails: no new facts, must cite only the app's sourced data rows, refusal when evidence is absent, and an **ELEVATE-GenAI-style disclosure block** on any AI-assisted artefact (model, version, prompt, human review). Deterministic rule-based feedback remains the default so the app works offline.

**P1.7 Access KPI dashboard** — *1–2 days* — gap #17
Toy dataset (formulary wins/losses, PA approval rate, time-to-fill, abandonment, net price by segment) with diagnostic prompts: "which barrier explains the dip?" Learners practise reading access performance, not just computing it.

### P2 — depth and reach

- **P2.1 Product archetypes**: add a rare-disease and an oncology/ATMP case pack so severity modifiers, CDF, small-N evidence and outcomes-based agreements get practised. Keep tirzepatide as the flagship (it matches live hiring demand) but stop being single-archetype.
- **P2.2 Launch readiness** (replaces/absorbs Launch Sequencing Sketch): sequencing + ERP + BIM + capacity + payer-mix in one decision, with a scored recommendation.
- **P2.3 Market shaping & early access**: managed access, patient access schemes, named-patient/compassionate use, pre-launch PIE timing.
- **P2.4 Cohort/team mode**: facilitator dashboard, shared cases, calibration of raters (inter-rater agreement on the rubric) — turns this into something a university or an access team could adopt.
- **P2.5 Regional packs**: EU-accession/CEE, GCC, APAC, LATAM payer mechanics, since the postings are global even if the frameworks are not.
- **P2.6 Portfolio export**: one PDF/Markdown bundle of every artefact produced (coverage rationale, GTN model, GVD sections, submission answers, PSA output) — a tangible interview asset.

### Trim list

- **Launch Sequencing Sketch**: too thin to keep as-is; fold into P2.2.
- **Standalone flashcard view in Policy Radar**: keep the data, retire the separate UI once the unified review queue (P1.5) exists.
- Avoid adding more single-number calculators; the market already assumes those. The gap is judgement, artefacts and uncertainty.

---

## 6. Cross-cutting design principles for the upgrades

1. **Every number keeps a source and a date.** Extend the existing `source_title` / `last_verified` / `verified` discipline to *all* new content (payer norms, dossier sections, competencies, KPI benchmarks). Add a **Staleness Dashboard** that lists every row older than 180 days, by file — this is a genuine differentiator and it is already 80% built.
2. **Deterministic core, optional intelligence.** All scoring must work offline and reproducibly; AI is an additive critique layer with disclosure, never the source of truth.
3. **Extract maths from UI.** `ma/model.py` + golden-file tests before adding PSA, Markov and GTN, so the new numbers are as trustworthy as the old ones.
4. **One versioned learner state.** Extend `ma/progress.py` (schema version bump + migration from the current JSON) to cover all modules; keep export/import.
5. **Practice produces artefacts.** Every module should end with something exportable. That is what converts practice into hireability.
6. **Interleave and calibrate.** Ask for confidence before revealing correctness; report calibration error. Diagnose rubric dimensions, not just totals.

---

## 7. Suggested sequence (6 weeks, part-time)

| Week | Deliverable |
|---|---|
| 1 | P0.1 deploy + dashboard; P0.7 content refresh; `ma/model.py` extraction with golden tests |
| 2 | P0.4 PSA engine; P0.2 Coverage & UTM Lab (core flow) |
| 3 | P0.3 GTN waterfall; finish P0.2 scoring and rationale |
| 4 | P0.5 negotiation simulator; P0.6 artefact builder |
| 5 | P1.1 Markov builder + validation checklist; P1.5 competency self-assessment |
| 6 | P1.2 or P1.4 (choose by target role: consultancy → evidence synthesis; pharma → submission writing) |

**Success measures:** the app should let a learner (a) produce 5 interview-grade artefacts, (b) answer the 20 most common access interview questions under time pressure, (c) explain and defend a price under uncertainty, (d) design a coverage position and its PA criteria, and (e) trace every number they used to a dated source.

---

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Payer norms and thresholds drift (NICE changed thresholds in 2026) | Source-dated rows + staleness dashboard + quarterly review checklist |
| Feature sprawl (the app already has 10 modules) | P0 set is strictly what postings ask for; retire thin modules rather than adding more |
| AI layer hallucinating payer rules | Grounding restriction: AI may only cite app data rows; deterministic path is default; ELEVATE-GenAI disclosure |
| Regulatory/compliance nuance (PIE, promotional boundaries) | Present as "frameworks to reason with", label simplifications explicitly — the app already does this for ERP defaults; keep that honesty |
| Effort | P0 alone (~2 weeks) closes the four highest-weight gaps; P1 is optional depth |

---

## 9. Sources

**Job postings and hiring**
- Amgen — Senior Manager, Obesity and Related Conditions Coverage and Value Strategy, US Remote, posted Oct 2026 (careers.amgen.com).
- Boehringer Ingelheim — Market Access Manager (jobs.boehringer-ingelheim.com).
- Merck — Director, Market Access (jobs.merck.com/us/en/hh-market-access).
- 2026 life-sciences hiring outlook commentary (EPM Scientific); UK life-sciences recruitment outlook (LinkedIn, 2026) — market access as a competitive segment; GLP-1 as the cycle's demand driver.

**Frameworks and good practice**
- ISPOR — HEOR Competencies Framework (ispor.org/heor-resources/heor-competencies-framework).
- ISPOR — Top 10 HEOR Trends (horizon scanning).
- ISPOR — Good Practices Reports.
- AMCP — Format for Formulary Submissions v5.0 (2024), incl. Appendix A PIE; PIE Act (Dec 2022).
- ELEVATE-GenAI — reporting guideline for LLM use in HEOR (Fleurence et al., *Value in Health*, 2025).

**Policy and HTA**
- NICE — Changes to NICE's cost-effectiveness thresholds (£25,000–£35,000 per QALY, from April 2026); NICE manual PMG36.
- European Commission — Joint Clinical Assessments for medicinal products (Regulation (EU) 2021/2282); oncology and ATMPs from 12 Jan 2025.
- Tirrell et al., "Accessing the risks: a mixed methods study of risk management in HTA", *Health Policy*, 2026.

**Learning science**
- Carpenter, Pan & Butler (2022), *The science of effective learning with spacing and retrieval practice*.
- Butler (2010), *Repeated testing produces superior transfer of learning relative to repeated studying*.

**AI in HEOR**
- Scoping review of AI in HEOR output (2025) — AI share of indexed HEOR output rising sharply; "faster but not truer" framing.

*Note: policy content in this app must be re-verified against the primary source before being presented as current. The roadmap above is deliberately written so that staleness is visible rather than assumed away.*
