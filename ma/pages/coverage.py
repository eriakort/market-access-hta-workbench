"""US payer coverage and utilisation management: design the access a product gets."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma import data, model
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
