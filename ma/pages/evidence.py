"""Evidence synthesis lab: search strategy, PRISMA flow, ITC feasibility."""
import pandas as pd
import streamlit as st

from ma.evidence import (
    DIRECT,
    MAIC,
    NMA,
    NMA_CAUTION,
    NOT_DEFENSIBLE,
    PrismaFlow,
    QueryError,
    Study,
    build_query,
    concept_gaps,
    network_rows,
    prisma_check,
    score_search,
    triage,
)
from ma.ui import page_header, pill_html, section_title, tile_html

# A small tagged corpus of invented, real-world-shaped abstracts (not real records),
# some eligible, some not.
# The exercise is to write a strategy that finds every eligible study without
# dragging in the rest — i.e. to feel recall and precision as a trade-off.
CORPUS = [
    {"id": "S1", "eligible": True, "text": (
        "A randomised, double-blind trial of tirzepatide versus placebo in adults with obesity. "
        "Participants received weekly subcutaneous dosing for 72 weeks. The primary endpoint was "
        "percentage change in weight loss at week 72.")},
    {"id": "S2", "eligible": True, "text": (
        "Tirzepatide compared with placebo in obese adults without diabetes: a phase 3 randomised "
        "study reporting change in body weight and waist circumference over 68 weeks.")},
    {"id": "S3", "eligible": True, "text": (
        "Dual agonist therapy for patients with a body mass index of 30 or more: tirzepatide versus "
        "usual care in a pragmatic randomised trial, reporting weight reduction at one year.")},
    {"id": "S4", "eligible": True, "text": (
        "Effect of tirzepatide on body mass index in adults with class II obesity and obstructive "
        "sleep apnoea: a randomised placebo-controlled substudy.")},
    {"id": "S5", "eligible": True, "text": (
        "A once-weekly dual GIP and GLP-1 receptor agonist (tirzepatide) versus standard care in obesity: "
        "a randomised trial with weight loss as the co-primary outcome and 5% responder analysis.")},
    {"id": "S6", "eligible": True, "text": (
        "Tirzepatide versus placebo in obese adults with type 2 diabetes: glycaemic control and "
        "HbA1c reduction over 52 weeks, with weight as a secondary endpoint.")},
    {"id": "S7", "eligible": False, "text": (
        "Semaglutide 2.4 mg versus placebo for weight loss in adults with obesity: a randomised "
        "cardiovascular outcomes trial over 104 weeks.")},
    {"id": "S8", "eligible": False, "text": (
        "Bariatric surgery versus intensive lifestyle intervention in severe obesity: five-year "
        "weight loss and remission of type 2 diabetes.")},
    {"id": "S9", "eligible": False, "text": (
        "Family-based lifestyle intervention for adolescent obesity: a cluster randomised trial of "
        "body mass index trajectories.")},
    {"id": "S10", "eligible": False, "text": (
        "Tirzepatide in heart failure with preserved ejection fraction: a randomised trial of "
        "exercise capacity and quality of life.")},
    {"id": "S11", "eligible": False, "text": (
        "Orlistat versus placebo in obesity: a randomised trial reporting gastrointestinal adverse "
        "events and treatment discontinuation.")},
    {"id": "S12", "eligible": False, "text": (
        "Herbal supplements for weight loss in obese adults: a systematic review of randomised "
        "trials of unregulated products.")},
]

CONCEPTS = {
    "Population": ["obesity", "obese", "body mass index", "bmi"],
    "Intervention": ["tirzepatide", "glp-1", "dual agonist"],
    "Comparator": ["placebo", "standard care", "usual care"],
    "Outcome": ["weight loss", "weight reduction", "body weight", "hba1c"],
}

DEFAULT_STUDIES = [
    Study("T1", "Tirzepatide", "Placebo", "Adults with obesity", 72, "RCT", 2539),
    Study("T2", "Semaglutide", "Placebo", "Adults with obesity", 68, "RCT", 1961),
    Study("T3", "Orlistat", "Placebo", "Adults with obesity", 52, "RCT", 743),
]

DEFAULT_REASONS = (
    ("Wrong population", 14),
    ("No usable outcome data", 10),
    ("Wrong comparator", 8),
    ("Duplicate cohort", 2),
    ("Abstract only", 2),
)

_TONE = {DIRECT: "positive", NMA: "positive", NMA_CAUTION: "caution", MAIC: "caution", NOT_DEFENSIBLE: "negative"}


def _study_frame(studies) -> pd.DataFrame:
    return pd.DataFrame([{
        "Study": s.study_id,
        "Treatment": s.treatment,
        "Comparator": s.comparator,
        "Population": s.population,
        "Follow-up (weeks)": s.follow_up_weeks,
        "Design": s.design,
        "Patients": s.n,
    } for s in studies])


