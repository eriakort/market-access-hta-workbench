"""Interview Prep Hub content: case cards, scoring rubric and question bank.

Cases are rehearsal exercises built on the app's own (sourced) data. Where a
case gives numbers that are not in the data files, they are labelled as
illustrative case assumptions, the way an interview case would give them.
"""

PATHS = ["All paths", "Pharma", "Consultancy", "Payer / HTA"]

RUBRIC = [
    ("structure", "Structure", "A clear framework stated up front and followed through."),
    ("payer", "Payer perspective", "Answers what the payer actually decides on in that market: threshold, budget, added benefit, law."),
    ("numbers", "Quantification", "Key numbers calculated, sanity-checked and rounded sensibly."),
    ("recommendation", "Recommendation", "A clear decision, with its conditions and its main risk."),
    ("communication", "Communication", "Concise, explains trade-offs, handles a challenge calmly."),
]
RUBRIC_LEVELS = {1: "1 · Missing", 2: "2 · Partial", 3: "3 · Solid", 4: "4 · Strong"}

CASES = [
    {
        "id": "launch-eng-de",
        "title": "Launch an obesity drug in England and Germany",
        "paths": ["Pharma"],
        "prep": 30, "present": 10,
        "brief": "You lead market access for a GLP-1/GIP obesity medicine. The European leadership team asks: "
                 "what access can we realistically get in England and Germany in the first two years, and what does "
                 "that mean for price?",
        "data": [
            "HTA comparator rows for England (NICE) and Germany (G-BA).",
            "Price & ICER calculator defaults: 0.8 QALYs, £30,000 drug cost at list, £25,000/QALY at a 25% discount.",
            "Budget impact defaults for a 1-million-life population.",
        ],
        "modules": ["hta", "icer", "bim"],
        "outline": [
            "Frame it as two different problems: England is a value-and-affordability negotiation; Germany is a legal exclusion.",
            "England: show where the ICER sits against £25–35k and the discount needed; flag that budget impact drives NICE's "
            "funding variation and phased rollout, so propose an eligible population and a stopping rule.",
            "Germany: the weight-management indication is excluded from statutory cover by §34 SGB V, so AMNOG pricing is not "
            "the lever. Access comes via the type 2 diabetes indication, self-pay, or policy change on §34.",
            "Price corridor: the German price is widely referenced, so the T2D price and the obesity price strategy are linked.",
            "Recommendation: launch England with a confidential discount and a phased population; treat Germany as a policy "
            "and evidence programme, not a launch. Main risk: budget impact forcing slower rollout.",
        ],
        "pitfalls": [
            "Treating Germany as a price negotiation when the indication is excluded by law.",
            "Quoting an ICER without the budget impact that actually drives NHS England's phasing.",
        ],
    },
    {
        "id": "amnog-no-benefit",
        "title": "Defend the price after a 'no added benefit' AMNOG decision",
        "paths": ["Pharma"],
        "prep": 20, "present": 10,
        "brief": "The G-BA has just rated your new oncology medicine 'no added benefit proven' against its appropriate "
                 "comparator, which is still patent-protected. The country manager asks what this means for price and "
                 "what you can do now.",
        "data": [
            "AMNOG has six benefit categories: major, considerable, minor, non-quantifiable, no added benefit, less benefit.",
            "Guardrail (GKV-FinStG 2022): with no added benefit against a patented comparator, the negotiated price must give "
            "annual therapy costs at least 10% below the comparator's.",
        ],
        "modules": ["pricing", "erp"],
        "outline": [
            "Diagnose why: wrong comparator (zVT) choice, subgroup split, immature endpoints, or evidence quality.",
            "Price consequence: the guardrail sets a ceiling at least 10% below the patented comparator's annual cost.",
            "Options: negotiate within the guardrail; consider the confidential reimbursement price option; plan a new "
            "assessment with new evidence; in extreme cases, opt out of the German market.",
            "Europe-wide effect: the German price is referenced elsewhere, so model the cascade before accepting.",
            "Recommendation with a timeline and the evidence you would generate for a reassessment.",
        ],
        "pitfalls": [
            "Arguing value in general terms instead of addressing the comparator and the evidence gap.",
            "Ignoring the referencing knock-on effect of a low German price.",
        ],
    },
    {
        "id": "size-eu5",
        "title": "Size the EU5 market for a new obesity medicine",
        "paths": ["Consultancy"],
        "prep": 20, "present": 10,
        "brief": "A client asks for the peak annual net sales potential of a new obesity medicine across France, Germany, "
                 "Italy, Spain and the UK. Structure it, state assumptions, and give a number.",
        "data": [
            "Case assumptions (illustrative round numbers for mental maths): 250 million adults across the five markets; "
            "obesity prevalence 20%; 30% diagnosed and engaged; 10% of those treated with a medicine at peak; "
            "net price €2,000 per patient-year.",
            "Reimbursement status by market from the HTA comparator (e.g. not covered for obesity in Germany or Italy).",
        ],
        "modules": ["forecast", "hta"],
        "outline": [
            "Structure: price × quantity, with quantity as a patient funnel: population → prevalence → diagnosed → treated → your share.",
            "Adjust the funnel per market for reimbursement: where obesity is not reimbursed, only self-pay demand remains.",
            "Mental maths with the case numbers: 250m × 20% × 30% × 10% = 1.5m treated patients; at €2,000 that is a "
            "€3bn class market before your share and before persistence.",
            "Then apply your share and real-world persistence (patients rarely stay on therapy all year).",
            "Sanity check against something known and state the two assumptions that move the answer most.",
        ],
        "pitfalls": [
            "Skipping reimbursement: it changes the addressable market more than prevalence does.",
            "Ignoring persistence, which can halve revenue per treated patient.",
        ],
    },
    {
        "id": "gene-sequence",
        "title": "Recommend a launch sequence for a one-time gene therapy",
        "paths": ["Consultancy", "Pharma"],
        "prep": 25, "present": 10,
        "brief": "A biotech has a one-time gene therapy with a US list price of $2.1m. In which order should it launch in "
                 "Europe and Canada, and what deal structures protect the price?",
        "data": ["ERP cascade defaults (simplified country rules).", "Mission 9 and Mission 10 set-ups."],
        "modules": ["erp", "mea"],
        "outline": [
            "Map who references whom: list prices travel through ERP, confidential discounts do not.",
            "Launch first where price is set freely or on value and is not quickly referenced; delay markets whose low price "
            "would be referenced widely.",
            "Protect the list price with confidential net deals: outcomes-based annuities fit one-time therapies.",
            "Quantify: compare two sequences in the ERP simulator and show the erosion difference.",
            "Recommendation plus the ethical and access trade-off of delaying some markets.",
        ],
        "pitfalls": [
            "Optimising price without addressing patients who wait longer in delayed markets.",
            "Forgetting that annuities shift risk to the manufacturer if real-world response is lower.",
        ],
    },
    {
        "id": "critique-model",
        "title": "Critique this cost-effectiveness model in 30 minutes",
        "paths": ["Payer / HTA"],
        "prep": 30, "present": 10,
        "brief": "As an HTA analyst you receive a company submission for an obesity medicine reporting an ICER of £24,000 "
                 "per QALY. Prepare the three to five issues you would raise with the committee.",
        "data": [
            "Case assumptions: comparator is diet and exercise only; treatment effect is assumed to persist for life after "
            "stopping treatment; utilities are mapped from a trial questionnaire; discontinuation is not modelled; "
            "lifetime horizon; 3.5% discounting.",
        ],
        "modules": ["critique", "cem", "icer"],
        "outline": [
            "Decision problem: is the comparator right? Other licensed medicines may be relevant comparators in the scope.",
            "Treatment effect after stopping: lifelong benefit after stopping is implausible; ask for waning and regain scenarios.",
            "Discontinuation: not modelling it inflates benefit and distorts costs.",
            "Utilities: check the mapping method and whether gains are double-counted with comorbidity events.",
            "What you would ask for: scenarios that would move the ICER above £35k and the company's evidence against them.",
        ],
        "pitfalls": [
            "Listing every flaw without ranking them by impact on the decision.",
            "Critiquing method without saying what would change the recommendation.",
        ],
    },
    {
        "id": "managed-access",
        "title": "Propose a managed access agreement for an uncertain oncology drug",
        "paths": ["Payer / HTA", "Pharma"],
        "prep": 20, "present": 10,
        "brief": "Overall survival data are immature and the ICER ranges from £30,000 to £55,000 depending on extrapolation. "
                 "Propose an agreement that lets patients access the drug while the uncertainty is resolved.",
        "data": ["Mission 5 and Mission 7 set-ups.", "Price & ICER calculator for the discount needed at each ICER."],
        "modules": ["mea", "icer"],
        "outline": [
            "Name the uncertainty precisely: OS extrapolation, not response rate.",
            "Choose the instrument: time-limited managed access with data collection, plus a confidential discount.",
            "Define what data will resolve it, by when, and the exit criteria if it does not.",
            "Price during the agreement versus after: show the discount that makes the plausible ICER acceptable.",
            "Risks: patients on treatment if the drug is later not recommended; administrative burden.",
        ],
        "pitfalls": [
            "Choosing an outcomes-based payment for an outcome that cannot be measured reliably in practice.",
            "No exit plan.",
        ],
    },
    {
        "id": "explain-jca",
        "title": "Explain the EU JCA to a country manager in 3 minutes",
        "paths": ["Pharma", "Consultancy", "Payer / HTA"],
        "prep": 10, "present": 3,
        "brief": "A country manager asks you, in the corridor, what the EU Joint Clinical Assessment changes for their "
                 "launch. You have three minutes.",
        "data": ["JCA in brief (sourced facts) in the EU JCA module."],
        "modules": ["jca", "itc"],
        "outline": [
            "What it is: one EU clinical assessment of relative effectiveness, currently for oncology medicines and ATMPs; "
            "orphan medicines from 2028.",
            "What it is not: pricing, reimbursement and cost-effectiveness stay national.",
            "Why it matters: the scope is a set of PICOs from all Member States, and the dossier is due within 100 days.",
            "What the affiliate should do: share national comparators early, plan local evidence, and expect national "
            "bodies to use the JCA report.",
        ],
        "pitfalls": ["Saying JCA sets prices.", "Going over time: the test is concision."],
    },
    {
        "id": "ira-pipeline",
        "title": "What does the IRA mean for our pipeline?",
        "paths": ["Pharma", "Consultancy"],
        "prep": 15, "present": 5,
        "brief": "The board asks how Medicare drug price negotiation affects the value of a small-molecule asset versus a "
                 "biologic in the pipeline.",
        "data": [
            "Small molecules become eligible 7 years after approval, biologics 11 years.",
            "The negotiated-price ceiling falls with time on market: 75%, 65% and 40% of the non-federal average "
            "manufacturer price.",
        ],
        "modules": ["pricing"],
        "outline": [
            "Explain the asymmetry: small molecules face negotiation four years earlier than biologics.",
            "Show the ceiling schedule and that the ceiling is the lower of that percentage and the current net price.",
            "Implications: launch-price strategy, indication sequencing, and Part D redesign costs (10% / 20% manufacturer "
            "discounts) on top.",
            "Recommendation for portfolio value and lifecycle planning.",
        ],
        "pitfalls": ["Forgetting that the ceiling is a maximum: negotiated prices can be lower."],
    },
    {
        "id": "rare-disease-orphan",
        "title": "Build an access strategy for a high-cost rare-disease therapy",
        "paths": ["Pharma", "Consultancy", "Payer / HTA"],
        "prep": 25, "present": 10,
        "brief": "A biotech is preparing a one-time enzyme-replacement therapy for a progressive rare disease. The pivotal trial is small and single-arm, the natural-history comparator is imperfect, and annual treatment cost is €480,000. Recommend an evidence and access strategy for Germany and France.",
        "data": [
            "Illustrative case assumptions: 180 eligible patients across both markets; treatment effect is supported by a biomarker and a short-term functional endpoint; long-term survival benefit is uncertain. The natural-history comparator is imperfect and requires careful assessment of baseline comparability.",
            "Germany: orphan-drug status can affect the AMNOG evidence pathway, but the extent of added benefit and the appropriate comparator still matter.",
            "France: ASMR assessment, hospital funding route and evidence maturity influence price and access; do not assume orphan designation guarantees a favourable ASMR."
        ],
        "modules": ["hta", "mea", "itc"],
        "outline": [
            "Separate regulatory orphan designation from HTA and reimbursement consequences; neither designation nor rarity guarantees unrestricted access.",
            "Make the evidence gap explicit: single-arm efficacy, natural-history comparability, endpoint validity, durability and survival extrapolation.",
            "Propose a feasible external-control plan with prespecified eligibility, index date, outcome definitions, confounder adjustment and sensitivity analyses; state residual bias.",
            "Build a payer proposition around disease severity, unmet need, budget impact in a very small population and the uncertainty in long-term benefit.",
            "Offer a time-limited managed access arrangement only if the registry can capture a decision-relevant endpoint, with a defined reassessment date, data owner and exit rule.",
            "Recommend a cross-market evidence core with country-specific submission strategy; do not transfer the German added-benefit conclusion directly to France."
        ],
        "pitfalls": [
            "Treating orphan designation as an automatic reimbursement or premium-price entitlement.",
            "Presenting an uncontrolled comparison as causal proof or promising survival gains not observed in the trial.",
            "Proposing an outcomes-based agreement without a measurable endpoint, data infrastructure or exit criteria."
        ],
    },
    {
        "id": "oncology-atmp-jca",
        "title": "Prepare an oncology ATMP for EU JCA and national access",
        "paths": ["Pharma", "Consultancy", "Payer / HTA"],
        "prep": 30, "present": 10,
        "brief": "A company plans to launch an autologous cell therapy for relapsed lymphoma. The pivotal study is single-arm with a high response rate but immature overall survival. Build the evidence plan for EU Joint Clinical Assessment and explain how you will support national decisions in England, Germany and Italy.",
        "data": [
            "Illustrative case assumptions: one-time treatment, high upfront acquisition cost, specialist-centre delivery and substantial manufacturing capacity constraints.",
            "EU JCA assesses relative clinical effectiveness; pricing, reimbursement, economic evaluation and implementation remain national responsibilities.",
            "Potential evidence issues: external comparator selection, treatment switching, follow-up maturity, endpoint surrogacy, centre effects and generalisability."
        ],
        "modules": ["jca", "itc", "hta", "mea"],
        "outline": [
            "Start with the JCA scope and anticipate Member State PICOs: population lines, comparator regimens, outcomes and subgroup definitions.",
            "Map the single-arm evidence gap to each PICO and assess whether an anchored or unanchored indirect comparison is feasible; justify transitivity and exchangeability assumptions.",
            "Strengthen the clinical package with mature follow-up, blinded endpoint review where relevant, patient-reported outcomes and transparent handling of subsequent therapies.",
            "Keep the EU clinical assessment separate from national value and access: England, Germany and Italy will still apply their own economic, pricing and implementation processes.",
            "Model affordability and delivery capacity together: eligible patients, referral pathways, centre throughput, manufacturing slots and one-time budget peaks.",
            "If proposing staged payment or outcomes-based terms, specify the measurable outcome, observation window, data source, payment schedule and treatment of missing follow-up."
        ],
        "pitfalls": [
            "Assuming a positive JCA automatically produces national reimbursement or a common European price.",
            "Using response rate as a substitute for mature survival without defending the surrogate relationship.",
            "Ignoring capacity constraints and the cash-flow impact of one-time treatment."
        ],
    },

    {
        "id": "us-oncology-payer-launch",
        "title": "Build a US payer access and gross-to-net strategy",
        "paths": ["Pharma", "Consultancy", "Payer / HTA"],
        "prep": 25, "present": 10,
        "brief": "You are preparing the US launch of an oral oncology medicine with a list price of $18,000 per month. The leadership team wants broad access without allowing gross-to-net deductions to make the launch uneconomic. Recommend a channel strategy and the evidence and contracting plan for the first two years.",
        "data": [
            "Illustrative case assumptions: channel mix is 35% commercial, 30% Medicare Part D, 15% Medicaid, 10% 340B and 10% cash; these are teaching inputs, not a market forecast.",
            "Use the US Gross-to-Net simulator to apply channel-specific rebates, statutory discounts and fees; do not apply every deduction to every channel.",
            "The payer evidence package includes comparative clinical evidence, budget impact, real-world utilisation monitoring and a plan to assess adherence and persistence."
        ],
        "modules": ["gtn", "pricing", "bim", "mea"],
        "outline": [
            "Segment the market by channel and identify who controls access: commercial plans and PBMs, Part D plans, Medicaid programmes and 340B covered entities do not operate as one payer.",
            "Build a channel-weighted gross-to-net waterfall. Apply rebates, statutory discounts, fees and patient support only where relevant, and reconcile gross sales to net revenue without double-counting.",
            "Translate clinical differentiation into payer-relevant evidence: comparator choice, line of therapy, subgroup benefit, safety, budget impact and real-world persistence.",
            "Set a contracting strategy by segment: use formulary rebates where they can change access, avoid paying for non-incremental volume, and assess the administrative and compliance burden of outcomes-based terms.",
            "Stress-test access and net revenue under alternative channel mix, rebate pressure, utilisation and persistence; show the break-even net price and the trade-off between breadth of access and margin.",
            "Recommend launch guardrails, data monitoring and renegotiation triggers. State clearly which assumptions need validation before committing the forecast."
        ],
        "pitfalls": [
            "Applying a single rebate percentage to all US lives or treating list price as manufacturer revenue.",
            "Double-counting statutory discounts, commercial rebates, patient support or 340B exposure across channels.",
            "Assuming a rebate automatically secures preferred formulary placement or that one contract structure fits every payer segment.",
            "Presenting illustrative channel mix and deductions as current market facts."
        ],
    },
]

