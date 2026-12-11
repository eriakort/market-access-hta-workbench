"""Integrated launch-readiness planner: access, affordability, supply and sequencing."""
import pandas as pd
import streamlit as st

from ma.launch_readiness import LaunchInputs, evaluate_market, rank_launch_sequence
from ma.ui import page_header, section_title, tile_html


def render() -> None:
    page_header(
        "Analyse · Launch readiness",
        "Launch readiness & sequencing",
        "Bring payer access, evidence, regulatory status, supply, budget impact and ERP exposure "
        "into one market decision. All defaults are illustrative planning assumptions.",
        chip="Decision workbench",
    )
    section_title(1, "Market and commercial assumptions")
    c1, c2, c3 = st.columns(3)
    with c1:
        market = st.selectbox("Market", [
            "US", "England (NICE)", "Scotland (SMC)", "Canada (CDA-AMC)",
            "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)",
            "Spain (CIPM)", "Ireland (NCPE)",
        ])
        eligible = st.number_input("Eligible patients", min_value=0, value=25000, step=1000)
        lives = st.number_input("Covered lives", min_value=0, value=1000000, step=50000)
    with c2:
        list_price = st.number_input("Annual list price (local currency)", min_value=0.0, value=12000.0, step=250.0)
        discount = st.slider("Confidential discount (%)", 0, 80, 25) / 100
        erosion = st.slider("ERP / launch-price erosion allowance (%)", 0, 40, 5) / 100
    with c3:
        access = st.slider("Share clearing coverage and UM (%)", 0, 100, 65) / 100
        persistence = st.slider("12-month persistence (%)", 0, 100, 70) / 100
        capacity = st.number_input("Annual supply capacity (patients)", min_value=0, value=12000, step=500)

    section_title(2, "Uptake and affordability")
    u1, u2, u3 = st.columns(3)
    uptake = (
        u1.slider("Year 1 eligible uptake (%)", 0, 100, 8) / 100,
        u2.slider("Year 2 eligible uptake (%)", 0, 100, 15) / 100,
        u3.slider("Year 3 eligible uptake (%)", 0, 100, 25) / 100,
    )
    budget = st.number_input("Payer annual budget headroom (local currency)", min_value=0.0, value=15000000.0, step=500000.0)

    section_title(3, "Readiness evidence")
    st.caption("Score each dimension from 0% (not ready) to 100% (confirmed). Regulatory must be 100% before launch.")
    dims = {}
    cols = st.columns(4)
    for i, (key, label, default) in enumerate([
        ("regulatory", "Regulatory / local permission", 100),
        ("hta_evidence", "HTA evidence package", 75),
        ("payer_coverage", "Payer coverage position", 65),
        ("supply", "Supply and distribution", 90),
        ("field_execution", "Field / account execution", 70),
        ("medical_support", "Medical and patient support", 75),
        ("data_infrastructure", "Outcomes / data infrastructure", 55),
    ]):
        dims[key] = cols[i % 4].slider(label, 0, 100, default, key=f"launch_{key}") / 100

    try:
        result = evaluate_market(LaunchInputs(
            market=market, eligible_patients=int(eligible), covered_lives=int(lives),
            uptake=uptake, list_price=float(list_price), discount=discount,
            access_rate=access, persistence=persistence, annual_capacity=int(capacity),
            erp_erosion=erosion, budget_headroom=float(budget), **dims,
        ))
    except ValueError as exc:
        st.error(str(exc))
        return

    section_title(4, "Decision and patient / budget envelope")
    a, b, c, d = st.columns(4)
    tone = "positive" if result["decision"] == "Go" else "caution" if result["decision"] == "Conditional go" else "negative"
    a.markdown(tile_html("Recommendation", result["decision"], "planning decision", tone=tone), unsafe_allow_html=True)
    b.markdown(tile_html("Readiness score", f"{result['readiness_score']:.1f}/100", "weighted dimensions"), unsafe_allow_html=True)
    c.markdown(tile_html("Effective access", f"{result['weighted_access']:.1%}", "coverage × persistence"), unsafe_allow_html=True)
    d.markdown(tile_html("Net price", f"{result['net_price']:,.0f}", "after discount and ERP allowance"), unsafe_allow_html=True)

    frame = pd.DataFrame(result["years"])
    frame = frame.rename(columns={
        "year": "Year", "uptake": "Eligible uptake", "demand_patients": "Uncapped demand",
        "treated_patients": "Patients treated", "capacity_shortfall": "Capacity shortfall",
        "net_price": "Net price", "budget_impact": "Annual budget impact", "pmpm": "PMPM",
    })
    st.dataframe(frame, hide_index=True, use_container_width=True,
                 column_config={"Eligible uptake": st.column_config.NumberColumn(format="%.1%"),
                                "Uncapped demand": st.column_config.NumberColumn(format="%.0f"),
                                "Patients treated": st.column_config.NumberColumn(format="%.0f"),
                                "Capacity shortfall": st.column_config.NumberColumn(format="%.0f"),
                                "Annual budget impact": st.column_config.NumberColumn(format="%.0f"),
                                "PMPM": st.column_config.NumberColumn(format="%.2f")})
    if result["flags"]:
        st.warning("Resolve these launch risks before treating the recommendation as executable.")
        for flag in result["flags"]:
            st.markdown(f"- {flag}")
    else:
        st.success("No configured launch gates are currently flagged. This is not a substitute for local sign-off.")

    section_title(5, "What changes the sequence?")
    st.caption("Priority combines readiness, a capped Year-1 demand signal and a penalty for unresolved risks. "
               "It is a transparent teaching heuristic, not an optimisation or a forecast.")
    other = st.checkbox("Include an illustrative second market to compare sequencing")
    if other:
        second_market = st.selectbox("Comparison market", [m for m in [
            "US", "England (NICE)", "Scotland (SMC)", "Canada (CDA-AMC)",
            "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)", "Spain (CIPM)", "Ireland (NCPE)"
        ] if m != market])
        second = evaluate_market(LaunchInputs(
            market=second_market, eligible_patients=int(eligible), covered_lives=int(lives),
            uptake=uptake, list_price=float(list_price), discount=discount,
            access_rate=access, persistence=persistence, annual_capacity=int(capacity),
            erp_erosion=erosion, budget_headroom=float(budget),
            regulatory=dims["regulatory"], hta_evidence=dims["hta_evidence"],
            payer_coverage=dims["payer_coverage"], supply=dims["supply"],
            field_execution=dims["field_execution"], medical_support=dims["medical_support"],
            data_infrastructure=dims["data_infrastructure"],
        ))
        sequence = rank_launch_sequence([result, second])
        st.dataframe(pd.DataFrame(sequence), hide_index=True, use_container_width=True)
    st.download_button(
        "Export launch assessment (.csv)", pd.DataFrame(result["years"]).to_csv(index=False),
        file_name=f"{market.lower().replace(' ', '_')}_launch_assessment.csv",
        mime="text/csv",
    )
    with st.expander("Interpretation and limitations"):
        st.markdown(
            "- Coverage and persistence are combined multiplicatively; real patient journeys have distinct transition rates.\n"
            "- Budget impact is gross drug spend after the assumed discount and ERP allowance; it excludes administration, "
            "rebate timing, offsets, taxes, confidential contract mechanics and displaced care.\n"
            "- ERP erosion is entered as a scenario assumption; the tool does not infer statutory baskets or launch rules.\n"
            "- A high score cannot override a regulatory or supply hard stop. Local legal, regulatory, HTA, supply and payer "
            "teams must confirm every gate before launch."
        )
