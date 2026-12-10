"""Integrated evidence-to-submission workflow with claim-level traceability."""
from datetime import date

import pandas as pd
import streamlit as st

from ma.dossier import EvidenceItem, audit_evidence, submission_gates, dossier_markdown
from ma.ui import page_header, section_title, tile_html

COLUMNS = [
    "ID", "Claim", "Domain", "Population", "Comparator", "Outcome", "Result",
    "Certainty", "Source title", "Source URL", "Publication date",
    "Verification status", "Owner",
]
STATUSES = ["needs review", "verified", "not verified"]


def _items(frame):
    def value(row, column, default=""):
        raw = row.get(column, default)
        return default if pd.isna(raw) else str(raw).strip()

    rows = []
    for index, row in frame.iterrows():
        if not any(value(row, col) for col in COLUMNS):
            continue
        rows.append(EvidenceItem(
            evidence_id=value(row, "ID") or f"E-{index + 1}",
            claim=value(row, "Claim"),
            domain=value(row, "Domain"),
            population=value(row, "Population"),
            comparator=value(row, "Comparator"),
            outcome=value(row, "Outcome"),
            result=value(row, "Result"),
            certainty=value(row, "Certainty"),
            source_title=value(row, "Source title"),
            source_url=value(row, "Source URL"),
            publication_date=value(row, "Publication date"),
            verification_status=value(row, "Verification status", "needs review") or "needs review",
            owner=value(row, "Owner"),
        ))
    return rows


def render():
    page_header(
        "Analyse · Dossier workflow", "Evidence-to-submission control room",
        "Connect every decision-relevant claim to its population, comparator, outcome and source. "
        "Then check the evidence, methods, model and country pathway gates before exporting a working dossier.",
        chip="Integrated workflow",
    )

    section_title(1, "Submission context", "Define the decision problem before building the evidence story.")
    c1, c2 = st.columns(2)
    product = c1.text_input("Product", key="dw_product", placeholder="Product / INN")
    indication = c2.text_input("Indication and target population", key="dw_indication")
    c3, c4 = st.columns(2)
    market = c3.selectbox("Target market", [
        "United States", "England", "Scotland", "Canada", "France",
        "Germany", "Italy", "Spain", "Ireland", "EU JCA",
    ], key="dw_market")
    comparator = c4.text_input("Decision-relevant comparator", key="dw_comparator")
    objective = st.text_input("Requested access position / decision objective", key="dw_objective")

    section_title(2, "Claim-level evidence register",
                  "One row per material claim. Record the exact population, comparator, outcome and source.")
    if "dossier_evidence_rows" not in st.session_state:
        st.session_state["dossier_evidence_rows"] = pd.DataFrame(columns=COLUMNS)
    edited = st.data_editor(
        st.session_state["dossier_evidence_rows"],
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="dw_evidence_editor",
        column_config={
            "Verification status": st.column_config.SelectboxColumn(
                "Verification status", options=STATUSES, required=True, default="needs review"),
            "Publication date": st.column_config.TextColumn(help="Use YYYY-MM-DD."),
            "Source URL": st.column_config.LinkColumn("Source URL"),
        },
    )
    st.session_state["dossier_evidence_rows"] = edited
    items = _items(edited)
    audit = audit_evidence(items, as_of=date.today())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(tile_html("Evidence records", str(audit.total_items), "claims in register"), unsafe_allow_html=True)
    k2.markdown(tile_html("Fields complete", str(audit.complete_items), "all required fields present",
                          tone="positive" if audit.complete_items == audit.total_items and items else "caution"),
                unsafe_allow_html=True)
    k3.markdown(tile_html("Stale", str(audit.stale_items), "publication date over 3 years ago",
                          tone="negative" if audit.stale_items else "neutral"), unsafe_allow_html=True)
    k4.markdown(tile_html("Unverified", str(audit.unverified_items), "claim-to-source review outstanding",
                          tone="negative" if audit.unverified_items else "positive"), unsafe_allow_html=True)
    k5.markdown(tile_html("Open findings", str(len(audit.findings)), "all must be resolved for readiness",
                          tone="negative" if audit.findings else "positive"), unsafe_allow_html=True)

    if audit.findings:
        st.markdown("**Evidence review queue**")
        findings = pd.DataFrame([{
            "Evidence ID": f.evidence_id, "Severity": f.severity.upper(),
            "Issue": f.message, "Check": f.code,
        } for f in audit.findings])
        st.dataframe(findings, hide_index=True, use_container_width=True)
    elif items:
        st.success("No evidence-register hygiene findings. Scientific validity still requires expert review.")
    else:
        st.info("Add evidence records to start the review. An empty register cannot pass submission readiness.")

    section_title(3, "Submission quality gates",
                  "A clean register is necessary, but expert sign-offs are still required.")
    g1, g2, g3 = st.columns(3)
    methods = g1.checkbox("Methods and analysis plan reviewed", key="dw_methods")
    model = g2.checkbox("Economic model independently reviewed", key="dw_model")
    pathway = g3.checkbox("Country pathway and comparator confirmed", key="dw_pathway")
    result = submission_gates(
        items, methods_complete=methods, economic_model_reviewed=model,
        country_pathway_confirmed=pathway, as_of=date.today(),
    )
    passed, total = result["passed"], result["total"]
    tone = "positive" if result["ready"] else "caution"
    st.markdown(tile_html("Submission gate status", f"{passed}/{total}",
                          "All gates passed" if result["ready"] else "Work remains before submission",
                          tone=tone), unsafe_allow_html=True)
    gate_frame = pd.DataFrame([{"Gate": name, "Status": "Passed" if ok else "Outstanding"}
                               for name, ok in result["gates"].items()])
    st.dataframe(gate_frame, hide_index=True, use_container_width=True)

    section_title(4, "Export the working dossier",
                  "The export preserves the evidence register, quality findings and outstanding sign-offs.")
    export = dossier_markdown(
        product=product, indication=indication, market=market, comparator=comparator,
        objective=objective, items=items, gates=result["gates"],
    )
    st.download_button(
        "Download evidence and submission plan (.md)", export,
        file_name=f"{(product or 'product').lower().replace(' ', '-')}-evidence-submission-plan.md",
        key="dw_download",
    )
    with st.expander("Preview export"):
        st.markdown(export)

    st.warning(
        "A completed record, an official URL or a ticked gate does not establish that the cited study "
        "supports the claim or that the evidence is unbiased. Verify the source at claim level and assess "
        "risk of bias, indirectness, imprecision, consistency and applicability."
    )
