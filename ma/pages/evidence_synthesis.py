"""Evidence synthesis lab: search drafting, PRISMA reconciliation and ITC triage."""
import streamlit as st

from ma import evidence_synthesis as synthesis
from ma.ui import page_header, section_title, tile_html


def render():
    page_header(
        "Europe · Evidence synthesis", "Evidence synthesis lab",
        "Turn a PICO into a reproducible-search draft, reconcile study selection, "
        "and screen whether two trials can support an anchored indirect comparison.",
        chip="Planning and quality checks",
    )

    section_title(1, "Build a PICO search draft",
                  "Separate concepts with semicolons. The tool combines synonyms within concepts and concepts with AND.")
    c1, c2 = st.columns(2)
    population = c1.text_input("Population", "adults with obesity; overweight with comorbidity", key="syn_pop")
    intervention = c1.text_input("Intervention", "tirzepatide; incretin-based therapy", key="syn_int")
    comparator = c2.text_input("Comparator", "semaglutide; standard care", key="syn_comp")
    outcomes = c2.text_input("Outcomes", "weight change; cardiovascular outcomes; quality of life", key="syn_out")
    databases = st.multiselect("Databases to search", ["MEDLINE", "Embase", "CENTRAL", "ClinicalTrials.gov", "WHO ICTRP"],
                               default=["MEDLINE", "Embase", "CENTRAL"], key="syn_dbs")
    if st.button("Generate search draft", key="syn_build"):
        try:
            draft = synthesis.build_search_strategy(
                {"population": population, "intervention": intervention,
                 "comparator": comparator, "outcomes": outcomes}, databases)
            st.session_state["syn_draft"] = draft
        except ValueError as exc:
            st.error(str(exc))
    draft = st.session_state.get("syn_draft")
    if draft:
        st.code(draft["query"], language="text")
        st.caption("Databases: " + (", ".join(draft["databases"]) or "not selected"))
        for limitation in draft["limitations"]:
            st.warning(limitation)
        st.download_button("Download search draft (.txt)", draft["query"] + "\n\nDatabases: " +
                           ", ".join(draft["databases"]), file_name="pico-search-draft.txt", key="syn_download")

    section_title(2, "Reconcile study selection",
                  "Enter counts from the screening log. The stage arithmetic must reconcile exactly.")
    a, b, c = st.columns(3)
    identified_db = a.number_input("Records from databases", min_value=0, value=1240, step=1, key="pr_db")
    identified_other = b.number_input("Other sources", min_value=0, value=35, step=1, key="pr_other")
    duplicates = c.number_input("Duplicates removed", min_value=0, value=275, step=1, key="pr_dup")
    d, e, f = st.columns(3)
    abstract_excluded = d.number_input("Title/abstract excluded", min_value=0, value=820, step=1, key="pr_ta")
    not_retrieved = e.number_input("Reports not retrieved", min_value=0, value=8, step=1, key="pr_nr")
    full_excluded = f.number_input("Full-text excluded", min_value=0, value=120, step=1, key="pr_ft")
    try:
        flow = synthesis.reconcile_prisma(synthesis.PrismaCounts(
            int(identified_db), int(identified_other), int(duplicates),
            int(abstract_excluded), int(not_retrieved), int(full_excluded)))
        metrics = st.columns(4)
        metrics[0].metric("Records screened", f"{flow['records_screened']:,}")
        metrics[1].metric("Reports assessed", f"{flow['reports_assessed']:,}")
        metrics[2].metric("Studies included", f"{flow['studies_included']:,}")
        metrics[3].metric("Reconciliation", "Passed")
        st.dataframe([{"Stage": k.replace("_", " ").title(), "Count": v}
                      for k, v in flow.items() if isinstance(v, int)], hide_index=True, use_container_width=True)
    except ValueError as exc:
        st.error(f"Flow does not reconcile: {exc}")

    section_title(3, "Triage an anchored indirect comparison",
                  "Compare the shared comparator and key transitivity domains before using Bucher or a network model.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Trial A: your intervention**")
        a_comparator = st.text_input("Common comparator", "standard care", key="tri_a_comp")
        a_population = st.text_input("Population", "Adults with obesity", key="tri_a_pop")
        a_outcome = st.text_input("Outcome", "Percentage weight change", key="tri_a_out")
        a_measure = st.selectbox("Effect measure", ["Mean difference", "Hazard ratio", "Risk ratio", "Odds ratio"], key="tri_a_measure")
        a_follow = st.text_input("Follow-up", "72 weeks", key="tri_a_follow")
        a_mods = st.text_input("Effect modifiers", "age; baseline BMI; diabetes status", key="tri_a_mods")
    with right:
        st.markdown("**Trial B: requested comparator**")
        b_comparator = st.text_input("Common comparator ", "standard care", key="tri_b_comp")
        b_population = st.text_input("Population ", "Adults with obesity", key="tri_b_pop")
        b_outcome = st.text_input("Outcome ", "Percentage weight change", key="tri_b_out")
        b_measure = st.selectbox("Effect measure ", ["Mean difference", "Hazard ratio", "Risk ratio", "Odds ratio"], key="tri_b_measure")
        b_follow = st.text_input("Follow-up ", "72 weeks", key="tri_b_follow")
        b_mods = st.text_input("Effect modifiers ", "age; baseline BMI; diabetes status", key="tri_b_mods")
    if st.button("Assess trial comparability", key="triage_itc"):
        result = synthesis.triage_anchored_itc(
            {"comparator": a_comparator, "population": a_population, "outcome": a_outcome,
             "effect_measure": a_measure, "follow_up": a_follow, "effect_modifiers": a_mods.split(";")},
            {"comparator": b_comparator, "population": b_population, "outcome": b_outcome,
             "effect_measure": b_measure, "follow_up": b_follow, "effect_modifiers": b_mods.split(";")})
        st.session_state["syn_itc_result"] = result
    result = st.session_state.get("syn_itc_result")
    if result:
        st.markdown(f"**Screening result: {result['status']}**")
        for finding in result["findings"]:
            (st.error if finding["severity"] == "critical" else st.warning)(
                f"**{finding['title']}** — {finding['detail']}")
        st.caption(result["guardrail"])
