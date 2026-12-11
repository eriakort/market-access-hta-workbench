"""Interactive HEOR Academy: corrected curriculum and core model workbench."""
from __future__ import annotations
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from ma import academy_models as models
from ma.academy_curriculum import TRACKS, stage_key, stages_for_category
from ma.ui import page_header
from ma.account_data import save_user_progress


def _progress() -> set[str]:
    return st.session_state.setdefault("academy_completed", set())


def _render_diagnostic_workbench() -> None:
    st.subheader("Diagnostic decision-tree workbench")
    st.caption("Illustrative inputs per person. Replace teaching assumptions with sourced estimates before evaluation.")
    c1, c2, c3 = st.columns(3)
    with c1:
        prevalence = st.slider("Disease prevalence", 0.01, 0.80, 0.20, 0.01, key="academy_prev")
        sensitivity = st.slider("Test sensitivity", 0.50, 1.00, 0.90, 0.01, key="academy_sens")
    with c2:
        specificity = st.slider("Test specificity", 0.50, 1.00, 0.90, 0.01, key="academy_spec")
        test_cost = st.number_input("Test cost", min_value=0.0, value=50.0, step=5.0, key="academy_test_cost")
    with c3:
        treatment_cost = st.number_input("Treatment cost", min_value=0.0, value=1200.0, step=50.0, key="academy_treat_cost")
        qaly_gain = st.number_input("QALY gain if true positive treated", min_value=0.0, value=0.20, step=0.01, key="academy_treat_gain")
    false_positive_loss = st.number_input("QALY loss from unnecessary treatment", min_value=0.0, value=0.005, step=0.001, format="%.3f", key="academy_fp_loss")
    test = models.diagnostic_strategy(prevalence, sensitivity, specificity, test_cost, treatment_cost, qaly_gain, false_positive_loss)
    with st.expander("Define comparator: clinical assessment without the new test"):
        clinical_sens = st.slider("Clinical sensitivity", 0.10, 1.00, 0.65, 0.01, key="academy_clin_sens")
        clinical_spec = st.slider("Clinical specificity", 0.10, 1.00, 0.75, 0.01, key="academy_clin_spec")
        clinical_cost = st.number_input("Treatment cost under comparator", min_value=0.0, value=1200.0, step=50.0, key="academy_clin_cost")
    comparator = models.diagnostic_strategy(prevalence, clinical_sens, clinical_spec, 0.0, clinical_cost, qaly_gain, false_positive_loss)
    result = models.compare_diagnostic_strategies(test, comparator)
    branches = pd.DataFrame([{"Branch": name.replace("_", " ").title(), "Probability": value}
                             for name, value in test["branches"].items()])
    st.dataframe(branches, hide_index=True, use_container_width=True)
    st.caption(f"Branch probabilities sum to {branches['Probability'].sum():.3f}.")
    a, b = st.columns(2)
    a.metric("Test strategy expected cost", f"{test['expected_cost']:,.2f}")
    b.metric("Test strategy incremental QALY gain vs untreated baseline", f"{test['expected_qaly_gain']:.4f}")
    x, y, z = st.columns(3)
    x.metric("Incremental cost vs clinical assessment", f"{result['incremental_cost']:,.2f}")
    y.metric("Incremental QALYs", f"{result['incremental_qaly']:.4f}")
    z.metric("ICER (only if ΔQALY > 0)", "—" if result["icer"] is None else f"{result['icer']:,.0f}")
    st.info("Introductory expected-value tree. Downstream adverse events, test complications, treatment duration and long-term outcomes are not included.")


