"""Cost-effectiveness model page: build, DSA, PSA, localise, defend."""
import math

import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ma import cem
from ma.model_workspaces import new_workspace, export_workspace, validate_workspace
from ma.account_data import load_model_workspaces, save_model_workspace, delete_model_workspace
from ma.ui import page_header, pill_html, section_title, tile_html

TEAL, GREY, RED = "#0F766E", "#94A3B8", "#B91C1C"
D = cem.DEFAULTS


def _money(x):
    if x is None or (isinstance(x, float) and math.isinf(x)):
        return "n/a"
    sign = "−" if x < 0 else ""
    return f"{sign}£{abs(x):,.0f}"


def _icer_short(inc_cost, inc_qaly):
    """Short ICER for tiles: £x (per QALY in the note) or Dominant / Dominated."""
    if inc_qaly > 0 and inc_cost > 0:
        return _money(inc_cost / inc_qaly)
    return cem.describe_icer(inc_cost, inc_qaly).split(" (")[0].split(",")[0]


def _set_rates(dr_cost, dr_qaly):
    st.session_state["cem_drc"] = round(dr_cost * 100, 2)
    st.session_state["cem_drq"] = round(dr_qaly * 100, 2)


def _inputs():
    """Model inputs; returns the parameter dict and the threshold."""
    c1, c2, c3 = st.columns(3, gap="large")
    with c1:
        with st.container(border=True):
            section_title("1", "Transitions", "annual probabilities, comparator arm")
            p_prog = st.number_input("P(progression) per year", 0.01, 0.90, D["p_prog"], 0.01, key="cem_pprog")
            p_die_pf = st.number_input("P(death) per year, progression-free", 0.001, 0.50, D["p_die_pf"], 0.005,
                                       format="%.3f", key="cem_pdpf")
            p_die_prog = st.number_input("P(death) per year, progressed", 0.01, 0.90, D["p_die_prog"], 0.01,
                                         key="cem_pdp")
            hr = st.number_input("Hazard ratio on progression (new treatment)", 0.05, 1.50, D["hr"], 0.01,
                                 key="cem_hr")
            h1, h2 = st.columns(2)
            hr_lo = h1.number_input("HR 95% CI lower", 0.01, 1.50, D["hr_lo"], 0.01, key="cem_hrlo")
            hr_hi = h2.number_input("HR 95% CI upper", 0.02, 2.00, D["hr_hi"], 0.01, key="cem_hrhi")
    with c2:
        with st.container(border=True):
            section_title("2", "Costs and utilities", "per year in each state; illustrative £")
            c_drug = st.number_input("New treatment drug cost / year (list)", 0.0, 1e6, D["c_drug"], 500.0,
                                     key="cem_cdrug")
            c_comp = st.number_input("Comparator drug cost / year", 0.0, 1e6, D["c_comp"], 100.0, key="cem_ccomp")
            c_pf = st.number_input("Other costs / year, progression-free", 0.0, 1e6, D["c_pf"], 100.0, key="cem_cpf")
            c_prog = st.number_input("Costs / year, progressed", 0.0, 1e6, D["c_prog"], 500.0, key="cem_cprog")
            u1, u2 = st.columns(2)
            u_pf = u1.number_input("Utility, progression-free", 0.0, 1.0, D["u_pf"], 0.01, key="cem_upf")
            u_prog = u2.number_input("Utility, progressed", 0.0, 1.0, D["u_prog"], 0.01, key="cem_uprog")
    with c3:
        with st.container(border=True):
            section_title("3", "Settings and assumptions")
            horizon = st.slider("Time horizon (years)", 2, 40, D["horizon"], key="cem_hor")
            st.session_state.setdefault("cem_drc", D["dr_cost"] * 100)
            st.session_state.setdefault("cem_drq", D["dr_qaly"] * 100)
            r1, r2 = st.columns(2)
            drc = r1.number_input("Discount, costs (%)", min_value=0.0, max_value=10.0, step=0.5, key="cem_drc")
            drq = r2.number_input("Discount, QALYs (%)", min_value=0.0, max_value=10.0, step=0.5, key="cem_drq")
            waning = st.selectbox("Treatment-effect waning", cem.WANING, key="cem_wane",
                                  help="Linear waning fades the log hazard ratio towards 1.")
            w_start, w_end = D["wane_start"], D["wane_end"]
            if waning == "Stops at once":
                w_start = st.slider("Effect stops after year", 1, horizon, min(D["wane_start"], horizon),
                                    key="cem_ws1")
            elif waning == "Fades linearly":
                w_start, w_end = st.slider("Effect starts fading / is gone", 0, horizon,
                                           (min(D["wane_start"], horizon - 1), min(D["wane_end"], horizon)),
                                           key="cem_ws2")
            max_tx = st.number_input("Stopping rule: max years on treatment (0 = until progression)", 0, 40, 0,
                                     key="cem_maxtx")
            threshold = st.number_input("Threshold (£ per QALY)", 0, 200000, 30000, 1000, key="cem_thr")
    if not hr_lo < hr < hr_hi:
        st.warning("The hazard ratio should sit inside its confidence interval (lower < HR < upper). "
                   "The DSA and PSA use the interval as entered.")
        hr_lo, hr_hi = min(hr_lo, hr * 0.99), max(hr_hi, hr * 1.01)
    if p_prog * hr + p_die_pf >= 1 or p_prog + p_die_pf >= 1:
        st.warning("P(progression) + P(death) from progression-free exceeds 1; progression is capped.")
    params = dict(D, p_prog=p_prog, p_die_pf=p_die_pf, p_die_prog=p_die_prog, hr=hr, hr_lo=hr_lo, hr_hi=hr_hi,
                  c_drug=c_drug, c_comp=c_comp, c_pf=c_pf, c_prog=c_prog, u_pf=u_pf, u_prog=u_prog,
                  horizon=horizon, dr_cost=drc / 100, dr_qaly=drq / 100, waning=waning,
                  wane_start=w_start, wane_end=w_end, max_tx_years=int(max_tx))
    return params, float(threshold)