def _studies_from_frame(frame: pd.DataFrame) -> list[Study]:
    out = []
    for _, row in frame.iterrows():
        if pd.isna(row.get("Treatment")) or pd.isna(row.get("Comparator")):
            continue
        out.append(Study(
            study_id=str(row.get("Study") or f"S{len(out) + 1}"),
            treatment=str(row["Treatment"]).strip(),
            comparator=str(row["Comparator"]).strip(),
            population=str(row.get("Population") or "Unspecified").strip(),
            follow_up_weeks=float(row.get("Follow-up (weeks)") or 0),
            design=str(row.get("Design") or "RCT").strip(),
            n=int(row.get("Patients") or 0),
        ))
    return out


def _search_tab():
    st.markdown(
        "Write a strategy for: *in adults with obesity, how does tirzepatide compare with placebo "
        "or usual care on weight outcomes?* Then run it against twelve tagged records. The records "
        "are invented for practice, not real abstracts."
    )
    blocks = {}
    columns = st.columns(2)
    for index, (name, synonyms) in enumerate(CONCEPTS.items()):
        with columns[index % 2]:
            raw = st.text_input(
                f"{name} — synonyms, comma separated",
                value=", ".join(synonyms),
                key=f"ev_block_{name}",
            )
        blocks[name] = [part.strip() for part in raw.split(",") if part.strip()]

    try:
        query = build_query(blocks)
    except QueryError as error:
        st.error(f"{error}")
        return

    st.code(query, language=None)
    st.caption("Edit any block to see what one missing synonym does to the recall.")

    try:
        score = score_search(query, CORPUS)
    except QueryError as error:
        st.error(f"Query problem: {error}")
        return

    cols = st.columns(4)
    cols[0].markdown(tile_html("Recall", f"{score.recall:.0%}", f"{len(score.retrieved)}/{score.gold_total} eligible"),
                     unsafe_allow_html=True)
    cols[1].markdown(tile_html("Precision", f"{score.precision:.0%}", f"{score.hits} records retrieved"),
                     unsafe_allow_html=True)
    cols[2].markdown(tile_html("Missed", str(len(score.missed)), "eligible studies not found",
                               tone="negative" if score.missed else "positive"), unsafe_allow_html=True)
    cols[3].markdown(tile_html("Noise", str(len(score.irrelevant)), "records to screen and discard",
                               tone="caution" if score.irrelevant else "positive"), unsafe_allow_html=True)

    by_id = {record["id"]: record for record in CORPUS}
    left, right = st.columns(2)
    with left:
        section_title("", "What the strategy missed")
        if not score.missed:
            st.success("Nothing eligible was missed.")
        for study_id in score.missed:
            record = by_id[study_id]
            gaps = concept_gaps(query, record["text"], CONCEPTS)
            hint = ("no synonym for " + ", ".join(gaps)) if gaps else "every concept appears — check the operator logic"
            st.markdown(f"**{study_id}** — {hint}.  \n{record['text']}")
    with right:
        section_title("", "What it dragged in")
        if not score.irrelevant:
            st.success("No irrelevant records retrieved.")
        for study_id in score.irrelevant:
            st.markdown(f"**{study_id}** — {by_id[study_id]['text']}")

    reference = build_query(CONCEPTS)
    best = score_search(reference, CORPUS)
    st.markdown(
        pill_html(f"Reference strategy: recall {best.recall:.0%}, precision {best.precision:.0%}", "info"),
        unsafe_allow_html=True,
    )
    st.caption(
        "The reference strategy is every listed synonym, OR-ed within a concept and AND-ed across "
        "concepts. That is the ceiling for this corpus — a real strategy also has to survive "
        "thousands of irrelevant records."
    )