def _render_markov_workbench() -> None:
    st.subheader("Comparative cohort Markov workbench")
    st.caption("Three states: Stable → Progressed → Dead. Each transition row must sum to 1.")
    st.warning("Illustrative teaching parameters only — not clinical evidence or a reimbursement threshold.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Comparator transitions**")
        b_sp = st.slider("Stable → Progressed", 0.00, 0.50, 0.10, 0.01, key="mk_b_sp")
        b_sd = st.slider("Stable → Dead", 0.00, 0.20, 0.02, 0.01, key="mk_b_sd")
        b_ps = st.slider("Progressed → Stable", 0.00, 0.30, 0.05, 0.01, key="mk_b_ps")
        b_pd = st.slider("Progressed → Dead", 0.00, 0.70, 0.15, 0.01, key="mk_b_pd")
    with right:
        st.markdown("**Intervention transitions**")
        a_sp = st.slider("Stable → Progressed (intervention)", 0.00, 0.50, 0.07, 0.01, key="mk_a_sp")
        a_sd = st.slider("Stable → Dead (intervention)", 0.00, 0.20, 0.02, 0.01, key="mk_a_sd")
        a_ps = st.slider("Progressed → Stable (intervention)", 0.00, 0.30, 0.08, 0.01, key="mk_a_ps")
        a_pd = st.slider("Progressed → Dead (intervention)", 0.00, 0.70, 0.13, 0.01, key="mk_a_pd")

    def matrix(sp, sd, ps, pd_):
        if sp + sd > 1 or ps + pd_ > 1:
            return None
        return [[1 - sp - sd, sp, sd], [ps, 1 - ps - pd_, pd_], [0, 0, 1]]
    bm, am = matrix(b_sp, b_sd, b_ps, b_pd), matrix(a_sp, a_sd, a_ps, a_pd)
    if bm is None or am is None:
        st.error("Outgoing transition probabilities exceed 1. Reduce inputs; invalid rows are not clipped or renormalised.")
        return
    c1, c2, c3 = st.columns(3)
    cycles = c1.slider("Cycles", 1, 40, 20, key="academy_cycles")
    discount = c2.slider("Annual discount rate (%)", 0.0, 10.0, 3.5, 0.5, key="academy_discount") / 100
    threshold = c3.number_input("WTP threshold per QALY", min_value=0.0, value=30000.0, step=1000.0, key="academy_wtp")
    st.markdown("**State costs per cycle**")
    r1, r2 = st.columns(2)
    with r1:
        bc = [st.number_input(f"Comparator cost — {name}", min_value=0.0, value=value, step=50.0, key=f"mkbc{i}")
              for i, (name, value) in enumerate([("Stable", 200.0), ("Progressed", 1800.0), ("Dead", 0.0)])]
    with r2:
        ac = [st.number_input(f"Intervention cost — {name}", min_value=0.0, value=value, step=50.0, key=f"mkac{i}")
              for i, (name, value) in enumerate([("Stable", 350.0), ("Progressed", 1500.0), ("Dead", 0.0)])]
    utility = [st.number_input(f"Utility — {name}", min_value=0.0, max_value=1.0, value=value, step=0.01, key=f"mku{i}")
               for i, (name, value) in enumerate([("Stable", 0.90), ("Progressed", 0.60), ("Dead", 0.0)])]
    a = models.run_cohort_markov(am, utility, ac, cycles, discount, discount, absorbing_states=[2])
    b = models.run_cohort_markov(bm, utility, bc, cycles, discount, discount, absorbing_states=[2])
    result = models.compare_markov_strategies(a, b, threshold)
    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Intervention total cost", f"{a.total_cost:,.0f}")
    d2.metric("Intervention total QALYs", f"{a.total_qalys:.3f}")
    d3.metric("Incremental cost", f"{result['incremental_cost']:,.0f}")
    d4.metric("Incremental QALYs", f"{result['incremental_qaly']:.3f}")
    st.metric("Incremental net monetary benefit", f"{result['incremental_nmb']:,.0f}")
    st.caption("Half-cycle correction is on. Rewards use mean start/end occupancy and are discounted at the cycle midpoint. Cycle length is one year.")
    trace = pd.DataFrame(a.trace, columns=["Stable", "Progressed", "Dead"])
    trace["Cycle"] = np.arange(len(trace))
    st.plotly_chart(px.line(trace, x="Cycle", y=["Stable", "Progressed", "Dead"], title="Intervention cohort trace"), use_container_width=True)
    if st.button("Run parameter-level transition PSA (teaching prior)", key="academy_run_psa"):
        psa = models.markov_psa(am, bm, utility, utility, ac, bc, cycles,
                                [0, 10000, 20000, 30000, 50000, 100000], iterations=1000)
        ceac = pd.DataFrame({"WTP threshold": psa["thresholds"], "Probability cost-effective": psa["ceac"]})
        st.dataframe(ceac, hide_index=True, use_container_width=True)
        st.plotly_chart(px.line(ceac, x="WTP threshold", y="Probability cost-effective", title="CEAC from sampled transition probabilities"), use_container_width=True)
        st.caption("PSA recalculates both models after Dirichlet sampling of transition rows. Concentration is an illustrative teaching prior; costs and utilities remain fixed.")