def _results(params, threshold):
    r = cem.run(params)
    price = cem.threshold_price(params, threshold)
    nmb = r["inc_qaly"] * threshold - r["inc_cost"]
    cols = st.columns(5)
    cols[0].markdown(tile_html("Incremental cost", _money(r["inc_cost"]), "discounted"), unsafe_allow_html=True)
    cols[1].markdown(tile_html("Incremental QALYs", f"{r['inc_qaly']:.3f}",
                               f"{r['inc_ly']:.2f} life-years, undiscounted"), unsafe_allow_html=True)
    ce = r["inc_qaly"] > 0 and nmb >= 0
    icer_val = _icer_short(r["inc_cost"], r["inc_qaly"])
    icer_note = "per QALY · " + ("below threshold" if ce else "above threshold")
    cols[2].markdown(tile_html("ICER", icer_val, icer_note,
                               tone="positive" if ce else "negative"), unsafe_allow_html=True)
    cols[3].markdown(tile_html("Net monetary benefit", _money(nmb), f"at £{threshold:,.0f}/QALY",
                               tone="positive" if nmb >= 0 else "negative"), unsafe_allow_html=True)
    if price is None:
        cols[4].markdown(tile_html("Threshold price", "none", "no QALY gain", tone="negative"),
                         unsafe_allow_html=True)
    else:
        disc = 1 - price / params["c_drug"] if params["c_drug"] > 0 else 0.0
        note = f"{disc:.0%} off list" if disc > 0 else "list price already meets it"
        cols[4].markdown(tile_html("Threshold price / year", _money(max(price, 0.0)), note,
                                   tone="caution" if disc > 0 else "positive"), unsafe_allow_html=True)
    return r


