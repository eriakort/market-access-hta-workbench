"""Probabilistic sensitivity analysis: defend an ICER instead of just computing one."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from ma import model
from ma.pages.model_workspace_ui import (
    apply_pending_workspace, collect_workspace_inputs, render_workspace_manager,
)
from ma.ui import BORDER, INK, MUTED, TEAL, page_header, pill_html, section_title, tile_html

REFERENCE = "Standard care"
FOCUS = "Tirzepatide"


def _fixed_spec(price, persistence, utility, events, event_cost, std_cost):
    """Deterministic base case; UI durations/counts are converted to annual model rates."""
    return {
        "annual_net_price": {"dist": "fixed", "value": price},
        "years_on_therapy": {"dist": "fixed", "value": persistence / 10.0},
        "utility_gain": {"dist": "fixed", "value": utility},
        "events_avoided": {"dist": "fixed", "value": events / 10.0},
        "event_cost": {"dist": "fixed", "value": event_cost},
        "standard_care_cost": {"dist": "fixed", "value": std_cost},
        "horizon_years": {"dist": "fixed", "value": 10},
        "discount_rate": {"dist": "fixed", "value": 0.035},
    }


def _gamma_or_fixed(mean, cv):
    sd = mean * cv / 100.0
    if mean <= 0 or sd <= 0:
        return {"dist": "fixed", "value": mean}
    return {"dist": "gamma", "mean": mean, "sd": sd, "min": 0.0}


def _scaled_beta_or_fixed(mean, sd, high):
    if mean <= 0 or mean >= high or sd <= 0:
        return {"dist": "fixed", "value": mean}
    # Keep the requested variance feasible while retaining the stated mean.
    max_sd = np.sqrt(mean * (high - mean))
    safe_sd = min(sd, max_sd * 0.95)
    if safe_sd <= 0:
        return {"dist": "fixed", "value": mean}
    return {"dist": "scaled_beta", "low": 0.0, "high": high,
            "mean": mean, "sd": safe_sd}


def _uncertain_spec(price, persistence, utility, events, event_cost, std_cost,
                    price_cv, persistence_sd, utility_sd, events_sd,
                    event_cost_cv, std_cost_cv):
    """Parameter-level uncertainty; duration and event counts are annualised over 10 years."""
    return {
        "annual_net_price": _gamma_or_fixed(price, price_cv),
        "years_on_therapy": _scaled_beta_or_fixed(persistence / 10.0,
                                                    persistence_sd / 10.0, 1.0),
        "utility_gain": _scaled_beta_or_fixed(utility, utility_sd, 0.20),
        "events_avoided": _scaled_beta_or_fixed(events / 10.0,
                                                 events_sd / 10.0, 0.05),
        "event_cost": _gamma_or_fixed(event_cost, event_cost_cv),
        "standard_care_cost": _gamma_or_fixed(std_cost, std_cost_cv),
        "horizon_years": {"dist": "fixed", "value": 10},
        "discount_rate": {"dist": "fixed", "value": 0.035},
    }


@st.cache_data(show_spinner=False)
def _run(price, persistence, utility, events, event_cost, std_cost, n, seed):
    strategies, _ = model.build_obesity_model()
    return model.run_psa(
        strategies, _fixed_spec(price, persistence, utility, events, event_cost, std_cost),
        n=int(n), seed=int(seed),
    )


@st.cache_data(show_spinner=False)
def _run_psa(price, persistence, utility, events, event_cost, std_cost,
             price_cv, persistence_sd, utility_sd, events_sd,
             event_cost_cv, std_cost_cv, n, seed):
    strategies, _ = model.build_obesity_model()
    spec = _uncertain_spec(price, persistence, utility, events, event_cost, std_cost,
                           price_cv, persistence_sd, utility_sd, events_sd,
                           event_cost_cv, std_cost_cv)
    return model.run_psa(strategies, spec, n=int(n), seed=int(seed))


@st.cache_data(show_spinner=False)
def _tornado(price, persistence, utility, events, event_cost, std_cost, wtp,
             price_cv, persistence_sd, utility_sd, events_sd,
             event_cost_cv, std_cost_cv):
    strategies, _ = model.build_obesity_model()
    spec = _uncertain_spec(price, persistence, utility, events, event_cost, std_cost,
                           price_cv, persistence_sd, utility_sd, events_sd,
                           event_cost_cv, std_cost_cv)
    return model.tornado(strategies, spec, REFERENCE, FOCUS, wtp)


def _plane(result, wtp):
    dcost, dqaly = result.incremental(REFERENCE)
    x, y = np.asarray(dqaly[FOCUS]), np.asarray(dcost[FOCUS])
    good = y <= wtp * x
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x[~good], y=y[~good], mode="markers", name="Above threshold",
                             marker=dict(size=4, color="#991B1B", opacity=0.45)))
    fig.add_trace(go.Scatter(x=x[good], y=y[good], mode="markers", name="Cost-effective",
                             marker=dict(size=4, color=TEAL, opacity=0.45)))
    span = float(np.max(np.abs(x))) if len(x) else 1.0
    xs = np.array([0, span * 1.05])
    fig.add_trace(go.Scatter(x=xs, y=wtp * xs, mode="lines", name=f"WTP £{wtp:,.0f}/QALY",
                             line=dict(color=INK, dash="dash", width=1)))
    fig.add_hline(y=0, line_color=BORDER, line_width=1)
    fig.add_vline(x=0, line_color=BORDER, line_width=1)
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Incremental QALYs", yaxis_title="Incremental cost (£)",
                      legend=dict(orientation="h", y=1.12))
    return fig


def _tornado_chart(base, bars):
    fig = go.Figure()
    for bar in bars:
        fig.add_trace(go.Bar(
            y=[bar.parameter], x=[bar.high_nmb - bar.low_nmb], base=bar.low_nmb, orientation="h",
            marker_color=TEAL, showlegend=False,
            hovertemplate=(f"{bar.parameter}<br>low: £{bar.low_nmb:,.0f}<br>"
                           f"high: £{bar.high_nmb:,.0f}<extra></extra>")))
    fig.add_vline(x=base, line_dash="dash", line_color=INK)
    fig.update_layout(height=40 + 42 * len(bars), margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Net monetary benefit (£)", yaxis_title="")
    return fig


def _ceac(result, top):
    grid = np.linspace(0, max(top * 1.5, 1000), 60)
    curves = result.ceac(grid)
    fig = go.Figure()
    for name, probs in curves.items():
        fig.add_trace(go.Scatter(x=grid, y=probs, mode="lines", name=name,
                                 line=dict(width=2.4 if name == FOCUS else 1.4,
                                           color=TEAL if name == FOCUS else None)))
    fig.add_vline(x=top, line_dash="dash", line_color=INK)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Willingness to pay (£/QALY)",
                      yaxis_title="Probability cost-effective",
                      yaxis=dict(range=[0, 1]), legend=dict(orientation="h", y=-0.25))
    return fig


def render():
    apply_pending_workspace("psa")
    page_header(
        "Analyse · Uncertainty", "Quantify how wrong your ICER might be",
        "One ICER is a point estimate. A payer asks how confident you are in it, which input drives the "
        "answer, and what further evidence is worth buying. This module runs the PSA that answers those "
        "three questions.", chip="PSA · tornado · CEAC · EVPI")

    section_title(1, "Predict before you run it", "Committers to a decision before seeing the model are the ones who learn from it.")
    guess = st.radio("At £30,000 per QALY, will tirzepatide come out cost-effective?",
                     ["Cost-effective", "Not cost-effective", "Too uncertain to call"],
                     horizontal=True, key="psa_guess")

    section_title(2, "The base case", "Move the levers that actually drive the answer, then watch the ICER respond.")
    c1, c2, c3 = st.columns(3)
    price = c1.slider("Net price per year (£)", 1_000, 20_000, 6_500, step=250, key="psa_price")
    persistence = c2.slider("Years on therapy (persistence × horizon)", 0.5, 10.0, 3.0, step=0.25,
                            key="psa_persist")
    utility = c3.slider("Utility gain per year", 0.0, 0.20, 0.06, step=0.005, format="%.3f", key="psa_util")
    c4, c5, c6 = st.columns(3)
    events = c4.slider("Events avoided over the horizon", 0.0, 0.5, 0.15, step=0.01, key="psa_events")
    event_cost = c5.number_input("Cost per event avoided (£)", 0.0, 200_000.0, 9_000.0, step=500.0,
                                 key="psa_event_cost")
    std_cost = c6.number_input("Standard-care cost per year (£)", 0.0, 20_000.0, 900.0, step=100.0,
                               key="psa_std_cost")

    wtp = st.slider("Willingness-to-pay threshold (£ per QALY)", 5_000, 60_000, 30_000, step=1_000,
                    key="psa_wtp")

    with st.expander("Parameter uncertainty assumptions", expanded=True):
        st.caption(
            "These are teaching assumptions, not study-derived distributions. Replace each with "
            "evidence-based standard errors or credible ranges before using results in a submission."
        )
        u1, u2, u3 = st.columns(3)
        price_cv = u1.slider("Annual price CV (%)", 0, 60, 20, 5, key="psa_price_cv")
        persistence_sd = u2.slider("Persistence SD (years)", 0.05, 3.0, 0.75, 0.05,
                                   key="psa_persistence_sd")
        utility_sd = u3.slider("Utility-gain SD", 0.001, 0.05, 0.015, 0.001,
                               format="%.3f", key="psa_utility_sd")
        u4, u5, u6 = st.columns(3)
        events_sd = u4.slider("Events-avoided SD", 0.005, 0.15, 0.04, 0.005,
                              key="psa_events_sd")
        event_cost_cv = u5.slider("Event-cost CV (%)", 0, 60, 20, 5, key="psa_event_cost_cv")
        std_cost_cv = u6.slider("Standard-care cost CV (%)", 0, 60, 20, 5,
                                key="psa_std_cost_cv")

    base = _run(price, persistence, utility, events, event_cost, std_cost, 1, 1)
    dcost, dqaly = base.incremental(REFERENCE)
    cost, qaly = float(dcost[FOCUS][0]), float(dqaly[FOCUS][0])
    base_icer = model.icer(cost, qaly)
    nmb = model.net_monetary_benefit(cost, qaly, wtp)
    verdict = "positive" if nmb > 0 else "negative"

    tiles = st.columns(4)
    tiles[0].markdown(tile_html("Incremental cost", f"£{cost:,.0f}", "per patient"), unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Incremental QALYs", f"{qaly:,.3f}", "discounted"), unsafe_allow_html=True)
    tiles[2].markdown(tile_html("Base-case ICER", f"£{base_icer:,.0f}" if base_icer else "dominant",
                                f"threshold £{wtp:,.0f}"), unsafe_allow_html=True)
    tiles[3].markdown(tile_html("Net monetary benefit", f"£{nmb:,.0f}",
                                "positive means worth it", tone=verdict), unsafe_allow_html=True)

    section_title(3, "The probabilistic run", "Every uncertain input is sampled at once, so the answer comes with a distribution.")
    c1, c2 = st.columns([2, 1])
    n = c1.select_slider("Simulations", [500, 1_000, 2_000, 5_000], value=2_000, key="psa_n")
    seed = c2.number_input("Seed (for a reproducible run)", 0, 99_999, 2026, step=1, key="psa_seed")
    workspace_keys = [
        "psa_price", "psa_persist", "psa_util", "psa_events", "psa_event_cost",
        "psa_std_cost", "psa_wtp", "psa_n", "psa_seed", "psa_price_cv",
        "psa_persistence_sd", "psa_utility_sd", "psa_events_sd",
        "psa_event_cost_cv", "psa_std_cost_cv",
    ]
    render_workspace_manager(
        "psa", collect_workspace_inputs(workspace_keys), "psa",
        title="Saved PSA workspaces",
    )
    result = _run_psa(
        price, persistence, utility, events, event_cost, std_cost,
        price_cv, persistence_sd, utility_sd, events_sd, event_cost_cv, std_cost_cv, n, seed,
    )

    ce_prob = result.ce_probability(wtp)[FOCUS]
    evpi = result.evpi(wtp)
    pdcost, pdqaly = result.incremental(REFERENCE)
    ci_cost = np.percentile(pdcost[FOCUS], [2.5, 97.5])
    ci_qaly = np.percentile(pdqaly[FOCUS], [2.5, 97.5])

    tiles = st.columns(3)
    tiles[0].markdown(tile_html("Probability cost-effective", f"{ce_prob * 100:,.1f}%",
                                f"at £{wtp:,.0f}/QALY",
                                tone="positive" if ce_prob >= 0.7 else
                                ("caution" if ce_prob >= 0.4 else "negative")),
                      unsafe_allow_html=True)
    tiles[1].markdown(tile_html("95% interval, cost",
                                f"£{ci_cost[0]:,.0f} – £{ci_cost[1]:,.0f}", "incremental"),
                      unsafe_allow_html=True)
    tiles[2].markdown(tile_html("EVPI per patient", f"£{evpi:,.0f}",
                                "value of perfect information"), unsafe_allow_html=True)

    with st.expander("Monte Carlo precision and reproducibility"):
        errors = result.probability_mcse(wtp)
        intervals = result.probability_interval(wtp)
        precision_rows = [
            {
                "Strategy": name,
                "Cost-effective probability": result.ce_probability(wtp)[name],
                "Monte Carlo SE": errors[name],
                "Approx. 95% simulation interval": (
                    f"{intervals[name][0] * 100:.1f}%–{intervals[name][1] * 100:.1f}%"
                ),
            }
            for name in result.names
        ]
        st.dataframe(precision_rows, hide_index=True, use_container_width=True)
        st.caption(
            f"{n:,} iterations · seed {int(seed)}. These intervals describe Monte Carlo sampling "
            "error only; they are not confidence intervals for clinical or economic parameters."
        )

    st.plotly_chart(_plane(result, wtp), use_container_width=True)

    section_title(4, "Which input decides the answer?", "The tornado orders the drivers by how much the decision swings.")
    base_nmb, bars = _tornado(
        price, persistence, utility, events, event_cost, std_cost, wtp,
        price_cv, persistence_sd, utility_sd, events_sd, event_cost_cv, std_cost_cv,
    )
    st.plotly_chart(_tornado_chart(base_nmb, bars), use_container_width=True)
    if bars:
        top = bars[0]
        st.markdown(
            f"The decision is most sensitive to **{top.parameter}**. Across its plausible range the net "
            f"monetary benefit moves by £{top.swing:,.0f} per patient, from £{top.low_nmb:,.0f} to "
            f"£{top.high_nmb:,.0f}. If a payer challenges one assumption, that is the one to have "
            "pre-specified, sourced and defended.")

    section_title(5, "Cost-effectiveness acceptability", "The CEAC shows who wins at every threshold, not just yours.")
    st.plotly_chart(_ceac(result, wtp), use_container_width=True)

    section_title(6, "What you would tell the payer")
    with st.expander("Model answer — read this after making your own call", expanded=False):
        stance = ("confident" if ce_prob >= 0.7 else
                  "genuinely uncertain" if ce_prob >= 0.4 else "unable to defend it")
        st.markdown(
            f"At a net price of £{price:,.0f} per year the base-case ICER is £{base_icer:,.0f} per QALY, "
            f"and {ce_prob * 100:,.0f}% of {n:,} probabilistic iterations fall below £{wtp:,.0f}. "
            f"So the submission is {stance} at this threshold.\n\n"
            f"The dominant driver is {bars[0].parameter if bars else 'not available'}. "
            f"Value of perfect information is £{evpi:,.0f} per patient, which sets the ceiling on any "
            "additional study: if the proposed evidence costs more than that per patient, buying it is "
            "not worth it — and the cheapest way to reduce this uncertainty is usually a price, not a trial.")

    expected = "Cost-effective" if base_icer and base_icer <= wtp else "Not cost-effective"
    if guess != "Too uncertain to call":
        hit = guess == expected
        st.markdown(pill_html(("Your prediction held" if hit else "Your prediction did not hold")
                              + f" — the base case says {expected.lower()}", "positive" if hit else "caution"),
                    unsafe_allow_html=True)
    else:
        st.caption("You called it uncertain. Check whether the CEAC supports that at your threshold.")

    with st.expander("How to read these four charts"):
        st.markdown(
            "**CE plane** — each dot is one plausible world. Dots below the dashed line are worlds where "
            "the drug is worth its price. A cloud hugging the line means the decision is fragile.\n\n"
            "**Tornado** — one input at a time, pushed to its plausible low and high. Long bars are where "
            "your model is really being decided.\n\n"
            "**CEAC** — the share of iterations that are cost-effective at each threshold. This is the "
            "chart a payer reads, because it answers 'how sure are you?' rather than 'what is the number?'\n\n"
            "**EVPI** — what you would pay to remove all uncertainty. It is an upper bound on the value of "
            "any further research, and it is usually far smaller than the cost of the trial someone proposes.")
