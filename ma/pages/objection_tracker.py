"""Interactive HTA committee response tracker."""
from datetime import date
import pandas as pd
import streamlit as st

from ma.objection_tracker import (
    CommitteeObjection, STATUSES, IMPACTS, assess_objections, objections_markdown,
)
from ma.ui import page_header, pill_html, section_title, tile_html


SAMPLE = pd.DataFrame([
    ("OBJ-01", "Comparator relevance", "Why is the selected comparator appropriate for current practice?", "Critical", "In progress", "Clinical lead", "2026-12-18", "Summarise guideline position and treatment pathway; address the relevant line of therapy.", "E-01,E-04", ""),
    ("OBJ-02", "Subgroup evidence", "Is the effect consistent in the requested subgroup?", "High", "Response drafted", "Evidence lead", "2026-12-22", "Present prespecified subgroup estimates, interaction limitations and uncertainty.", "E-02", ""),
    ("OBJ-03", "Budget impact", "How sensitive is the budget impact to uptake and persistence?", "Moderate", "Open", "HEOR lead", "2027-01-05", "", "", ""),
], columns=[
    "ID", "Topic", "Committee question", "Impact", "Status", "Owner", "Due date",
    "Response", "Evidence IDs", "Resolution note",
])


def render():
    page_header(
        "Practise · HTA committee response", "Turn committee questions into a controlled response plan",
        "Capture each objection, assign accountability, link responses to the evidence register, track due dates "
        "and export a reviewable response log. The readiness check is administrative, not a scientific sign-off.",
        chip="Response management",
    )
    st.warning(
        "The sample questions and evidence IDs are illustrative. Replace them with actual committee questions "
        "and IDs from your evidence register; a linked record does not prove that it supports the response."
    )
    as_of = st.date_input("Assessment date", value=date.today(), key="objection_as_of")
    evidence_raw = st.text_input(
        "Evidence register IDs (comma separated)",
        value="E-01, E-02, E-03, E-04",
        help="Enter the IDs available in your dossier evidence register.",
        key="objection_evidence_ids",
    )
    evidence_ids = {value.strip() for value in evidence_raw.split(",") if value.strip()}
    section_title("1", "Committee objection log", "One row per material question; keep the response and evidence references specific.")
    edited = st.data_editor(
        SAMPLE, num_rows="dynamic", hide_index=True, use_container_width=True, key="objection_editor",
        column_config={
            "ID": st.column_config.TextColumn(required=True),
            "Topic": st.column_config.TextColumn(required=True),
            "Committee question": st.column_config.TextColumn(required=True),
            "Impact": st.column_config.SelectboxColumn(options=list(IMPACTS), required=True),
            "Status": st.column_config.SelectboxColumn(options=list(STATUSES), required=True),
            "Owner": st.column_config.TextColumn(),
            "Due date": st.column_config.TextColumn(help="YYYY-MM-DD"),
            "Response": st.column_config.TextColumn(),
            "Evidence IDs": st.column_config.TextColumn(help="Comma-separated evidence register IDs"),
            "Resolution note": st.column_config.TextColumn(),
        },
    )
    items = []
    try:
        for row in edited.to_dict("records"):
            if all(pd.isna(row.get(key)) or not str(row.get(key)).strip()
                   for key in ("ID", "Topic", "Committee question")):
                continue
            def value(key):
                raw = row.get(key)
                return "" if pd.isna(raw) else str(raw).strip()
            items.append(CommitteeObjection(
                objection_id=value("ID"), topic=value("Topic"), committee_question=value("Committee question"),
                impact=value("Impact"), status=value("Status"), owner=value("Owner"), due_date=value("Due date"),
                response=value("Response"), evidence_ids=value("Evidence IDs"),
                resolution_note=value("Resolution note"),
            ))
        assessment = assess_objections(items, evidence_ids=evidence_ids, as_of=as_of)
    except (ValueError, TypeError) as exc:
        st.error(f"Resolve the validation issue: {exc}")
        return

    section_title("2", "Response readiness", "Critical and high-impact unresolved questions remain visible until formally resolved.")
    cols = st.columns(4)
    cols[0].markdown(tile_html("Questions", assessment.total, "in the response log"), unsafe_allow_html=True)
    cols[1].markdown(tile_html("Unresolved", assessment.open_count, "not accepted, closed or deferred",
                              tone="caution" if assessment.open_count else "positive"), unsafe_allow_html=True)
    cols[2].markdown(tile_html("Overdue", assessment.overdue_count, "past due date",
                              tone="negative" if assessment.overdue_count else "positive"), unsafe_allow_html=True)
    cols[3].markdown(tile_html("Critical / high", assessment.critical_high_unresolved,
                              "unresolved", tone="negative" if assessment.critical_high_unresolved else "positive"),
                     unsafe_allow_html=True)
    if assessment.ready_for_submission:
        st.success("No blocking workflow findings. This is not a scientific or committee-acceptance sign-off.")
    else:
        st.error("Further action is required before the response log passes its workflow checks.")
    if assessment.findings:
        st.dataframe(pd.DataFrame([{
            "ID": f.objection_id, "Severity": f.severity.capitalize(), "Finding": f.message, "Action": f.action,
        } for f in assessment.findings]), hide_index=True, use_container_width=True)
    else:
        st.info("No workflow findings for the current response log.")

    section_title("3", "Export and review", "Keep a versioned copy with the submission response pack.")
    report = objections_markdown(items, assessment, as_of=as_of)
    st.download_button(
        "Download response log (.md)", report.encode("utf-8"),
        file_name="hta-committee-response-log.md", mime="text/markdown",
    )
    st.caption(
        "Before submission, have clinical, statistical, health-economic and local-market owners review the "
        "substance of each answer. The tracker checks workflow hygiene only."
    )
