"""Streamlit interface for outcome-level JCA PICO evidence planning."""
import pandas as pd
import streamlit as st

from ma.jca_planning import (
    CERTAINTY_OPTIONS, EVIDENCE_OPTIONS, MATURITY_OPTIONS, POPULATION_OPTIONS,
    REQUIRED_COLUMNS, export_plan_markdown, plan_evidence,
)
from ma.ui import page_header, section_title, tile_html

DEFAULT_ROWS = [
    {
        "PICO ID": "PICO-01", "Member States": "MS01; MS02",
        "Population": "All second-line patients", "Comparator": "Docetaxel",
        "Outcome": "Overall survival", "Evidence type": "Direct comparative",
        "Population fit": "Full / prespecified subgroup", "Outcome maturity": "Immature",
        "Certainty": "Low", "Key study / source": "Pivotal trial — enter citation",
        "Evidence owner": "Clinical", "Next action": "Update OS follow-up and sensitivity analyses",
    },
    {
        "PICO ID": "PICO-01", "Member States": "MS01; MS02",
        "Population": "All second-line patients", "Comparator": "Docetaxel",
        "Outcome": "Progression-free survival", "Evidence type": "Direct comparative",
        "Population fit": "Full / prespecified subgroup", "Outcome maturity": "Mature",
        "Certainty": "Moderate", "Key study / source": "Pivotal trial — enter citation",
        "Evidence owner": "Clinical", "Next action": "Confirm endpoint definition and assessment schedule",
    },
    {
        "PICO ID": "PICO-02", "Member States": "MS03",
        "Population": "Non-squamous histology", "Comparator": "Docetaxel + nintedanib",
        "Outcome": "Overall survival", "Evidence type": "Indirect comparison feasible",
        "Population fit": "Post-hoc subgroup", "Outcome maturity": "Immature",
        "Certainty": "Very low", "Key study / source": "",
        "Evidence owner": "Evidence synthesis", "Next action": "Test feasibility and transitivity before selecting method",
    },
]

def render():
    page_header(
        "Europe · PICO evidence planning", "Turn JCA scope into an outcome-level evidence plan",
        "Track evidence separately for every PICO and outcome, expose maturity and population-fit limitations, "
        "and assign an owner and next action. Example rows are hypothetical and editable.",
        chip="JCA planning",
    )
    product = st.text_input("Product / intervention", "Drug X (hypothetical)")
    indication = st.text_input("Indication", "Oncology indication — hypothetical")
    st.warning(
        "The sample PICOs and study labels are teaching examples, not real Member State requests or evidence claims. "
        "Replace them with the agreed JCA scope and verified study references."
    )
    section_title(1, "Outcome-level evidence register",
                  "Use one row per PICO × outcome. A PICO can have mature PFS evidence and immature OS evidence.")
    if "jca_plan_rows" not in st.session_state:
        st.session_state["jca_plan_rows"] = pd.DataFrame(DEFAULT_ROWS, columns=REQUIRED_COLUMNS)
    edited = st.data_editor(
        st.session_state["jca_plan_rows"], num_rows="dynamic", hide_index=True,
        use_container_width=True, key="jca_plan_editor",
        column_config={
            "Evidence type": st.column_config.SelectboxColumn(options=list(EVIDENCE_OPTIONS)),
            "Population fit": st.column_config.SelectboxColumn(options=list(POPULATION_OPTIONS)),
            "Outcome maturity": st.column_config.SelectboxColumn(options=list(MATURITY_OPTIONS)),
            "Certainty": st.column_config.SelectboxColumn(options=list(CERTAINTY_OPTIONS)),
            "Key study / source": st.column_config.TextColumn(help="Enter a traceable study identifier or citation."),
            "Next action": st.column_config.TextColumn(help="Make the action specific, owned and time-bound where possible."),
        },
    )
    st.session_state["jca_plan_rows"] = edited
    result = plan_evidence(edited)

    section_title(2, "Evidence-gap priorities", "Critical gaps should be escalated before the dossier plan is locked.")
    cols = st.columns(4)
    for col, level in zip(cols, ("Critical", "High", "Medium", "Review")):
        tone = "negative" if level == "Critical" else "caution" if level in {"High", "Medium"} else "positive"
        col.markdown(tile_html(level, str(result.summary[level]), "PICO-outcome records", tone=tone),
                     unsafe_allow_html=True)
    st.caption(
        f"{result.summary['Distinct PICOs']} distinct PICOs · "
        f"{result.summary['PICO-outcome records']} outcome-level records · "
        f"{result.summary['Rows with named next action']} rows with a next action"
    )
    if result.findings:
        st.error("Resolve structural findings before relying on this plan.")
        for finding in result.findings:
            st.write(f"- {finding}")
    st.dataframe(
        result.rows[[
            "PICO ID", "Member States", "Population", "Comparator", "Outcome",
            "Evidence type", "Population fit", "Outcome maturity", "Certainty",
            "Assessment", "Priority", "Evidence owner", "Next action",
        ]],
        hide_index=True, use_container_width=True,
    )
    section_title(3, "Submission workplan export", "Preserve the gaps, owners and limitations for cross-functional review.")
    export = export_plan_markdown(product=product, indication=indication, frame=edited)
    st.download_button(
        "Download PICO evidence plan (.md)", export,
        file_name=f"{(product or 'product').lower().replace(' ', '-')}-pico-evidence-plan.md",
        key="jca_plan_download",
    )
    with st.expander("Preview plan"):
        st.markdown(export)
    st.info(
        "The priority rules are transparent triage heuristics. They do not grade evidence or establish that "
        "an indirect comparison is valid. Clinical, statistical and HTA experts must assess risk of bias, "
        "transitivity, estimands, precision and applicability."
    )
