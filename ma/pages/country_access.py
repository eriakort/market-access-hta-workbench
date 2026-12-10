"""Country access pathway explorer for the nine workbench markets.

This is a structured training map, not legal advice or a live reimbursement feed.
Country-specific facts should be rechecked against linked official guidance before use.
"""
import streamlit as st

from ma.ui import page_header, section_title, tile_html

PATHWAYS = [
    {
        "key": "us", "market": "United States", "body": "Commercial / Medicare / Medicaid",
        "route": "Coverage is fragmented by payer. FDA authorisation is followed by separate plan/PBM or public-programme coverage decisions; there is no single national HTA recommendation.",
        "decision": "Formulary status, tier, prior authorisation, step edits, reauthorisation and net budget impact.",
        "evidence": "Label and safety; comparative clinical outcomes; population-specific subgroup evidence; real-world utilisation; budget-impact model; health-economic evidence where relevant. Match evidence to each payer's population and policy.",
        "economics": "Rebate and formulary placement negotiations with PBMs/plans; channel-specific gross-to-net; Medicare negotiation and programme rules apply only where statutory eligibility and timing criteria are met.",
        "execution": "Build payer-by-payer policy tracking, PA criteria, appeals support, specialty/pharmacy distribution and contract-performance monitoring.",
        "failure": "Treating a single coverage win as national access; confusing list price with net price; assuming commercial, Medicare and Medicaid rules are interchangeable.",
        "source": "CMS Medicare coverage and Part D information", "url": "https://www.cms.gov/medicare",
        "verification": "Framework overview; programme-specific rules vary by plan, benefit and year."
    },
    {
        "key": "england", "market": "England", "body": "NICE + NHS England",
        "route": "NICE technology appraisal or other applicable evaluation produces a recommendation; NHS England/NHS bodies then implement funding and pathway requirements. Commercial arrangements may sit alongside the appraisal.",
        "decision": "Clinical and cost effectiveness against the NICE reference case, recommendation wording, managed access where applicable, and NHS affordability/implementation.",
        "evidence": "NICE reference-case analysis: relevant NHS/PSS perspective, lifetime horizon where appropriate, QALYs, transparent utility evidence, comparator justification, deterministic and probabilistic uncertainty, subgroup and scenario analyses.",
        "economics": "Patient access scheme or commercial arrangement can address cost-effectiveness; budget impact and NHS England funding variation/implementation planning are distinct from the ICER.",
        "execution": "Prepare the evidence submission and clarification response; plan NHS England clinical policy, commissioning, provider readiness and phased implementation where specified.",
        "failure": "Assuming a favourable ICER guarantees immediate unrestricted uptake; mixing NICE recommendation with NHS rollout; omitting implementation capacity and budget impact.",
        "source": "NICE health technology evaluations manual (PMG36)", "url": "https://www.nice.org.uk/process/pmg36",
        "verification": "Use the current manual and product-specific guidance; thresholds and methods can change."
    },
    {
        "key": "scotland", "market": "Scotland", "body": "Scottish Medicines Consortium (SMC) + NHS Scotland",
        "route": "SMC advice informs NHS Scotland use; local health boards operationalise implementation. The SMC process is separate from NICE even where the same evidence package is reused.",
        "decision": "Clinical and cost-effectiveness for NHS Scotland, with SMC-specific modifiers, patient access schemes and advice category/restrictions.",
        "evidence": "Scottish context and comparator; clinical effectiveness and uncertainty; economic case; patient and clinician input where relevant; transparent subgroup and sensitivity analysis.",
        "economics": "Patient access scheme and any applicable commercial arrangement; local board implementation and service capacity remain practical access constraints.",
        "execution": "Submit through the SMC process, respond to clarification, align the proposed use with advice wording, then engage health boards on formulary and service implementation.",
        "failure": "Copying a NICE recommendation as if it were SMC advice; treating a national recommendation as proof that every board can implement immediately.",
        "source": "SMC submission guidance", "url": "https://www.scottishmedicines.org.uk/how-we-decide/",
        "verification": "Check current SMC process documents and the product-specific advice."
    },
    {
        "key": "canada", "market": "Canada", "body": "Health Canada + CDA-AMC / INESSS + pCPA + provinces",
        "route": "Health Canada authorisation is followed by HTA recommendations (CDA-AMC for most jurisdictions and INESSS in Quebec), pan-Canadian price negotiation where applicable, then provincial/territorial listing decisions.",
        "decision": "Clinical value and cost-effectiveness recommendation, price negotiation outcome, jurisdiction-specific reimbursement criteria and budget impact.",
        "evidence": "Comparative clinical evidence, patient-relevant outcomes, economic evaluation using the applicable Canadian reference case, budget impact and clear subgroup/uncertainty analysis; Quebec requirements should be checked separately.",
        "economics": "pCPA negotiation may follow a recommendation; the final public plan listing and criteria are province/territory-specific. Do not equate a negotiated agreement with universal listing.",
        "execution": "Track CDA-AMC/INESSS recommendation, pCPA status, each public plan formulary and private payer coverage; prepare jurisdiction-specific implementation and renewal criteria.",
        "failure": "Stopping at the HTA recommendation; assuming one province's criteria apply nationally; treating pCPA completion as a guarantee of listing.",
        "source": "CDA-AMC reimbursement review process", "url": "https://www.cda-amc.ca/",
        "verification": "Provincial and territorial pathways differ; verify current pCPA and plan status."
    },
    {
        "key": "france", "market": "France", "body": "HAS Commission de la Transparence + CEPS",
        "route": "HAS assesses medical benefit and added clinical value; pricing is negotiated with CEPS. Reimbursement/listing and hospital or community channels follow the applicable statutory route.",
        "decision": "SMR informs reimbursement eligibility/rate; ASMR informs price negotiation; economic evaluation by CEESP may apply to qualifying products.",
        "evidence": "Clinical benefit in the target indication and population; relevant comparator and treatment pathway; magnitude and certainty of added benefit; safety; economic dossier when required.",
        "economics": "CEPS price negotiation considers the applicable framework and ASMR; published list price is not the same as confidential net price. Reimbursement rate and distribution channel matter.",
        "execution": "Plan HAS dossier and hearing/response strategy, CEPS negotiation, publication/listing steps, then hospital or community access and prescribing conditions.",
        "failure": "Confusing SMR with ASMR; assuming an ASMR grade alone fixes the price; overlooking channel, prescribing and listing restrictions.",
        "source": "HAS doctrine and assessment procedures", "url": "https://www.has-sante.fr/",
        "verification": "Check current HAS doctrine, CEPS agreements and product-specific decisions."
    },
    {
        "key": "germany", "market": "Germany", "body": "G-BA / IQWiG + GKV-Spitzenverband",
        "route": "For in-scope medicines, early benefit assessment under AMNOG follows launch; G-BA determines added-benefit status versus the appropriate comparator, followed by reimbursement-amount negotiation and possible arbitration.",
        "decision": "Added-benefit extent by patient subgroup and appropriate comparator; subsequent reimbursement amount under the statutory framework.",
        "evidence": "Dossier aligned to G-BA comparator and patient groups; patient-relevant mortality, morbidity, quality-of-life and adverse-event outcomes; direct comparative evidence where available; subgroup and certainty rationale.",
        "economics": "The added-benefit decision is not an ICER threshold decision. Reimbursement amount negotiation follows the statutory framework; price and rebate implications depend on the decision and applicable rules.",
        "execution": "Engage early on comparator and dossier strategy; submit on time; prepare oral hearing and negotiation; monitor arbitration and subsequent evidence obligations.",
        "failure": "Leading with an ICER instead of added benefit; selecting a convenient but non-accepted comparator; pooling subgroups that have different evidence.",
        "source": "G-BA early benefit assessment under §35a SGB V", "url": "https://www.g-ba.de/english/",
        "verification": "Check current AMNOG law, G-BA rules of procedure and product-specific resolution."
    },
    {
        "key": "italy", "market": "Italy", "body": "AIFA + regional health services",
        "route": "AIFA assesses classification, price and reimbursement nationally; regional and local structures shape formularies, prescribing pathways and practical uptake.",
        "decision": "National classification and reimbursement status, therapeutic value/innovation assessment where applicable, negotiated price and any restrictions or monitoring conditions.",
        "evidence": "Clinical comparative value, target population, place in therapy, safety, budget impact and economic evidence appropriate to the AIFA dossier; real-world monitoring may be required for selected products.",
        "economics": "AIFA price/reimbursement negotiation may include managed-entry or payback arrangements; regional procurement and implementation can affect realised access and net economics.",
        "execution": "Prepare AIFA dossier and negotiation positions; map publication and register requirements; align regional formularies, prescribing centres and monitoring workflow.",
        "failure": "Treating national reimbursement as uniform operational access; overlooking monitoring registers, prescribing-centre rules or regional procurement.",
        "source": "AIFA pricing and reimbursement procedures", "url": "https://www.aifa.gov.it/",
        "verification": "Confirm current AIFA procedure, product determination and regional implementation."
    },
    {
        "key": "spain", "market": "Spain", "body": "AEMPS / IPT + CIPM + autonomous communities",
        "route": "AEMPS therapeutic positioning report (IPT) informs the national evaluation; CIPM decides on price and public financing; autonomous communities and hospitals implement access.",
        "decision": "Therapeutic positioning and clinical value, national financing and price conditions, followed by regional/hospital protocols and budget priorities.",
        "evidence": "Comparative clinical benefit and place in therapy for IPT; safety; relevant subgroups; economic and budget-impact information for financing and price deliberations.",
        "economics": "National price and financing decision is distinct from regional/hospital uptake; confidential discounts, procurement and hospital tenders can shape realised net price.",
        "execution": "Track IPT publication and stakeholder input, CIPM agenda/resolution and BIFIMED status; prepare regional access plans, hospital formulary submissions and procurement evidence.",
        "failure": "Reading an IPT as a reimbursement decision; treating a CIPM proposal as final financing; assuming identical uptake across autonomous communities.",
        "source": "Spanish Ministry of Health — CIPM information and agreements", "url": "https://www.sanidad.gob.es/areas/farmacia/precios/home.htm",
        "verification": "Check final resolution and BIFIMED; regional protocols can differ."
    },
    {
        "key": "ireland", "market": "Ireland", "body": "NCPE + HSE Drugs Group / HSE",
        "route": "NCPE conducts health technology assessment and may recommend full HTA; HSE decision-makers consider the assessment, price proposal, budget impact and service context before reimbursement.",
        "decision": "Clinical and cost-effectiveness, budget impact, uncertainty and affordability; NCPE recommendation informs but does not itself constitute the final HSE funding decision.",
        "evidence": "Irish-relevant comparator and population; cost-effectiveness analysis, budget impact, clinical evidence, uncertainty and scenario analysis; address NCPE critique and resubmission requirements.",
        "economics": "Price negotiation and commercial proposals may be considered by HSE; the final decision and any restrictions/conditions must be checked in current HSE materials.",
        "execution": "Determine whether rapid review or full HTA applies; submit the required dossier; respond to NCPE critique; engage HSE on price and implementation after assessment.",
        "failure": "Treating NCPE as the final payer; relying on a historic threshold shorthand as an automatic rule; ignoring HSE budget and service capacity.",
        "source": "NCPE health technology assessment process", "url": "https://www.ncpe.ie/",
        "verification": "Check current NCPE methods, HSE decision and product-specific reimbursement status."
    },
]