def _prisma_tab():
    st.markdown(
        "A submission reports the flow below. Reconcile it: every stage has to be the arithmetic "
        "consequence of the stage before it."
    )
    cols = st.columns(4)
    database = cols[0].number_input("Database records", min_value=0, value=842, step=1)
    registers = cols[1].number_input("Register records", min_value=0, value=0, step=1)
    duplicates = cols[2].number_input("Duplicates removed", min_value=0, value=97, step=1)
    screened = cols[3].number_input("Records screened", min_value=0, value=745, step=1)

    cols = st.columns(4)
    excluded_ta = cols[0].number_input("Excluded at title/abstract", min_value=0, value=696, step=1)
    not_retrieved = cols[1].number_input("Reports not retrieved", min_value=0, value=0, step=1,
                                         help="PRISMA 2020: full texts sought but not obtained.")
    assessed = cols[2].number_input("Full texts assessed", min_value=0, value=47, step=1)
    included = cols[3].number_input("Studies included", min_value=0, value=9, step=1)

    section_title("", "Exclusions at full text", "Each needs a named reason and a count.")
    reasons_frame = st.data_editor(
        pd.DataFrame(list(DEFAULT_REASONS), columns=["Reason", "Count"]),
        num_rows="dynamic",
        use_container_width=True,
        key="ev_reasons",
    )
    reasons = tuple(
        (str(row["Reason"]).strip(), int(row["Count"]))
        for _, row in reasons_frame.iterrows()
        if pd.notna(row.get("Reason")) and pd.notna(row.get("Count"))
    )

    flow = PrismaFlow(
        database_records=int(database),
        register_records=int(registers),
        duplicates_removed=int(duplicates),
        records_screened=int(screened),
        title_abstract_excluded=int(excluded_ta),
        not_retrieved=int(not_retrieved),
        full_text_assessed=int(assessed),
        included=int(included),
        exclusion_reasons=reasons,
    )

    findings = prisma_check(flow)
    if not findings:
        st.success("The flow reconciles at every stage.")
    for finding in findings:
        line = finding.message
        if finding.expected is not None and finding.entered is not None:
            line += f" You entered {finding.entered}."
        (st.error if finding.severity == "error" else st.warning)(line)

    section_title("", "Derived stages")
    derived = pd.DataFrame([
        {"Stage": "Identified", "Should be": flow.identified, "You entered": database + registers},
        {"Stage": "After duplicates", "Should be": flow.after_duplicates, "You entered": screened},
        {"Stage": "Full texts assessed", "Should be": flow.expected_assessed, "You entered": assessed},
        {"Stage": "Included", "Should be": flow.expected_included, "You entered": included},
    ])
    st.dataframe(derived, use_container_width=True, hide_index=True)


def _itc_tab():
    st.markdown(
        "Three trials, one decision. Change the network — add a single-arm study, split the "
        "populations, stretch the follow-up — and watch what the evidence can still support."
    )
    frame = st.data_editor(
        _study_frame(DEFAULT_STUDIES),
        num_rows="dynamic",
        use_container_width=True,
        key="ev_studies",
    )
    studies = _studies_from_frame(frame)
    treatments = sorted({s.treatment for s in studies} | {s.comparator for s in studies})
    if len(treatments) < 2:
        st.info("Add at least two treatments to assess a comparison.")
        return

    cols = st.columns([3, 1])
    target = cols[0].multiselect(
        "Compare which two treatments?",
        treatments,
        # Default to the indirect comparison the exercise is about, when both are in the network.
        default=(["Semaglutide", "Tirzepatide"] if {"Semaglutide", "Tirzepatide"} <= set(treatments)
                 else treatments[:2]),
        max_selections=2,
        key="ev_target",
    )
    ipd = cols[1].checkbox("Individual patient data available", value=False, key="ev_ipd")

    if len(target) != 2:
        st.info("Pick exactly two treatments.")
        return

    result = triage(studies, tuple(target), ipd_available=ipd)
    st.markdown(
        pill_html(result.verdict, _TONE.get(result.verdict, "info")),
        unsafe_allow_html=True,
    )
    for reason in result.reasons:
        st.markdown(f"- {reason}")
    for blocker in result.blockers:
        st.warning(blocker)

    cols = st.columns(4)
    cols[0].markdown(tile_html("Studies", str(result.n_studies), "in the network"), unsafe_allow_html=True)
    cols[1].markdown(tile_html("Treatments", str(result.n_treatments), "connected nodes"), unsafe_allow_html=True)
    cols[2].markdown(tile_html("Follow-up spread", f"×{result.follow_up_spread:.2f}", "longest / shortest"),
                     unsafe_allow_html=True)
    cols[3].markdown(tile_html("Path", " → ".join(result.path) if result.path else "none",
                               "shortest evidence route"), unsafe_allow_html=True)

    section_title("", "The network as reported")
    st.dataframe(pd.DataFrame(network_rows(studies)), use_container_width=True, hide_index=True)
    st.caption(
        "NMA needs the network to be connected and transitive; a direct head-to-head trial makes "
        "the whole question moot. The default rows are illustrative inputs for practice, not data "
        "extracted from trial publications."
    )


def render(go_to=None):
    page_header(
        "Analyse · Evidence synthesis",
        "Evidence synthesis lab",
        "The three places a submission is won or lost before any model is built: the search that "
        "finds the evidence, the flow that accounts for it, and the comparison the evidence can "
        "actually support.",
        chip="New",
    )
    search, prisma, itc = st.tabs(["1 · Search strategy", "2 · PRISMA flow", "3 · ITC feasibility"])
    with search:
        _search_tab()
    with prisma:
        _prisma_tab()
    with itc:
        _itc_tab()