QUESTIONS = [
    # (id, category, paths, question, model answer bullets)
    ("q-heor-vs-ma", "Behavioural", ["Pharma", "Consultancy", "Payer / HTA"],
     "Why move from HEOR into market access?",
     ["Anchor on a real moment where your evidence changed an access outcome.",
      "Show you understand the difference: HEOR builds the evidence; access uses it to win a decision.",
      "Name the skills you are adding: negotiation, payer insight, pricing, cross-functional leadership."]),
    ("q-icer-vs-budget", "Technical", ["Pharma", "Payer / HTA"],
     "A drug is cost-effective but the payer still says no. Why?",
     ["Affordability: budget impact in the first years, not lifetime value.",
      "Uncertainty in the evidence or extrapolation.",
      "Opportunity cost and displacement; equity and population restrictions.",
      "Response: phased access, caps, managed access, or a restricted population."]),
    ("q-ref-pricing", "Technical", ["Pharma", "Consultancy"],
     "Explain external reference pricing and how companies manage it.",
     ["Countries cap prices at a function of prices in a basket of other countries.",
      "List prices are referenced; confidential discounts are not, which is why they exist.",
      "Levers: launch sequence, price corridor, confidential net deals, sometimes not launching."]),
    ("q-amnog", "Technical", ["Pharma", "Consultancy", "Payer / HTA"],
     "Walk me through AMNOG in two minutes.",
     ["Dossier at launch; G-BA assesses added benefit against an appropriate comparator (six categories).",
      "Price is negotiated with the GKV-Spitzenverband; the 2022 guardrails link the price ceiling to the benefit rating.",
      "Free pricing applies only for the initial period before the negotiated price applies."]),
    ("q-nice-severity", "Technical", ["Payer / HTA", "Pharma"],
     "How does NICE's severity modifier work?",
     ["QALY weights of 1.2 or 1.7, based on absolute or proportional QALY shortfall, whichever gives more.",
      "Applied to the population appraised, not a share of patients.",
      "Effectively raises the threshold for severe conditions."]),
    ("q-mea-choice", "Technical", ["Pharma", "Payer / HTA"],
     "When would you propose an outcomes-based agreement instead of a simple discount?",
     ["When the uncertainty is about an outcome that can be measured reliably, cheaply and soon.",
      "When the price at stake justifies the administrative burden (e.g. high-cost one-time therapies).",
      "Otherwise a confidential discount or price-volume cap is simpler and often preferred by payers."]),
    ("q-jca-impact", "Current affairs", ["Pharma", "Consultancy", "Payer / HTA"],
     "How will the EU JCA change evidence planning?",
     ["PICOs from all Member States must be anticipated years ahead, with indirect comparisons planned.",
      "The dossier timeline is tight: 100 days from the first request (60 for accelerated procedures).",
      "National HTA still decides value and price."]),
    ("q-ira", "Current affairs", ["Pharma", "Consultancy"],
     "What is the 'pill penalty' in the IRA?",
     ["Small molecules become eligible for negotiation 7 years after approval versus 11 for biologics.",
      "It may shift investment towards biologics and later-indication sequencing."]),
    ("q-mfn", "Current affairs", ["Pharma", "Consultancy"],
     "How do US most-favoured-nation pricing deals affect European launches?",
     ["They link some US prices to prices in other developed countries.",
      "A low European list price can now cost US revenue, so launch sequencing and list-versus-net strategy matter more."]),
    ("q-vpag", "Current affairs", ["Pharma", "Payer / HTA"],
     "What is VPAG and why does it matter for UK launch economics?",
     ["The UK voluntary scheme: companies rebate a percentage of newer-medicine sales to DHSC.",
      "The 2026 headline rate is 14.5% (plus a 1% investment programme payment).",
      "It reduces net revenue on top of any confidential NICE discount."]),
    ("q-forecast", "Technical", ["Consultancy"],
     "How would you build a patient-based forecast?",
     ["Funnel: population, prevalence, diagnosis, treatment, eligibility, share.",
      "Uptake curve to peak; price and price erosion; persistence and compliance.",
      "Loss of exclusivity; sensitivity on the few drivers that matter."]),
    ("q-gtn", "Technical", ["Pharma", "Consultancy"],
     "Explain gross-to-net for a US brand.",
     ["List (WAC) minus commercial rebates, Medicare Part D rebates and statutory discounts, Medicaid rebates, "
      "340B discounts, copay support and distribution fees.",
      "The mix of channels drives the net price, not the list price."]),
    ("q-stakeholders", "Behavioural", ["Pharma"],
     "Tell me about a time you influenced a decision without authority.",
     ["STAR: situation, task, action, result.",
      "Show how you understood the other side's incentives and changed what they could say yes to."]),
    ("q-negotiation", "Behavioural", ["Pharma", "Payer / HTA"],
     "How do you prepare for a payer negotiation?",
     ["Know your walk-away and theirs (BATNA); map the issues beyond price: volume, population, data, timing.",
      "Plan concessions as trades, never as gifts; agree what evidence would change their view."]),
    ("q-critique", "Technical", ["Payer / HTA"],
     "What are the first things you check in a company's economic model?",
     ["Decision problem: population, comparator, outcomes versus the scope.",
      "Drivers: treatment effect duration, extrapolation, utilities, discontinuation, costs.",
      "Which scenarios move the ICER across the threshold."]),
    ("q-itc", "Technical", ["Payer / HTA", "Pharma", "Consultancy"],
     "When is an indirect treatment comparison credible?",
     ["When trials share a common comparator and the populations are similar enough (transitivity).",
      "Anchored comparisons (Bucher, network meta-analysis) preserve randomisation; unanchored ones need strong assumptions."]),
    ("q-why-consulting", "Behavioural", ["Consultancy"],
     "Why pricing and market access consulting?",
     ["Breadth of problems and markets; speed of learning.",
      "Tie your HEOR background to client impact: turning evidence into pricing decisions."]),
    ("q-equity", "Current affairs", ["Payer / HTA"],
     "How should payers weigh equity in access decisions for obesity medicines?",
     ["Need versus capacity to benefit; phased access by clinical priority.",
      "Risk that self-pay access widens inequalities; implementation and workforce limits."]),
]

# Core bank (above) plus the 50 senior-level questions and 92 market access questions.
from ma.access_questions import ACCESS_QUESTIONS  # noqa: E402
from ma.senior_questions import SENIOR_QUESTIONS  # noqa: E402

CORE_IDS = {q[0] for q in QUESTIONS} | {q[0] for q in ACCESS_QUESTIONS if q[5] == "Core"}
SENIOR_IDS = {q[0] for q in SENIOR_QUESTIONS} | {q[0] for q in ACCESS_QUESTIONS if q[5] == "Senior"}
ACCESS_IDS = {q[0] for q in ACCESS_QUESTIONS}
QUESTIONS = QUESTIONS + SENIOR_QUESTIONS + [q[:5] for q in ACCESS_QUESTIONS]
LEVELS = ["All levels", "Core", "Senior"]


def level_of(question_id):
    return "Senior" if question_id in SENIOR_IDS else "Core"