def _build_tab(params, threshold):
    r = _results(params, threshold)
    left, right = st.columns([1.4, 1], gap="large")
    with left:
        tr = cem.trace_frame(params)
        fig = px.line(tr, x="Year", y="Proportion", color="State", line_dash="Arm",
                      color_discrete_map={"Progression-free": TEAL, "Progressed": "#D97706", "Dead": GREY},
                      title="Markov trace: share of the cohort in each state")
        fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=360, legend_title_text="")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        section_title("", "Results by arm")
        st.dataframe(
            {"": ["Discounted costs", "Discounted QALYs", "Life-years (undiscounted)"],
             "Comparator": [_money(r["comp_cost"]), f"{r['comp_qaly']:.3f}", f"{r['comp_ly']:.2f}"],
             "New treatment": [_money(r["trt_cost"]), f"{r['trt_qaly']:.3f}", f"{r['trt_ly']:.2f}"]},
            hide_index=True, use_container_width=True)
        st.caption("Three-state Markov cohort model, annual cycles, half-cycle correction (average of start and "
                   "end occupancy), discounting at mid-cycle. The hazard ratio is applied to the comparator's "
                   "progression rate after converting the probability to a rate. All inputs are illustrative.")


def _dsa_tab(params, threshold):
    df = cem.tornado(params, threshold)
    base = df.attrs["base_nmb"]
    st.markdown(f"Base-case net monetary benefit **{_money(base)}** at £{threshold:,.0f}/QALY. Each bar shows "
                "the NMB when one input moves to its low or high value. Bars that cross zero change the decision.")
    order = df.iloc[::-1]
    fig = go.Figure()
    fig.add_bar(y=order["Parameter"], x=order["NMB at low"] - base, base=base, orientation="h", name="Low value",
                marker_color=GREY)
    fig.add_bar(y=order["Parameter"], x=order["NMB at high"] - base, base=base, orientation="h", name="High value",
                marker_color=TEAL)
    fig.add_vline(x=0, line_color=RED, line_dash="dot", annotation_text="NMB = 0", annotation_position="top")
    fig.update_layout(barmode="overlay", plot_bgcolor="white", paper_bgcolor="white", height=460,
                      xaxis_title="Incremental net monetary benefit (£)", title="Tornado diagram")
    st.plotly_chart(fig, use_container_width=True)
    flips = df[df["Changes decision"]]["Parameter"].tolist()
    if flips:
        st.warning("These inputs change the decision within their range: " + "; ".join(flips) + ".")
    else:
        st.success("No single input changes the decision within its range.")
    show = df[["Parameter", "Low value", "High value", "ICER at low", "ICER at high"]].copy()
    for c in ("ICER at low", "ICER at high"):
        show[c] = show[c].map(lambda v: "no QALY gain" if math.isinf(v) else f"£{v:,.0f}")
    st.dataframe(show, hide_index=True, use_container_width=True)
    st.caption("Ranges: hazard ratio over its 95% CI; probabilities and costs ±25%; utilities ±0.05; discount "
               "rates 0–6%; horizon halved and doubled (max 50 years). Drug prices are decision variables and "
               "are not varied.")