def pathways():
    """Return immutable country pathway records in the configured market order."""
    return tuple(PATHWAYS)


def render():
    page_header(
        "Access · Country pathways", "Country access depth",
        "Follow the decision chain from authorisation to funded use. Separate the assessment body, price setter, "
        "payer and implementation layer — they are not always the same organisation.",
        chip="Nine-market pathway map",
    )
    selected = st.selectbox("Market", [p["market"] for p in PATHWAYS], key="country_access_market")
    item = next(p for p in PATHWAYS if p["market"] == selected)
    st.caption(f"**Decision bodies:** {item['body']}")
    st.markdown(item["route"])
    cards = st.columns(3)
    cards[0].markdown(tile_html("Decision test", item["decision"], tone="neutral"), unsafe_allow_html=True)
    cards[1].markdown(tile_html("Economics", item["economics"], tone="neutral"), unsafe_allow_html=True)
    cards[2].markdown(tile_html("Execution", item["execution"], tone="neutral"), unsafe_allow_html=True)

    section_title(1, "Evidence package", "What the dossier and payer conversation must answer.")
    st.markdown(item["evidence"])
    section_title(2, "Common failure mode", "The shortcut that usually breaks the access story.")
    st.warning(item["failure"])
    section_title(3, "Access readiness checklist", "Use this before a submission, negotiation or launch gate.")
    checks = [
        "Confirm the current statutory route and the responsible decision body.",
        "Lock the target population, label, comparator and place in therapy.",
        "Map clinical, economic and budget-impact evidence to the decision criteria.",
        "Separate public list price, confidential net price and any statutory rebates.",
        "Identify national, regional, plan-level and provider implementation steps.",
        "Record restrictions, renewal criteria, appeals and evidence-generation obligations.",
        "Verify every live policy statement against a current primary source.",
    ]
    for i, check in enumerate(checks):
        st.checkbox(check, key=f"country_access_{item['key']}_{i}")
    st.markdown(f"**Source to start from:** [{item['source']}]({item['url']})")
    st.caption(f"{item['verification']} This is a training framework, not a live coverage determination or legal advice.")
    with st.expander("Compare all nine pathways"):
        for p in PATHWAYS:
            st.markdown(f"**{p['market']} — {p['body']}**  \n{p['route']}")
            st.caption(f"Decision: {p['decision']}")
