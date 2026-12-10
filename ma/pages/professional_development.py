"""Professional development: competency evidence, integrated planning and portfolio."""
import json
import streamlit as st

from ma.professional_development import (
    EVIDENCE_TYPES, FRAMEWORK_DOMAINS, LEVELS, MASTERY_RUBRIC, Assessment, assess_all,
    assessment_state, audit_assessments, build_development_roadmap, build_evidence_plan,
    load_framework, policy_data_quality,
)
from ma.ui import page_header, section_title, tile_html
from ma.portfolio import PORTFOLIO_SCHEMA_VERSION, validate_portfolio


@st.cache_data(show_spinner=False)
def _framework():
    return load_framework()


def render():
    framework = _framework()
    progress = st.session_state.setdefault("professional_assessments", {})
    page_header(
        "Develop · Professional capability",
        "Build evidence of senior HEOR and Market Access capability",
        "Thirteen competency domains. Progress is based on work you can show and defend—not on pages opened or time spent in the application.",
        chip="Phase 1",
    )
    assessments = {}
    for item in framework:
        saved = progress.get(item.id, {})
        try:
            assessments[item.id] = Assessment(
                exposure=bool(saved.get("exposure", False)),
                demonstration=str(saved.get("demonstration", "")),
                mastery_evidence=str(saved.get("mastery_evidence", "")),
                rubric=tuple(saved.get("rubric", (0, 0, 0, 0, 0))),
                evidence_type=str(saved.get("evidence_type", "")),
                evidence_reference=str(saved.get("evidence_reference", "")),
                evidence_date=str(saved.get("evidence_date", "")),
                reviewer_role=str(saved.get("reviewer_role", "")),
            )
        except (TypeError, ValueError):
            assessments[item.id] = Assessment()
    summary = assess_all(framework, assessments)
    counts = summary["counts"]
    assessment_findings = audit_assessments(framework, assessments)
    cols = st.columns(4)
    cols[0].markdown(tile_html("Framework", str(summary["total"]), "competencies across 13 domains"), unsafe_allow_html=True)
    cols[1].markdown(tile_html("Exposed", str(counts["exposed"]), "studied, not yet demonstrated"), unsafe_allow_html=True)
    cols[2].markdown(tile_html("Demonstrated", str(counts["demonstrated"]), "practical evidence recorded"), unsafe_allow_html=True)
    cols[3].markdown(tile_html("Mastery", str(counts["mastery"]), "evidence plus rubric defence"), unsafe_allow_html=True)
    st.progress(summary["progress_score"], text=f"Importance-weighted evidence progress: {summary['progress_score']}% — a learning indicator, not a certification score")
    if assessment_findings:
        st.warning(f"{len(assessment_findings)} mastery record(s) need evidence or rubric completion before they can count as mastery.")
        with st.expander("Review mastery evidence findings"):
            for finding in assessment_findings:
                st.markdown(f"**{finding['competency_id']} · {finding['competency']}**")
                for issue in finding["issues"]:
                    st.write(f"- {issue}")
    st.info("A competency is only 'demonstrated' when you record a concrete work product or practical example. 'Mastery' additionally requires a substantial defence narrative and a passing rubric across all five criteria.")
    st.dataframe([{
        "Domain": domain_name, "Exposed": values["exposed"],
        "Demonstrated": values["demonstrated"], "Mastery": values["mastery"],
        "Not started": values["not_started"],
        "Weighted progress": f"{values['progress_score']}%",
    } for domain_name, values in summary["by_domain"].items()],
        hide_index=True, use_container_width=True)

    section_title("1", "Competency evidence register", "Select a domain, then record the strongest evidence you can actually produce.")
    domain = st.selectbox("Domain", FRAMEWORK_DOMAINS, key="pd_domain")
    for item in [row for row in framework if row.domain == domain]:
        current = assessments[item.id]
        with st.expander(f"{item.id} · {item.statement}", expanded=False):
            st.caption(f"Importance weight: {item.weight}/3 · Suggested module: {item.module}")
            for level, description in enumerate(item.levels, start=1):
                st.markdown(f"**{LEVELS[level]}:** {description}")
            st.caption(f"Evidence example: {item.evidence_example}")
            exposure = st.checkbox("I have studied or encountered this capability", value=current.exposure, key=f"pd_exp_{item.id}")
            demonstration = st.text_area("Practical demonstration (minimum 40 characters)", value=current.demonstration, key=f"pd_demo_{item.id}", height=90)
            mastery_evidence = st.text_area("Mastery defence (minimum 80 characters)", value=current.mastery_evidence, key=f"pd_master_{item.id}", height=110)
            evidence_type = st.selectbox(
                "Work-product evidence type", [""] + list(EVIDENCE_TYPES),
                index=([""] + list(EVIDENCE_TYPES)).index(current.evidence_type)
                if current.evidence_type in EVIDENCE_TYPES else 0,
                key=f"pd_evidence_type_{item.id}",
            )
            evidence_reference = st.text_input(
                "Traceable artefact reference (file name, version, section or internal ID)",
                value=current.evidence_reference, key=f"pd_evidence_ref_{item.id}",
            )
            evidence_date = st.text_input(
                "Evidence date (YYYY-MM-DD)", value=current.evidence_date,
                key=f"pd_evidence_date_{item.id}",
            )
            reviewer_role = st.text_input(
                "Reviewer / audience role (optional)", value=current.reviewer_role,
                key=f"pd_reviewer_{item.id}",
            )
            rubric_cols = st.columns(4)
            rubric = []
            for idx, (label, description) in enumerate(MASTERY_RUBRIC[:4]):
                rubric.append(rubric_cols[idx].selectbox(label, [0, 1, 2, 3, 4], index=(current.rubric[idx] if current.rubric[idx] in range(5) else 0), key=f"pd_rub_{item.id}_{idx}", help=f"{description} 0 = not assessed; 1 = weak; 2 = developing; 3 = competent; 4 = expert"))
            final_rubric = rubric + [st.selectbox(MASTERY_RUBRIC[4][0], [0, 1, 2, 3, 4], index=(current.rubric[4] if len(current.rubric) > 4 and current.rubric[4] in range(5) else 0), key=f"pd_rub_{item.id}_4", help=MASTERY_RUBRIC[4][1] + " 0 = not assessed; 1 = weak; 2 = developing; 3 = competent; 4 = expert")]
            draft = Assessment(
                exposure=exposure, demonstration=demonstration,
                mastery_evidence=mastery_evidence, rubric=tuple(final_rubric),
                evidence_type=evidence_type, evidence_reference=evidence_reference,
                evidence_date=evidence_date, reviewer_role=reviewer_role,
            )
            st.caption(f"Current evidence status: **{assessment_state(draft)}**")
            if st.button("Save evidence", key=f"pd_save_{item.id}", type="primary"):
                progress[item.id] = {
                    "exposure": exposure, "demonstration": demonstration,
                    "mastery_evidence": mastery_evidence, "rubric": final_rubric,
                    "evidence_type": evidence_type, "evidence_reference": evidence_reference,
                    "evidence_date": evidence_date, "reviewer_role": reviewer_role,
                }
                st.success("Evidence saved in this session. Export your portfolio to retain it.")
                st.rerun()

    section_title("2", "Competency gap-based development roadmap", "Set self-assessed current and target proficiency levels. The planner prioritises the gaps and links each one to a Workbench module and a concrete evidence milestone.")
    target_rows = [{
        "Competency ID": item.id,
        "Domain": item.domain,
        "Competency": item.statement,
        "Current level": st.session_state.get("pd_development_targets", {}).get(item.id, {}).get("current_level", 1),
        "Target level": st.session_state.get("pd_development_targets", {}).get(item.id, {}).get("target_level", 3),
        "Weight": item.weight,
    } for item in framework]
    edited_targets = st.data_editor(
        target_rows, hide_index=True, use_container_width=True,
        disabled=["Competency ID", "Domain", "Competency", "Weight"],
        column_config={
            "Current level": st.column_config.SelectboxColumn(options=[1, 2, 3, 4], required=True),
            "Target level": st.column_config.SelectboxColumn(options=[1, 2, 3, 4], required=True),
        },
        key="pd_target_editor",
    )
    if st.button("Build / update development roadmap", key="pd_build_roadmap", type="primary"):
        targets = {
            row["Competency ID"]: {
                "current_level": int(row["Current level"]),
                "target_level": int(row["Target level"]),
            } for row in edited_targets.to_dict(orient="records")
        }
        try:
            st.session_state["pd_development_targets"] = targets
            st.session_state["pd_development_roadmap"] = build_development_roadmap(framework, targets)
        except (TypeError, ValueError) as exc:
            st.error(str(exc))
    roadmap = st.session_state.get("pd_development_roadmap")
    if roadmap:
        summary_roadmap = roadmap["summary"]
        rc = st.columns(4)
        rc[0].metric("Competencies reviewed", summary_roadmap["competencies_reviewed"])
        rc[1].metric("Gaps identified", summary_roadmap["gaps_identified"])
        rc[2].metric("Critical / high", summary_roadmap["by_priority"]["Critical"] + summary_roadmap["by_priority"]["High"])
        rc[3].metric("Weighted gap points", summary_roadmap["weighted_gap_points"])
        if roadmap["items"]:
            roadmap_rows = [{
                "Priority": row["priority"],
                "Competency": f"{row['competency_id']} · {row['competency']}",
                "Current → target": f"L{row['current_level']} → L{row['target_level']}",
                "Next learning step": " ".join(row["learning_steps"]),
                "Suggested module": row["suggested_module"],
                "Evidence milestone": row["evidence_milestone"],
                "Status": row["status"],
            } for row in roadmap["items"]]
            st.dataframe(roadmap_rows, hide_index=True, use_container_width=True)
        else:
            st.success("No proficiency gaps are currently identified against the selected targets.")
        st.caption(roadmap["method"])
        st.info(roadmap["guardrail"])
        st.download_button(
            "Download competency development roadmap (JSON)",
            json.dumps(roadmap, indent=2),
            file_name="competency-development-roadmap.json",
            mime="application/json", key="pd_roadmap_download",
        )

    section_title("3", "Integrated evidence plan", "Create a product-level plan that connects evidence workstreams to decision questions and deliverables.")
    with st.form("pd_evidence_plan"):
        c1, c2 = st.columns(2)
        product = c1.text_input("Product / technology", placeholder="Product X")
        indication = c2.text_input("Indication / population", placeholder="Defined patient population")
        decision = st.text_input("Decision to support", placeholder="HTA recommendation, reimbursement, price or formulary decision")
        market = st.text_input("Target market(s)", placeholder="England, Germany, Canada…")
        submitted = st.form_submit_button("Generate integrated evidence plan")
    if submitted:
        try:
            st.session_state["pd_current_plan"] = build_evidence_plan(product, indication, decision, market)
        except ValueError as exc:
            st.error(str(exc))
    plan = st.session_state.get("pd_current_plan")
    if plan:
        st.markdown(f"**{plan['product']} · {plan['indication']}**")
        st.caption(f"Decision: {plan['decision']} · Market: {plan['market']}")
        editable = [{
            "Workstream": row["workstream"], "Decision question": row["question"],
            "Methods": row["methods"], "Deliverable": row["deliverable"],
            "Mapped competencies": ", ".join(row["competencies"]),
            "Owner": row.get("owner", ""), "Milestone": row.get("milestone", ""),
            "Priority": row.get("priority", "High"), "Status": row.get("status", "Not started"),
        } for row in plan["workstreams"]]
        edited = st.data_editor(
            editable, hide_index=True, use_container_width=True,
            disabled=["Workstream", "Decision question", "Methods", "Deliverable", "Mapped competencies"],
            column_config={
                "Priority": st.column_config.SelectboxColumn(options=["Critical", "High", "Medium", "Low"]),
                "Status": st.column_config.SelectboxColumn(options=["Not started", "In progress", "At risk", "Complete"]),
            }, key="pd_plan_editor",
        )
        plan["delivery_register"] = edited.to_dict(orient="records")
        st.download_button("Download integrated evidence plan (JSON)", json.dumps(plan, indent=2), file_name="integrated-evidence-plan.json", mime="application/json", key="pd_plan_download")

    section_title("4", "Policy-data quality review", "The existing threshold file includes official pathways, non-binding benchmarks and proxy values. They must not be presented as equivalent.")
    findings = policy_data_quality()
    needs_review = sum(1 for row in findings if row["needs_review"])
    st.metric("Threshold rows requiring source or status review", needs_review, help="Includes missing source URL/date, non-verified status, stale records and proxy/benchmark classification.")
    st.dataframe([{
        "Dataset": row["dataset"], "Record": row["record"],
        "Classification": row["classification"].replace("_", " ").title(),
        "Verified": row["verified"], "Last verified": row["last_verified"] or "Missing",
        "Issues": "; ".join(row["issues"]) or "No metadata issue flagged",
        "Source": row["source_url"],
    } for row in findings], hide_index=True, use_container_width=True,
        column_config={"Source": st.column_config.LinkColumn("Source", display_text="open")})
    st.caption("Do not interpret an indicative benchmark or proxy as an official reimbursement threshold. Re-verify policy against the primary source before using it in a real decision.")

    section_title("5", "Portfolio export", "Export the evidence register and integrated plan for review, interview preparation or a development conversation.")
    portfolio = {
        "schema_version": PORTFOLIO_SCHEMA_VERSION,
        "framework_source": "ISPOR HEOR Competencies Framework 2026",
        "framework_source_url": "https://www.ispor.org/heor-resources/heor-competencies-framework",
        "disclaimer": "Workbench operationalisation for learning and self-development; not an ISPOR certification or an independently validated credential.",
        "assessment_summary": summary,
        "competencies": progress,
        "integrated_evidence_plan": plan,
        "development_targets": st.session_state.get("pd_development_targets", {}),
        "development_roadmap": st.session_state.get("pd_development_roadmap"),
    }
    uploaded = st.file_uploader("Restore a previously exported portfolio", type=["json"], key="pd_restore")
    if uploaded is not None and st.button("Import portfolio into this session", key="pd_import"):
        try:
            restored = json.loads(uploaded.getvalue().decode("utf-8"))
            known_ids = {item.id for item in framework}
            validation = validate_portfolio(restored, known_ids)
            if not validation["valid"]:
                raise ValueError("Portfolio validation failed: " + " | ".join(validation["errors"]))
            safe = validation["data"]
            # Mutate session state only after the entire file has passed validation.
            st.session_state["professional_assessments"] = safe["competencies"]
            st.session_state["pd_development_targets"] = safe["development_targets"]
            if safe["development_targets"]:
                st.session_state["pd_development_roadmap"] = build_development_roadmap(
                    framework, safe["development_targets"]
                )
            else:
                st.session_state.pop("pd_development_roadmap", None)
            if safe["integrated_evidence_plan"] is not None:
                st.session_state["pd_current_plan"] = safe["integrated_evidence_plan"]
            else:
                st.session_state.pop("pd_current_plan", None)
            st.success("Portfolio restored after schema and competency validation. Review imported evidence before relying on it.")
            st.rerun()
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            st.error(f"Could not import portfolio: {exc}")

    st.download_button("Export professional development portfolio", json.dumps(portfolio, indent=2, default=str), file_name="heor-market-access-professional-portfolio.json", mime="application/json", key="pd_portfolio")