def _psa_tab(params, threshold):
    c1, c2, _ = st.columns([2, 1, 3])
    n = c1.select_slider("Simulations", [500, 1000, 2000, 5000], value=1000, key="cem_n")
    seed = c2.number_input("Random seed", 0, 9999, 1, key="cem_seed")
    sims = cem.psa(params, n=int(n), seed=int(seed))
    p_ce = cem.prob_cost_effective(sims, threshold)
    ev = cem.evpi(sims, threshold)
    det = cem.run(params)
    t = st.columns(3)
    t[0].markdown(tile_html("P(cost-effective)", f"{p_ce:.0%}", f"at £{threshold:,.0f}/QALY",
                            tone="positive" if p_ce >= 0.5 else "negative"), unsafe_allow_html=True)
    t[1].markdown(tile_html("Probabilistic ICER", _icer_short(sims["inc_cost"].mean(), sims["inc_qaly"].mean()),
                            f"ratio of means · deterministic {_icer_short(det['inc_cost'], det['inc_qaly'])}"),
                  unsafe_allow_html=True)
    t[2].markdown(tile_html("EVPI per patient", _money(ev), "upper bound on the value of more research"),
                  unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        fig = px.scatter(sims, x="inc_qaly", y="inc_cost", opacity=0.35, color_discrete_sequence=[TEAL],
                         labels={"inc_qaly": "Incremental QALYs", "inc_cost": "Incremental cost (£)"},
                         title="Cost-effectiveness plane")
        xmax = max(float(sims["inc_qaly"].max()), 0.01)
        xmin = min(float(sims["inc_qaly"].min()), 0.0)
        fig.add_trace(go.Scatter(x=[xmin, xmax], y=[xmin * threshold, xmax * threshold], mode="lines",
                                 line=dict(color=RED, dash="dot"), name="Threshold"))
        fig.add_trace(go.Scatter(x=[det["inc_qaly"]], y=[det["inc_cost"]], mode="markers",
                                 marker=dict(color="black", size=10, symbol="x"), name="Deterministic"))
        fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=380, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with b:
        grid = np.linspace(0, max(100000, threshold * 2), 41)
        cv = cem.ceac(sims, grid)
        fig2 = px.line(cv, x="Threshold", y="P(cost-effective)", color_discrete_sequence=[TEAL],
                       title="Cost-effectiveness acceptability curve")
        fig2.add_vline(x=threshold, line_color=RED, line_dash="dot")
        fig2.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=380, yaxis_range=[0, 1],
                           xaxis_title="Threshold (£ per QALY)")
        st.plotly_chart(fig2, use_container_width=True)
    with st.expander("Distributions used"):
        st.dataframe({"Parameter": [cem.LABELS[k] for k, *_ in cem.PSA_DISTRIBUTIONS],
                      "Distribution": [d for _, d, _ in cem.PSA_DISTRIBUTIONS],
                      "Uncertainty": [u for *_, u in cem.PSA_DISTRIBUTIONS]},
                     hide_index=True, use_container_width=True)
    st.caption("Probabilities and utilities: beta; costs: gamma; hazard ratio: log-normal from its CI. Standard "
               "errors are set as shown because this teaching model has no patient-level data; in a real "
               "submission each comes from its source. Drug prices, discount rates and horizon are fixed. "
               "EVPI is per patient; multiply by the population over the decision's lifetime for the total.")


def _localise_tab(params, threshold):
    country = st.selectbox("Market", list(cem.COUNTRY_CASES), key="cem_country")
    case = cem.COUNTRY_CASES[country]
    local = dict(params, dr_cost=case["dr_cost"], dr_qaly=case["dr_qaly"])
    base, loc = cem.run(params), cem.run(local)
    a, b, c = st.columns(3)
    a.markdown(tile_html("Reference-case discounting", f"{case['dr_cost']:.1%} / {case['dr_qaly']:.1%}",
                         "costs / QALYs · agency guidance"), unsafe_allow_html=True)
    b.markdown(tile_html("ICER with your current rates", _icer_short(base["inc_cost"], base["inc_qaly"]),
                         f"per QALY · {params['dr_cost']:.1%} / {params['dr_qaly']:.1%}"),
               unsafe_allow_html=True)
    c.markdown(tile_html(f"ICER with {country.split(' (')[0]} rates", _icer_short(loc["inc_cost"], loc["inc_qaly"]),
                         "per QALY"),
               unsafe_allow_html=True)
    st.markdown(f"**Perspective:** {case['perspective']}  \n**Note:** {case['note']}  \n"
                f"**Source:** [{case['source']}]({case['url']}) · checked 9 Dec 2026")
    st.button("Use these discount rates in the model", key="cem_apply_rates", on_click=_set_rates,
              args=(case["dr_cost"], case["dr_qaly"]))
    st.caption("Discount rates are only one part of localisation, and this module does not set the cost-per-QALY "
               "threshold or decision rules for each market. Germany is not listed because AMNOG prices on added "
               "clinical benefit rather than a cost-per-QALY reference case. Guidance changes: check the source "
               "before relying on it.")
    st.divider()
    section_title("", "Exercise: what must change when you take the global model to a new market?",
                  "tick the inputs you would replace with local values")
    answers = {item: st.checkbox(item, key=f"cem_loc_{i}") for i, (item, _, _) in enumerate(cem.LOCALISE_ITEMS)}
    if st.button("Check my answers", type="primary", key="cem_loc_check"):
        st.session_state["cem_loc_done"] = True
    if st.session_state.get("cem_loc_done"):
        correct, total, wrong = cem.score_localisation(answers)
        st.markdown(tile_html("Score", f"{correct} / {total}", "general practice; agencies differ in detail",
                              tone="positive" if not wrong else "caution"), unsafe_allow_html=True)
        for item, must, why in cem.LOCALISE_ITEMS:
            tag = pill_html("Usually changes" if must else "Usually kept", "info" if must else "neutral")
            mark = pill_html("Check", "negative") if item in wrong else ""
            st.markdown(f"{tag} {mark} **{item}**: {why}", unsafe_allow_html=True)