def render(track_key: str | None = None) -> None:
    page_header("HEOR Academy", "Learn by building, breaking and defending models",
                "Corrected two-pathway curriculum and a validated modelling workbench. Inputs are teaching examples.")
    if track_key is None:
        chosen = st.radio("Learning pathway", ["Graduate foundations", "Entry-level professional"], horizontal=True)
        track_key = "graduate" if chosen.startswith("Graduate") else "professional"
    track = TRACKS[track_key]
    completed = st.session_state.setdefault("academy_completed", set())
    stages = track["stages"]
    done = sum(stage_key(track_key, stage["id"]) in completed for stage in stages)
    st.progress(done / len(stages))
    st.caption(f"{done} of {len(stages)} stages completed in this pathway.")
    category = st.selectbox("Filter curriculum by domain", ["All", "HEOR", "Market Access", "HTA", "Uncertainty", "Clinical evidence"])
    visible = stages_for_category(track_key, category)
    labels = {f"{s['id']} · {s['title']}": s for s in visible}
    selected = st.selectbox("Curriculum stage", list(labels))
    stage = labels[selected]
    st.markdown(f"**Learning outcome:** {stage['outcome']}")
    st.caption(f"Primary domain: {stage['primary']} · Related: {', '.join(stage['secondary'])}")
    with st.expander("Stage brief and evidence expectations", expanded=True):
        st.markdown("**Required output:** A concise, reproducible work product demonstrating the stated learning outcome.")
        st.markdown("- Record source, population, unit, time horizon and transformation for each material parameter.")
        st.markdown("- Distinguish evidence uncertainty from structural and methodological uncertainty.")
        st.markdown("- Document validation checks; process completion is not proof of evidence certainty.")
        evidence = st.text_area("Work-product reference and defence notes", height=110, key=f"academy_notes_{stage['id']}")
        if st.button("Mark stage complete", key=f"academy_complete_{stage['id']}"):
            if len(evidence.strip()) < 40:
                st.warning("Add a substantive work-product reference and defence (at least 40 characters).")
            else:
                completed.add(stage_key(track_key, stage["id"]))
                st.session_state["academy_completed"] = completed
                progress = st.session_state.setdefault("persistent_progress", {})
                progress["academy_completed"] = completed
                try:
                    save_user_progress(progress)
                    if st.session_state.get("ma_guest_mode"):
                        st.success("Stage completion saved for this guest session only.")
                    else:
                        st.success("Stage completion saved to your account.")
                    st.rerun()
                except Exception as exc:
                    completed.discard(stage_key(track_key, stage["id"]))
                    st.session_state["academy_completed"] = completed
                    progress["academy_completed"] = completed
                    st.error(f"Could not save stage completion: {exc}")
    st.markdown("---")
    st.subheader("Interactive model workbench")
    tab1, tab2 = st.tabs(["Diagnostic decision tree", "Comparative Markov + PSA"])
    with tab1:
        _render_diagnostic_workbench()
    with tab2:
        _render_markov_workbench()
