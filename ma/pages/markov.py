"""Markov cohort builder: build the structure, read the trace, defend the ICER.

The maths lives in ma/markov.py; this page only collects inputs and formats the
results. Every number on screen is editable, because the point is to feel which
assumption moves the answer.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma import markov
from ma.pages.model_workspace_ui import (
    apply_pending_workspace, collect_workspace_inputs, render_workspace_manager,
)
from ma.ui import BORDER, INK, MUTED, TEAL, page_header, pill_html, section_title, tile_html

TONES = {"Dominant": "positive", "Cost-effective": "positive", "Above threshold": "caution",
         "Dominated": "negative", "No health gain": "negative"}


def _matrix_editor(model: markov.MarkovModel, key: str, initial_matrix=None) -> tuple[np.ndarray, list[str]]:
    """Editable transition grid; returns a valid matrix plus any warnings.

    A row that does not sum to 1 is renormalised so the page stays usable, but
    the learner is told — in a real submission an unbalanced row is a defect,
    not a rounding detail.
    """
    names = list(model.state_names)
    matrix = np.asarray(initial_matrix, dtype=float) if initial_matrix is not None else model.transition
    frame = pd.DataFrame(matrix, index=names, columns=names)
    edited = st.data_editor(
        frame, key=key, use_container_width=True,
        column_config={c: st.column_config.NumberColumn(c, min_value=0.0, max_value=1.0,
                                                       format="%.3f", step=0.005) for c in names},
    )
    raw = np.nan_to_num(edited.to_numpy(dtype=float), nan=0.0)
    raw = np.clip(raw, 0.0, None)
    totals = raw.sum(axis=1)
    fixed = raw.copy()
    warnings: list[str] = []
    for i, total in enumerate(totals):
        if total <= 1e-9:
            fixed[i, :] = 0.0
            fixed[i, i] = 1.0
            warnings.append(f"Row **{names[i]}** had no probability in it; it was set to stay in place.")
        elif abs(total - 1.0) > 1e-6:
            fixed[i, :] = raw[i, :] / total
            warnings.append(f"Row **{names[i]}** summed to {total:.3f} and was renormalised to 1.")
    return fixed, warnings


def _build(name: str, states: list[markov.State], matrix: np.ndarray, start_state: str,
           cycles: int, cycle_length: float, discount_rate: float, half_cycle: bool) -> markov.MarkovModel:
    start = [0.0] * len(states)
    start[[s.name for s in states].index(start_state)] = 1.0
    return markov.MarkovModel(
        name=name, states=tuple(states), transition=matrix, start=tuple(start),
        cycles=int(cycles), cycle_length=float(cycle_length),
        discount_rate=float(discount_rate), half_cycle=bool(half_cycle),
    )


def _trace_chart(treated: markov.CohortResult, control: markov.CohortResult | None,
                 show_control: bool) -> go.Figure:
    fig = go.Figure()
    palette = [TEAL, "#F59E0B", "#991B1B", "#1E3A8A"]
    for i, name in enumerate(treated.state_names):
        fig.add_trace(go.Scatter(
            x=list(range(len(treated.trace))), y=treated.trace[:, i], mode="lines", name=f"{name} (drug)",
            stackgroup="drug", line=dict(width=0.6, color=palette[i % len(palette)]),
            hovertemplate=f"{name}: %{{y:.1%}}<extra>Tirzepatide</extra>"))
    if show_control and control is not None:
        for i, name in enumerate(control.state_names):
            fig.add_trace(go.Scatter(
                x=list(range(len(control.trace))), y=control.trace[:, i], mode="lines",
                name=f"{name} (standard care)", line=dict(width=1.4, dash="dot",
                                                          color=palette[i % len(palette)]),
                hovertemplate=f"{name}: %{{y:.1%}}<extra>Standard care</extra>"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Cycle (years)", yaxis_title="Share of cohort",
                      yaxis=dict(range=[0, 1], tickformat=".0%"),
                      legend=dict(orientation="h", y=-0.22))
    return fig


def _sensitivity_chart(base: float, bars: list[markov.SensitivityBar]) -> tuple[go.Figure, list[str]]:
    finite = [b for b in bars if np.isfinite(b.icer_low) and np.isfinite(b.icer_high)]
    skipped = [b.label for b in bars if b not in finite]
    fig = go.Figure()
    for bar in reversed(finite):
        lo, hi = min(bar.icer_low, bar.icer_high), max(bar.icer_low, bar.icer_high)
        fig.add_trace(go.Bar(
            y=[bar.label], x=[hi - lo], base=lo, orientation="h", marker_color=TEAL,
            showlegend=False,
            hovertemplate=(f"{bar.label}<br>low end: {bar.icer_low:,.0f}<br>"
                           f"high end: {bar.icer_high:,.0f}<extra></extra>")))
    if np.isfinite(base):
        fig.add_vline(x=base, line_dash="dash", line_color=INK,
                      annotation_text="base case", annotation_position="top")
    fig.update_layout(height=60 + 46 * max(len(finite), 1), margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="ICER (cost per QALY)", yaxis_title="")
    return fig, skipped


def render() -> None:
    pending = st.session_state.pop("markov_pending_workspace", None)
    if pending:
        for key, value in pending.get("inputs", {}).items():
            if key not in {"mk_states", "mk_matrix_drug", "mk_matrix_std"}:
                st.session_state[key] = value
        st.session_state["mk_saved_states"] = pending.get("inputs", {}).get("mk_states")
        st.session_state["mk_saved_matrix_drug"] = pending.get("inputs", {}).get("mk_matrix_drug")
        st.session_state["mk_saved_matrix_std"] = pending.get("inputs", {}).get("mk_matrix_std")
        for editor_key in ("mk_states", "mk_matrix_drug", "mk_matrix_std"):
            st.session_state.pop(editor_key, None)
    page_header(
        "Analyse · Markov cohort model", "Build the structure, then watch the ICER move",
        "A cost-effectiveness model is a set of states, the probabilities of moving between them, and the "
        "cost and health of standing in each one. Build it here, read the cohort trace, and find out which "
        "assumption your ICER is really made of.", chip="Cohort trace · half-cycle · ICER · one-way sensitivity")

    section_title(1, "Predict first", "Commit to an answer before you look — that is the part that sticks.")
    guess = st.radio(
        "If annual discontinuation from treatment rises from 11.5% to 20%, what happens to the ICER?",
        ["Falls (the drug is cheaper because fewer patients stay on it)",
         "Rises (less health gain, similar cost)",
         "Barely moves"], horizontal=False, key="mk_guess")

    section_title(2, "Structure", "States, transitions, and the settings a reviewer will ask about.")
    left, right = st.columns([1.05, 2], gap="large")

    with left:
        with st.container(border=True):
            st.markdown("**States**")
            seed_states = markov.example_models()[0].states
            default_states = [
                {"State": s.name, "Cost per cycle": s.cost, "Utility per year": s.utility, "What it means": s.note}
                for s in seed_states
            ]
            states_seed = pd.DataFrame(st.session_state.pop("mk_saved_states", None) or default_states)
            edited_states = st.data_editor(
                states_seed, hide_index=True, use_container_width=True, key="mk_states",
                disabled=["State", "What it means"],
                column_config={
                    "Cost per cycle": st.column_config.NumberColumn("Cost per cycle", min_value=0.0,
                                                                   step=50.0, format="%.0f"),
                    "Utility per year": st.column_config.NumberColumn("Utility per year", min_value=0.0,
                                                                     max_value=1.0, step=0.01, format="%.2f"),
                })
            # Carry the dead flag by name: it drives life-years, and it is not an
            # editable number, so it must survive a round-trip through the editor.
            dead_by_name = {s.name: s.dead for s in seed_states}
            states = [markov.State(str(r["State"]), float(r["Cost per cycle"]), float(r["Utility per year"]),
                                   str(r["What it means"]), dead_by_name.get(str(r["State"]), False))
                      for _, r in edited_states.iterrows()]

            st.divider()
            st.markdown("**Settings**")
            cycles = st.slider("Cycles (time horizon)", 5, 40, 20, step=1, key="mk_cycles")
            cycle_length = st.select_slider("Cycle length (years)", options=[1.0, 0.5, 0.25], value=1.0,
                                            format_func=lambda v: f"{v:g} year{'s' if v != 1 else ''}",
                                            key="mk_cycle_len")
            discount_rate = st.slider("Annual discount rate (%)", 0.0, 6.0, 3.5, step=0.5,
                                      key="mk_disc") / 100
            half_cycle = st.toggle("Half-cycle correction", value=True, key="mk_half",
                                   help="Transitions happen at the end of a cycle, so a patient spends half a "
                                        "cycle in the state they enter and half in the one they leave. Turning "
                                        "this off overstates early exposure and biases the ICER.")
            st.caption(f"Horizon = {cycles * cycle_length:g} years. Costs are per cycle; utility is a per-year "
                       "weight, so QALYs per cycle = utility × cycle length.")

    treated_seed, control_seed = markov.example_models()

    with right:
        st.markdown("**Transition probabilities** — one row per state you can leave, summing to 1")
        tab_drug, tab_std = st.tabs(["Tirzepatide", "Standard care"])
        with tab_drug:
            start_drug = st.selectbox("Where does the cohort start?", list(treated_seed.state_names),
                                      index=0, key="mk_start_drug")
            matrix_drug, warn_drug = _matrix_editor(
                treated_seed, "mk_matrix_drug", st.session_state.pop("mk_saved_matrix_drug", None)
            )
            for w in warn_drug:
                st.warning(w)
        with tab_std:
            start_std = st.selectbox("Where does the cohort start?", list(control_seed.state_names),
                                     index=1, key="mk_start_std")
            matrix_std, warn_std = _matrix_editor(
                control_seed, "mk_matrix_std", st.session_state.pop("mk_saved_matrix_std", None)
            )
            for w in warn_std:
                st.warning(w)
        st.caption("Both arms share the state costs and utilities above: 'Off treatment' is standard care, so a "
                   "comparator that never enters 'On treatment' is costed consistently. That is an assumption — "
                   "state it in the submission.")

    try:
        treated = _build("Tirzepatide", states, matrix_drug, start_drug, cycles, cycle_length,
                         discount_rate, half_cycle)
        control = _build("Standard care", states, matrix_std, start_std, cycles, cycle_length,
                         discount_rate, half_cycle)
    except ValueError as exc:
        st.error(f"The model cannot run with these inputs: {exc}")
        return

    threshold = st.slider("Willingness-to-pay threshold (cost per QALY)", 10_000, 150_000, 30_000,
                          step=1_000, key="mk_wtp")
    comparison = markov.compare(treated, control, threshold)
    workspace_keys = [
        "mk_cycles", "mk_cycle_len", "mk_disc", "mk_half",
        "mk_start_drug", "mk_start_std", "mk_wtp",
    ]
    workspace_inputs = collect_workspace_inputs(workspace_keys)
    workspace_inputs.update({
        "mk_states": edited_states.to_dict(orient="records"),
        "mk_matrix_drug": matrix_drug.tolist(),
        "mk_matrix_std": matrix_std.tolist(),
    })
    render_workspace_manager(
        "markov", workspace_inputs, "markov",
        title="Saved Markov model workspaces",
    )


    section_title(3, "Results", "Discounted, per patient, over the whole horizon.")
    tiles = st.columns(4)
    tiles[0].markdown(tile_html("Total cost (drug arm)", f"{comparison.treatment.total_cost:,.0f}",
                                "discounted, per patient"), unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Total QALYs (drug arm)", f"{comparison.treatment.total_qaly:,.3f}",
                                f"{comparison.treatment.life_years:,.1f} life-years"), unsafe_allow_html=True)
    icer_text = f"{comparison.icer:,.0f}" if np.isfinite(comparison.icer) else "—"
    tiles[2].markdown(tile_html("Incremental cost / QALY", icer_text,
                                f"threshold {threshold:,.0f}",
                                tone="positive" if comparison.status(threshold) in
                                {"Dominant", "Cost-effective"} else "caution"),
                      unsafe_allow_html=True)
    tiles[3].markdown(tile_html("Incremental", f"{comparison.incremental_cost:,.0f} cost",
                                f"{comparison.incremental_qaly:+,.3f} QALYs"), unsafe_allow_html=True)

    st.markdown(pill_html(f"{comparison.status(threshold)} versus standard care at {threshold:,.0f} per QALY",
                          TONES.get(comparison.status(threshold), "info")), unsafe_allow_html=True)

    section_title(4, "The cohort trace", "Where the cohort actually is, cycle by cycle — the part of the model "
                                        "people forget to sanity-check.")
    show_control = st.toggle("Overlay the standard-care arm", value=True, key="mk_overlay")
    st.plotly_chart(_trace_chart(markov.evaluate(treated), markov.evaluate(control), show_control),
                    use_container_width=True)

    exposure = pd.DataFrame({
        "State": list(comparison.treatment.state_names),
        "Cohort-years (drug arm)": list(comparison.treatment.time_in_state().values()),
        "Cohort-years (standard care)": list(comparison.control.time_in_state().values()),
    })
    st.dataframe(exposure.style.format({"Cohort-years (drug arm)": "{:.2f}",
                                       "Cohort-years (standard care)": "{:.2f}"}),
                 hide_index=True, use_container_width=True)
    st.caption(f"Cohort-years include time in the dead state. Years alive: "
               f"{comparison.treatment.life_years:.2f} on the drug versus "
               f"{comparison.control.life_years:.2f} on standard care. ")
    st.caption("If these years do not look clinically plausible, nothing downstream matters. Check that everyone "
               "eventually reaches the absorbing state, that the shares never exceed 1, and that total life-years "
               "are not longer than the horizon.")

    with st.expander("Cycle-by-cycle flows (drug arm)"):
        flows = pd.DataFrame([{
            "Cycle": f.cycle, "Time point (years)": f.years, "Cost": f.cost, "QALYs": f.qaly,
            "Discounted cost": f.discounted_cost, "Discounted QALYs": f.discounted_qaly,
        } for f in comparison.treatment.flows])
        st.dataframe(flows.style.format({"Time point (years)": "{:.2f}", "Cost": "{:,.0f}",
                                         "QALYs": "{:.4f}", "Discounted cost": "{:,.0f}",
                                         "Discounted QALYs": "{:.4f}"}),
                     hide_index=True, use_container_width=True)

    section_title(5, "One-way sensitivity", "Each lever is pushed to a plausible range with everything else held "
                                           "at your base case. Long bars decide the answer.")
    on_cost = states[0].cost
    on_util, off_util = states[0].utility, states[1].utility
    disc = float(treated.transition[0, 1])
    levers = [
        markov.cost_lever("On treatment", on_cost * 0.6, on_cost * 1.4, "Net annual price"),
        markov.transition_lever("On treatment", "Off treatment",
                                max(0.0, disc * 0.5), min(1.0, disc * 1.5), "Annual discontinuation"),
        markov.utility_lever("On treatment", max(0.0, on_util - 0.04), min(1.0, on_util + 0.04),
                             "Utility on treatment"),
        markov.utility_lever("Off treatment", max(0.0, off_util - 0.04), min(1.0, off_util + 0.04),
                             "Utility off treatment"),
        markov.discount_lever(0.0, 0.06),
        markov.Lever("Time horizon", 10, 30, lambda m, v: m.with_settings(cycles=int(v)), unit="cycles"),
    ]
    base_icer, bars = markov.one_way_sensitivity(treated, control, levers, threshold)
    fig, skipped = _sensitivity_chart(base_icer, bars)
    st.plotly_chart(fig, use_container_width=True)
    if skipped:
        st.caption("Excluded from the chart because the ICER is undefined at one end (no health gain): "
                   + ", ".join(skipped) + ".")
    if bars:
        top = bars[0]
        span = ("undefined at one end" if not np.isfinite(top.swing)
                else f"{min(top.icer_low, top.icer_high):,.0f} to {max(top.icer_low, top.icer_high):,.0f}")
        st.markdown(f"The decision is most sensitive to **{top.label}**: across its range the ICER runs from "
                    f"{span} against a base case of {base_icer:,.0f}. That is the assumption to source, "
                    "pre-specify, and put in the first slide of your submission.")

    section_title(6, "What you would tell the payer")
    with st.expander("Model answer — read after making your own call", expanded=False):
        st.markdown(
            f"Over a {cycles * cycle_length:g}-year horizon the drug arm costs "
            f"{comparison.treatment.total_cost:,.0f} and delivers {comparison.treatment.total_qaly:,.3f} QALYs, "
            f"against {comparison.control.total_cost:,.0f} and {comparison.control.total_qaly:,.3f} for standard "
            f"care. That is an incremental {comparison.incremental_cost:,.0f} for "
            f"{comparison.incremental_qaly:+,.3f} QALYs — an ICER of "
            f"{icer_text} per QALY, {comparison.status(threshold).lower()} at {threshold:,.0f}.\n\n"
            f"The model is decided by **{bars[0].label if bars else 'no single lever'}**, so that is where the "
            "evidence has to be strongest. Note also what this structure cannot say: it is memoryless, so a "
            "patient who has been on treatment for five years is assumed to have the same annual discontinuation "
            "risk as one in year one. If that is wrong, you need tunnel states or a time-dependent probability, "
            "and a reviewer will ask.")

    expected = "Rises (less health gain, similar cost)"
    if guess != expected:
        st.markdown(pill_html("Worth re-checking: raising discontinuation removes QALYs while leaving most of the "
                              "drug cost in place, so the ICER rises. Push the discontinuation lever in the "
                              "sensitivity chart and watch it.", "caution"), unsafe_allow_html=True)
    else:
        st.markdown(pill_html("Correct — and the sensitivity chart shows how much it matters here.", "positive"),
                    unsafe_allow_html=True)

    with st.expander("Common traps in a Markov model"):
        st.markdown(
            "**Half-cycle correction.** Transitions are assumed to happen at the end of a cycle, so without the "
            "correction the first cycle charges a full cycle of cost and health to a cohort that is only there "
            "for half of it. It biases every result, always in the same direction.\n\n"
            "**Cycle length.** Shorter cycles are more accurate but slower, and probabilities have to be "
            "converted: a 5% annual probability is 1-(1-0.05)^(1/4) ≈ 1.3% per quarter, not 1.25%.\n\n"
            "**Memorylessness.** A standard Markov state forgets how long a patient has been in it. Survival "
            "after treatment, or waning efficacy, usually needs tunnel states (a separate state per year on "
            "treatment).\n\n"
            "**Discounting both sides.** Costs and QALYs are both discounted, at the rate the HTA body "
            "specifies (3.5% in England, 3% in many EU countries). Discounting costs but not health is a "
            "frequent and fatal error.\n\n"
            "**Absorbing states.** 'Dead' must have a self-transition of 1 and no way out. A cohort that leaks "
            "out of it produces immortal patients.\n\n"
            "**The trace is the sanity check.** Look at the cohort chart before you look at the ICER.")