def _objections_tab(params, threshold):
    st.markdown("Payers and review groups raise the same few challenges to most models. Pick one, see what it "
                "does to your result, then practise the answer.")
    base = cem.run(params)
    for o in cem.OBJECTIONS:
        with st.expander(f"“{o['objection']}”"):
            if o["scenario"]:
                scen = dict(params, **o["scenario"])
                if "wane_end" in o["scenario"]:
                    scen["wane_end"] = min(scen["wane_end"], scen["horizon"])
                    scen["wane_start"] = min(scen["wane_start"], scen["wane_end"] - 1)
                r = cem.run(scen)
                x, y = st.columns(2)
                x.markdown(tile_html("Your model", _icer_short(base["inc_cost"], base["inc_qaly"]), "ICER per QALY"),
                           unsafe_allow_html=True)
                y.markdown(tile_html(o["scenario_label"], _icer_short(r["inc_cost"], r["inc_qaly"]), "ICER per QALY",
                                     tone="negative" if r["inc_qaly"] * threshold - r["inc_cost"] < 0 else
                                     "positive"), unsafe_allow_html=True)
            else:
                st.info(o["scenario_label"])
            st.markdown("**How to answer**\n" + "\n".join(f"- {line}" for line in o["answer"]))
    st.caption("Model answers are practice guidance written for this app, not quotes from any agency.")



_CEM_WIDGET_KEYS = {
    "p_prog": "cem_pprog", "p_die_pf": "cem_pdpf", "p_die_prog": "cem_pdp",
    "hr": "cem_hr", "hr_lo": "cem_hrlo", "hr_hi": "cem_hrhi",
    "c_drug": "cem_cdrug", "c_comp": "cem_ccomp", "c_pf": "cem_cpf",
    "c_prog": "cem_cprog", "u_pf": "cem_upf", "u_prog": "cem_uprog",
    "horizon": "cem_hor", "dr_cost": "cem_drc", "dr_qaly": "cem_drq",
    "waning": "cem_wane", "max_tx_years": "cem_maxtx",
}

def _apply_pending_workspace():
    pending = st.session_state.pop("cem_pending_workspace", None)
    if not pending:
        return
    inputs = pending.get("inputs", {})
    for field, key in _CEM_WIDGET_KEYS.items():
        if field in inputs:
            value = inputs[field]
            if field in ("dr_cost", "dr_qaly"):
                value = round(float(value) * 100, 2)
            st.session_state[key] = value
    if "threshold" in inputs:
        st.session_state["cem_thr"] = inputs["threshold"]

