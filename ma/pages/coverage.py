"""US payer coverage and utilisation management: design the access a product gets."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma import data, model
from ma.coverage_design import UTMDesign, evaluate_utm_design
from ma.ui import BORDER, INK, MUTED, TEAL, page_header, pill_html, section_title, tile_html

TIER_LABELS = {0: "Not covered", 1: "Tier 1 — generic", 2: "Tier 2 — preferred brand",
               3: "Tier 3 — non-preferred brand", 4: "Specialty tier"}


def _segments_from(edited: pd.DataFrame) -> list[model.Segment]:
    out = []
    for _, r in edited.iterrows():
        out.append(model.Segment(
            name=str(r["segment"]), share=float(r["share"]), covered=bool(r["covered"]),
            tier=int(r["tier"]), pa_pass=float(r["pa_pass"]), step_pass=float(r["step_pass"]),
            reauth_pass=float(r["reauth_pass"]), adherence=float(r["adherence"]),
        ))
    return out


def _access_chart(segments: list[model.Segment]) -> go.Figure:
    names = [s.name for s in segments]
    values = [s.access * 100 for s in segments]
    colours = [TEAL if s.access > 0 else "#B42318" for s in segments]
    fig = go.Figure(go.Bar(x=values, y=names, orientation="h", marker_color=colours,
                           text=[f"{v:,.0f}%" for v in values], textposition="outside"))
    fig.update_layout(height=300, margin=dict(l=10, r=30, t=10, b=10), plot_bgcolor="white",
                      xaxis_title="Share of patients who reach therapy", xaxis=dict(range=[0, 105],
                                                                                   gridcolor=BORDER),
                      yaxis=dict(autorange="reversed"))
    return fig


def render():
    page_header(
        "Payer · US access", "Coverage, tiering and utilisation management",
        "In the US a product is not launched until it is covered, tiered and survivable through prior "
        "authorisation. Edit the segments and watch access move.", chip="Interactive model")

    section_title(1, "The segments you are selling into",
                  "Shares are the US insured population. Frictions are the share of patients who clear each hurdle.")
    seg_df = data.payer_segments()
    editor = pd.DataFrame({
        "segment": seg_df["segment"],
        "share": seg_df["share"].astype(float),
        "covered": seg_df["covered"] == "True",
        "tier": seg_df["tier"].astype(int),
        "pa_pass": seg_df["pa_pass"].astype(float),
        "step_pass": seg_df["step_pass"].astype(float),
        "reauth_pass": seg_df["reauth_pass"].astype(float),
        "adherence": seg_df["adherence"].astype(float),
    })
    edited = st.data_editor(
        editor, hide_index=True, use_container_width=True, key="coverage_editor",
        disabled=["segment"],
        column_config={
            "segment": st.column_config.TextColumn("Segment", width="medium"),
            "share": st.column_config.NumberColumn("Share", min_value=0.0, max_value=1.0,
                                                    step=0.01, format="%.2f"),
            "covered": st.column_config.CheckboxColumn("Covered", width="small"),
            "tier": st.column_config.NumberColumn("Tier", min_value=0, max_value=4, step=1),
            "pa_pass": st.column_config.NumberColumn("Clears PA", min_value=0.0, max_value=1.0,
                                                      step=0.01, format="%.2f"),
            "step_pass": st.column_config.NumberColumn("Clears step", min_value=0.0, max_value=1.0,
                                                        step=0.01, format="%.2f"),
            "reauth_pass": st.column_config.NumberColumn("Stays on therapy", min_value=0.0, max_value=1.0,
                                                          step=0.01, format="%.2f"),
            "adherence": st.column_config.NumberColumn("Adherent", min_value=0.0, max_value=1.0,
                                                        step=0.01, format="%.2f"),
        },
    )
    segments = _segments_from(edited)
    weighted = model.weighted_access(segments)

    section_title(2, "What access are you actually buying?",
                  "Weighted access is the share of the insured population that reaches and stays on therapy.")
    tiles = st.columns(3)
    tiles[0].markdown(tile_html("Weighted access", f"{weighted * 100:,.1f}%",
                                "of the whole insured population",
                                tone="positive" if weighted > 0.35 else "caution"), unsafe_allow_html=True)
    covered_share = sum(s.share for s in segments if s.covered)
    tiles[1].markdown(tile_html("Covered share", f"{covered_share * 100:,.0f}%",
                                "lives under a policy that covers the drug"), unsafe_allow_html=True)
    best = max(segments, key=lambda s: s.access) if segments else None
    tiles[2].markdown(tile_html("Best segment", f"{best.access * 100:,.0f}%" if best else "—",
                                best.name if best else ""), unsafe_allow_html=True)
    st.plotly_chart(_access_chart(segments), use_container_width=True)

    section_title(3, "Follow one patient through the hurdles",
                  "A patient is lost at each step. Multiply the steps and you get the access number above.")
    choice = st.selectbox("Segment", [s.name for s in segments], key="coverage_segment")
    cohort = st.slider("Patients your sales team identifies", 100, 20_000, 2_000, step=100,
                       key="coverage_cohort")
    segment = next(s for s in segments if s.name == choice)
    flow = model.patient_flow(cohort, segment)
    funnel = go.Figure(go.Funnel(
        y=[label for label, _ in flow], x=[count for _, count in flow],
        textinfo="value+percent initial", marker={"color": [INK, MUTED, "#4B5563", TEAL, "#0E7490"][:len(flow)]},
    ))
    funnel.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(funnel, use_container_width=True)
    st.caption(f"{segment.name}: {flow[0][1]:,} patients start, {flow[-1][1]:,.0f} are still on therapy. "
               f"Tier: {TIER_LABELS.get(segment.tier, segment.tier)}.")

    section_title(4, "Design the utilisation management",
                  "Every criterion you add protects the budget and costs you patients. Make each one defensible.")
    c1, c2 = st.columns(2)
    bmi = c1.slider("BMI threshold for coverage", 25, 40, 30, key="utm_bmi")
    comorbidity = c1.checkbox("Require a documented comorbidity", value=True, key="utm_comorbid")
    specialist = c1.checkbox("Prescriber must be a specialist", value=False, key="utm_specialist")
    step = c2.checkbox("Step therapy through an existing agent", value=True, key="utm_step")
    reauth = c2.selectbox("Reauthorisation period", ["None", "6 months", "12 months"], index=1,
                          key="utm_reauth")
    qty = c2.checkbox("Quantity limit per month", value=False, key="utm_qty")

    criteria = [f"- Documented BMI ≥ {bmi} kg/m² at initiation."]
    if comorbidity:
        criteria.append("- At least one weight-related comorbidity (type 2 diabetes, hypertension, "
                        "dyslipidaemia, obstructive sleep apnoea).")
    if specialist:
        criteria.append("- Prescribed by, or in consultation with, an endocrinologist or obesity specialist.")
    if step:
        criteria.append("- Trial and failure of, or intolerance to, at least one formulary weight-management "
                        "agent for ≥ 3 months.")
    if reauth != "None":
        criteria.append(f"- Reauthorisation every {reauth.lower()} with documented ≥ 5% weight loss.")
    if qty:
        criteria.append("- Quantity limit of one 28-day supply per 28 days.")

    frictions = sum([comorbidity, specialist, step, qty, reauth != "None", bmi >= 32])
    simulated = model.Segment("Your design", 1.0, True, 3,
                              pa_pass=max(0.2, 0.95 - 0.09 * frictions),
                              step_pass=0.85 if step else 0.98,
                              reauth_pass={"None": 1.0, "6 months": 0.78, "12 months": 0.88}[reauth],
                              adherence=0.55)
    c_left, c_right = st.columns([1.4, 1])
    with c_left:
        st.markdown("**Prior-authorisation criteria as a payer would write them**")
        st.markdown("\n".join(criteria))
        st.download_button("Download criteria (.md)", "\n".join(criteria),
                           file_name="pa_criteria.md", key="utm_download")
    with c_right:
        st.markdown(tile_html("Access under your design", f"{simulated.access * 100:,.0f}%",
                              f"{frictions} active restrictions", tone="caution"), unsafe_allow_html=True)
        st.markdown(
            f"Compared with an unrestricted brand at 85%, your criteria remove "
            f"**{(0.85 - simulated.access) * 100:,.0f} percentage points** of access. "
            "A payer wants that trade; a patient waits longer for treatment. "
            "Defending the criterion clinically — not commercially — is the job.")

    with st.expander("What a payer is really testing, and how to answer it"):
        st.markdown(
            "Utilisation management is a budget instrument dressed as a clinical one. Three questions sit "
            "behind every criterion:\n\n"
            "1. **Is the population in the label the population I manage?** Narrow criteria move spend to "
            "patients most likely to benefit, which also improves the observed effect size.\n"
            "2. **Can I audit it?** A criterion nobody can check from claims data is a criterion that will be "
            "removed at the first appeal.\n"
            "3. **What does it cost me in administration?** PA programmes cost the plan money per review, so "
            "plans prefer a tight criterion on a small population to a loose one on a large one.\n\n"
            "The commercial answer is never 'remove the criterion'. It is to offer a rebate tied to the "
            "criterion, so the plan keeps its control and improves its net cost.")
        st.caption("Segment frictions are teaching assumptions, not published rates; the statutory coverage "
                   "rules (Medicaid weight-loss exclusion, 340B pricing) are sourced in the table on the "
                   "data files.")


    section_title(5, "Stress-test your coverage policy",
                  "This second model separates policy rules from assumed approval rates and prices the administrative burden.")
    u1, u2, u3 = st.columns(3)
    with u1:
        eligible = st.number_input("Annual eligible patients", min_value=0, value=5000, step=250,
                                   key="utm_eligible")
        pa_rate = st.slider("Initial PA approval", 0, 100, 70, key="utm_pa_rate") / 100
        appeal_rate = st.slider("Denied cases appealed", 0, 100, 40, key="utm_appeal_rate") / 100
        appeal_success = st.slider("Appeal success", 0, 100, 50, key="utm_appeal_success") / 100
    with u2:
        step_rate = st.slider("Step therapy completion", 0, 100, 80, key="utm_step_rate") / 100
        reauth_rate = st.slider("Reauthorisation approval", 0, 100, 75, key="utm_reauth_rate") / 100
        persistence = st.slider("Persistence after reauthorisation", 0, 100, 60,
                                key="utm_persistence") / 100
        label_min, label_max = st.columns(2)
        label_bmi_min = label_min.number_input("Label BMI minimum", min_value=0.0, value=27.0,
                                               step=1.0, key="utm_label_bmi_min")
        label_bmi_max = label_max.number_input("Label BMI maximum", min_value=0.0, value=40.0,
                                               step=1.0, key="utm_label_bmi_max")
        pa_bmi_min = st.number_input("Your PA BMI minimum", min_value=0.0, value=float(bmi),
                                     step=1.0, key="utm_pa_bmi_min")
    with u3:
        label_comorbidity = st.checkbox("Label requires comorbidity", value=False,
                                        key="utm_label_comorbidity")
        step_compatible = st.checkbox("Step requirement is label-compatible", value=True,
                                      key="utm_step_compatible")
        quantity_days = st.number_input("Quantity limit (days)", min_value=1, value=28,
                                        step=1, key="utm_quantity_days")
        labelled_days = st.number_input("Labelled supply interval (days)", min_value=1, value=28,
                                        step=1, key="utm_labelled_days")
        reauth_months = st.selectbox("Reauthorisation interval (months)",
                                     [0, 3, 6, 9, 12, 18, 24], index=4,
                                     format_func=lambda v: "None" if v == 0 else str(v),
                                     key="utm_reauth_months")
    st.markdown("**Administrative workload assumptions**")
    a1, a2, a3, a4 = st.columns(4)
    pa_minutes = a1.number_input("Minutes per PA", min_value=0.0, value=12.0, step=1.0,
                                 key="utm_pa_minutes")
    appeal_minutes = a2.number_input("Minutes per appeal", min_value=0.0, value=20.0, step=1.0,
                                     key="utm_appeal_minutes")
    reauth_minutes = a3.number_input("Minutes per reauthorisation", min_value=0.0, value=8.0,
                                     step=1.0, key="utm_reauth_minutes")
    review_cost = a4.number_input("Cost per review ($)", min_value=0.0, value=18.0, step=1.0,
                                  key="utm_review_cost")
    try:
        design = UTMDesign(
            eligible_patients=int(eligible), pa_approval_rate=pa_rate, appeal_rate=appeal_rate,
            appeal_success_rate=appeal_success, step_completion_rate=step_rate,
            reauthorisation_rate=reauth_rate, persistence_rate=persistence,
            pa_minutes=pa_minutes, appeal_minutes=appeal_minutes, reauth_minutes=reauth_minutes,
            cost_per_review=review_cost, pa_bmi_min=pa_bmi_min,
            label_bmi_min=label_bmi_min, label_bmi_max=label_bmi_max,
            comorbidity_required=bool(comorbidity), label_requires_comorbidity=label_comorbidity,
            step_required=bool(step), step_label_compatible=step_compatible,
            quantity_limit_days=int(quantity_days), labelled_supply_days=int(labelled_days),
            reauthorisation_months=int(reauth_months),
        )
        result = evaluate_utm_design(design)
        flow_df = pd.DataFrame([
            {"Stage": label.replace("_", " ").title(), "Patients": round(value)}
            for label, value in result["patients"].items()
        ])
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Patients persistent", f"{result['patients']['persistent']:,.0f}")
        k2.metric("Eligible-to-persistent", f"{result['access_rate']:.1%}")
        k3.metric("Admin hours", f"{result['admin_hours']:,.0f}")
        k4.metric("Admin cost", f"$ {result['admin_cost']:,.0f}")
        st.dataframe(flow_df, hide_index=True, use_container_width=True)
        for finding in result["findings"]:
            (st.error if finding["severity"] == "Critical" else st.warning)(
                f"{finding['severity']}: {finding['message']}")
        if not result["findings"]:
            st.success(result["decision"])
        st.download_button("Download patient flow (.csv)", flow_df.to_csv(index=False),
                           file_name="coverage_patient_flow.csv", mime="text/csv",
                           key="utm_flow_csv")
        rationale = st.text_area(
            "Coverage rationale (150 words): explain why each restriction is clinically defensible, "
            "how exceptions/appeals work, and the access–affordability trade-off.",
            height=130, key="utm_rationale")
        if rationale.strip():
            st.caption(f"{len(rationale.split())} words. Aim for 150; distinguish evidence from payer assumptions.")
        st.caption(result["interpretation"])
    except ValueError as exc:
        st.error(f"Resolve the input issue before interpreting the model: {exc}")


    section_title(6, "Translate access into segment-level payer economics",
                  "Connect the coverage assumptions above to eligible lives, net price, payer budget and PMPM.")
    from ma.payer_strategy import PayerSegment, evaluate_payer_portfolio

    lives = st.number_input("Covered lives in the portfolio", min_value=0, value=1_000_000,
                            step=50_000, key="portfolio_covered_lives")
    strategy_rows = []
    for payer_segment in segments:
        access = payer_segment.access if payer_segment.covered else 0.0
        strategy_rows.append({
            "segment": payer_segment.name,
            "lives_share": payer_segment.share,
            "eligible_rate": 0.05,
            "access_rate": access,
            "gross_annual_price": 12000.0,
            "rebate_rate": 0.20,
            "admin_cost_per_eligible": 100.0,
        })
    strategy_df = pd.DataFrame(strategy_rows)
    strategy_edit = st.data_editor(
        strategy_df, hide_index=True, use_container_width=True, key="payer_economics_editor",
        disabled=["segment"],
        column_config={
            "lives_share": st.column_config.NumberColumn("Lives share", min_value=0.0, max_value=1.0,
                                                          step=0.01, format="%.2f"),
            "eligible_rate": st.column_config.NumberColumn("Eligible share", min_value=0.0, max_value=1.0,
                                                            step=0.01, format="%.2f"),
            "access_rate": st.column_config.NumberColumn("Eligible-to-treated", min_value=0.0, max_value=1.0,
                                                          step=0.01, format="%.2f"),
            "gross_annual_price": st.column_config.NumberColumn("Gross annual price ($)", min_value=0.0,
                                                                 step=100.0),
            "rebate_rate": st.column_config.NumberColumn("Rebate", min_value=0.0, max_value=1.0,
                                                          step=0.01, format="%.2f"),
            "admin_cost_per_eligible": st.column_config.NumberColumn("Admin cost / eligible ($)",
                                                                      min_value=0.0, step=10.0),
        },
    )
    try:
        portfolio = evaluate_payer_portfolio(
            int(lives),
            [PayerSegment(name=row["segment"], **{k: v for k, v in row.items() if k != "segment"})
             for row in strategy_edit.to_dict(orient="records")],
        )
        totals = portfolio["totals"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Treated patients", f"{totals['treated_patients']:,.0f}")
        m2.metric("Weighted access", f"{totals['weighted_access_rate']:.1%}")
        m3.metric("Annual payer cost", f"$ {totals['payer_cost']:,.0f}")
        m4.metric("PMPM", f"$ {totals['pmpm']:,.2f}")
        economics_df = pd.DataFrame(portfolio["segments"])
        st.dataframe(economics_df[[
            "segment", "covered_lives", "eligible_patients", "treated_patients", "net_price",
            "drug_spend", "administrative_cost", "payer_cost",
        ]].rename(columns={
            "segment": "Payer segment", "covered_lives": "Covered lives",
            "eligible_patients": "Eligible patients", "treated_patients": "Treated patients",
            "net_price": "Net price ($)", "drug_spend": "Drug spend ($)",
            "administrative_cost": "Administration ($)", "payer_cost": "Total payer cost ($)",
        }), hide_index=True, use_container_width=True)
        st.download_button("Download payer economics (.csv)", economics_df.to_csv(index=False),
                           file_name="payer_segment_economics.csv", mime="text/csv",
                           key="payer_economics_csv")
        st.caption(portfolio["interpretation"])
    except ValueError as exc:
        st.error(f"Resolve the payer portfolio inputs before interpreting results: {exc}")
