"""Interactive multi-state cohort economic model workbench."""
import json
import numpy as np
import pandas as pd
import streamlit as st

from ma.multistate import run_multistate_model
from ma.ui import page_header, section_title


def _csv_numbers(raw, label):
    try:
        values = [float(x.strip()) for x in raw.split(",")]
    except ValueError as exc:
        raise ValueError(f"{label} must be comma-separated numbers.") from exc
    if not values:
        raise ValueError(f"{label} cannot be empty.")
    return values


def render():
    page_header(
        "Multi-state economic model",
        "Model complex disease pathways with transparent transition dynamics",
        "Define health states, transition intensities, state rewards and one-off transition costs. "
        "The engine uses a continuous-time generator and uniformization to derive cycle probabilities.",
    )
    section_title(1, "Disease states and transition intensities")
    states_raw = st.text_input("State names (comma-separated)", "Stable, Progressed, Dead")
    try:
        states = [x.strip() for x in states_raw.split(",")]
        if len(states) < 2 or any(not x for x in states) or len(set(states)) != len(states):
            raise ValueError("Enter at least two unique, non-empty state names.")
        n = len(states)
        default_q = np.zeros((n, n))
        if n == 3 and states == ["Stable", "Progressed", "Dead"]:
            default_q = np.array([[-0.18, 0.15, 0.03], [0.0, -0.22, 0.22], [0.0, 0.0, 0.0]])
        raw_q = st.text_area("Generator matrix Q (JSON; off-diagonal intensities per year)",
                             json.dumps(default_q.tolist(), indent=2), height=180)
        q = np.asarray(json.loads(raw_q), dtype=float)
        if q.shape != (n, n):
            raise ValueError("Generator matrix dimensions must match the number of states.")
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        st.error(str(exc))
        return

    section_title(2, "Initial cohort and health-state rewards")
    defaults = {
        "initial": "1, 0, 0" if n == 3 else ", ".join(["1"] + ["0"] * (n - 1)),
        "costs": "1200, 4200, 0" if n == 3 else ", ".join(["1000"] * n),
        "utilities": "0.9, 0.55, 0" if n == 3 else ", ".join(["0.8"] * n),
    }
    c1, c2, c3 = st.columns(3)
    initial_raw = c1.text_input("Initial state shares", defaults["initial"])
    costs_raw = c2.text_input("Annual state costs", defaults["costs"])
    utilities_raw = c3.text_input("State utilities (0–1)", defaults["utilities"])
    transition_raw = st.text_area(
        "Optional one-off transition-cost matrix (JSON; use zeros if not needed)",
        json.dumps(np.zeros((n, n)).tolist()), height=140,
    )

    section_title(3, "Time horizon and discounting")
    a, b, c = st.columns(3)
    horizon = a.number_input("Horizon (years)", min_value=0.1, max_value=100.0, value=10.0, step=1.0)
    cycle = b.selectbox("Cycle length", [1/12, 0.25, 0.5, 1.0], format_func=lambda x: {1/12: "Monthly", 0.25: "Quarterly", 0.5: "Six-monthly", 1.0: "Annual"}[x])
    discount = c.number_input("Annual discount rate (%)", min_value=0.0, max_value=20.0, value=3.5, step=0.5) / 100

    if st.button("Run multi-state model", type="primary"):
        try:
            result = run_multistate_model(
                states, q, _csv_numbers(initial_raw, "Initial shares"),
                _csv_numbers(costs_raw, "State costs"),
                _csv_numbers(utilities_raw, "State utilities"),
                transition_costs=np.asarray(json.loads(transition_raw), dtype=float),
                horizon_years=float(horizon), cycle_years=float(cycle),
                cost_discount_rate=float(discount), utility_discount_rate=float(discount),
            )
            st.session_state["multistate_result"] = {
                "states": list(result.states), "times": result.times_years.tolist(),
                "occupancy": result.occupancy.tolist(), "state_years": result.state_years.tolist(),
                "cost": result.discounted_cost, "qalys": result.discounted_qalys,
                "undiscounted_cost": result.undiscounted_cost,
                "undiscounted_qalys": result.undiscounted_qalys,
                "transition_cost": result.transition_cost, "warnings": list(result.warnings),
            }
        except (ValueError, TypeError, ArithmeticError, json.JSONDecodeError) as exc:
            st.error(f"Model could not run: {exc}")

    saved = st.session_state.get("multistate_result")
    if not saved:
        return
    section_title(4, "Cohort and economic results")
    m1, m2, m3 = st.columns(3)
    m1.metric("Discounted costs", f"{saved['cost']:,.2f}")
    m2.metric("Discounted QALYs", f"{saved['qalys']:,.3f}")
    m3.metric("Transition costs (undiscounted)", f"{saved['transition_cost']:,.2f}")
    st.dataframe(pd.DataFrame({
        "State": saved["states"],
        "Accumulated state-years": saved["state_years"],
    }), hide_index=True, use_container_width=True)
    chart = pd.DataFrame(saved["occupancy"], columns=saved["states"])
    chart.insert(0, "Time (years)", saved["times"])
    st.line_chart(chart.set_index("Time (years)"))
    st.caption(
        f"Undiscounted costs: {saved['undiscounted_cost']:,.2f} · "
        f"Undiscounted QALYs: {saved['undiscounted_qalys']:,.3f}"
    )
    for warning in saved["warnings"]:
        st.warning(warning)