def _workspace_manager(params, threshold):
    st.markdown("### Saved model workspaces")
    st.caption("Save the current inputs with assumptions and source notes. Reopening recalculates the model; saved outputs are not treated as authoritative.")
    guest = bool(st.session_state.get("ma_guest_mode"))
    if guest:
        st.info("Guest workspaces are temporary to this browser session. Export JSON to keep a copy.")
    current = {key: value for key, value in params.items() if key in _CEM_WIDGET_KEYS}
    current["threshold"] = threshold
    with st.expander("Save current scenario", expanded=False):
        name = st.text_input("Workspace name", value="Untitled CEA scenario", key="cem_ws_new_name")
        assumptions = st.text_area("Structural and parameter assumptions", key="cem_ws_new_assumptions")
        sources = st.text_area("Source notes / provenance", key="cem_ws_new_sources")
        if st.button("Save current model", key="cem_ws_save"):
            try:
                item = new_workspace("cost_effectiveness", name, current, assumptions, sources)
                save_model_workspace(item)
                st.success(f"Saved “{item['name']}”.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save workspace: {exc}")
    try:
        items = load_model_workspaces("cost_effectiveness")
    except Exception as exc:
        st.error(f"Could not load saved workspaces: {exc}")
        items = []
    if not items:
        st.caption("No saved CEA workspaces yet.")
        return
    by_id = {item["workspace_id"]: item for item in items}
    selected_id = st.selectbox("Saved scenarios", list(by_id),
        format_func=lambda key: f"{by_id[key]['name']} · updated {by_id[key]['updated_at'][:10]}",
        key="cem_ws_selected")
    selected = by_id[selected_id]
    a, b, d = st.columns(3)
    if a.button("Open / recalculate", key="cem_ws_open", use_container_width=True):
        st.session_state["cem_pending_workspace"] = selected
        st.rerun()
    if b.button("Duplicate", key="cem_ws_duplicate", use_container_width=True):
        try:
            copy = new_workspace("cost_effectiveness", f"{selected['name']} copy",
                                 selected["inputs"], selected["assumptions"], selected["source_notes"])
            save_model_workspace(copy)
            st.success("Workspace duplicated.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not duplicate workspace: {exc}")
    if d.button("Delete", key="cem_ws_delete", use_container_width=True):
        try:
            delete_model_workspace(selected_id)
            st.success("Workspace deleted.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not delete workspace: {exc}")
    rename_col, export_col = st.columns(2)
    new_name = rename_col.text_input("Rename selected workspace", value=selected["name"], key="cem_ws_rename")
    if rename_col.button("Save name", key="cem_ws_rename_btn"):
        try:
            renamed = validate_workspace({**selected, "name": new_name,
                "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds")})
            save_model_workspace(renamed)
            st.success("Workspace renamed.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not rename workspace: {exc}")
    export_col.download_button("Export selected workspace (JSON)", export_workspace(selected),
        file_name=f"{selected['workspace_id']}.json", mime="application/json",
        key="cem_ws_export", use_container_width=True)
    upload = st.file_uploader("Import workspace JSON", type=["json"], key="cem_ws_import")
    if st.button("Import workspace", disabled=upload is None, key="cem_ws_import_btn"):
        try:
            if upload is None:
                return
            from ma.model_workspaces import import_workspace
            imported = import_workspace(upload.getvalue(), "cost_effectiveness")
            save_model_workspace(imported)
            st.success("Workspace imported.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not import workspace: {exc}")


def render():
    _apply_pending_workspace()
    page_header("Analyse · Cost-effectiveness model", "Build, stress-test and defend a CEM",
                "A three-state Markov model you can edit, with one-way and probabilistic sensitivity analysis, "
                "country localisation and the objections payers raise.", chip="Illustrative inputs")
    params, threshold = _inputs()
    _workspace_manager(params, threshold)
    tabs = st.tabs(["Results", "One-way sensitivity", "Probabilistic", "Localise", "Payer objections"])
    with tabs[0]:
        _build_tab(params, threshold)
    with tabs[1]:
        _dsa_tab(params, threshold)
    with tabs[2]:
        _psa_tab(params, threshold)
    with tabs[3]:
        _localise_tab(params, threshold)
    with tabs[4]:
        _objections_tab(params, threshold)
