"""Interactive Aalen–Johansen competing-risks analysis page."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from ma.competing_risks import fit_competing_risks, bootstrap_cumulative_incidence
from ma.ui import page_header, section_title


def render():
    page_header(
        "Analyse · Competing risks",
        "Competing-risks cumulative incidence",
        "Estimate absolute event probabilities with the Aalen–Johansen estimator from right-censored individual patient data.",
    )
    st.warning(
        "Upload de-identified data only. This is a non-parametric descriptive analysis, not a causal model, "
        "regression, extrapolation or a substitute for clinical/statistical review."
    )
    uploaded = st.file_uploader(
        "Patient-level CSV (follow_up_years, event_type)",
        type=["csv"], key="competing_risks_ipd_csv",
        help="event_type = 0 for censored; positive integer codes identify mutually exclusive event causes.",
    )
    if uploaded is None:
        st.info("Upload at least two records. Example columns: follow_up_years,event_type with event codes 0, 1 and 2.")
        return
    try:
        if uploaded.size > 2 * 1024 * 1024:
            raise ValueError("CSV exceeds the 2 MB upload limit.")
        frame = pd.read_csv(uploaded)
        required = {"follow_up_years", "event_type"}
        if not required.issubset(frame.columns):
            raise ValueError("CSV must contain follow_up_years and event_type columns.")
        times = pd.to_numeric(frame["follow_up_years"], errors="raise").to_numpy(dtype=float)
        raw_codes = pd.to_numeric(frame["event_type"], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(raw_codes).all() or not np.equal(raw_codes, np.floor(raw_codes)).all():
            raise ValueError("event_type must contain integer codes; use 0 for censoring.")
        codes = raw_codes.astype(int)
        result = fit_competing_risks(times, codes)
    except (ValueError, TypeError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Could not analyse this dataset: {exc}")
        return

    causes = list(result.causes)
    st.caption(f"{len(times):,} records · {int(np.sum(codes == 0)):,} censored · {len(causes)} observed event cause(s)")
    section_title(1, "Event-cause labels")
    st.caption("Give each positive event code a meaningful label. Labels are presentation-only; the numeric codes remain unchanged.")
    labels = {}
    cols = st.columns(min(3, len(causes)))
    for i, cause in enumerate(causes):
        labels[cause] = cols[i % len(cols)].text_input(
            f"Code {cause}", value=f"Cause {cause}", key=f"competing_risks_label_{cause}"
        ).strip() or f"Cause {cause}"

    section_title(2, "Evaluation times and uncertainty")
    observed_max = float(np.max(times))
    default_grid = sorted(set(float(round(x, 2)) for x in np.linspace(observed_max / 4, observed_max, 4) if x > 0))
    raw_grid = st.text_input(
        "Evaluation times in years (comma-separated, within observed follow-up)",
        value=", ".join(str(x) for x in default_grid),
        key="competing_risks_eval_times",
    )
    use_bootstrap = st.checkbox("Calculate patient-level bootstrap percentile intervals", value=False,
                                key="competing_risks_bootstrap")
    draws = st.slider("Bootstrap draws", 100, 2000, 500, step=100,
                      disabled=not use_bootstrap, key="competing_risks_draws")
    seed = st.number_input("Random seed", min_value=0, max_value=2**32 - 1, value=2026,
                           step=1, disabled=not use_bootstrap, key="competing_risks_seed")

    if st.button("Run competing-risks analysis", type="primary", key="run_competing_risks"):
        try:
            horizons = np.asarray([float(v.strip()) for v in raw_grid.split(",") if v.strip()], dtype=float)
            if horizons.ndim != 1 or len(horizons) < 1:
                raise ValueError("Enter at least one evaluation time.")
            if np.any(horizons > observed_max):
                raise ValueError("Evaluation times must not exceed the maximum observed follow-up.")
            if np.any(np.diff(horizons) < 0):
                raise ValueError("Evaluation times must be in ascending order.")
            point = result.at(horizons)
            boot = None
            if use_bootstrap:
                boot = bootstrap_cumulative_incidence(
                    times, codes, horizons, draws=int(draws), seed=int(seed)
                )
            st.session_state["competing_risks_result"] = {
                "times": horizons.tolist(),
                "survival": point["survival"].tolist(),
                "cif": {str(k): v.tolist() for k, v in point["cumulative_incidence"].items()},
                "labels": {str(k): labels[k] for k in causes},
                "n": int(len(times)),
                "censored": int(np.sum(codes == 0)),
                "events": {str(k): int(np.sum(codes == k)) for k in causes},
                "risk": [int(np.sum(times >= t)) for t in result.times],
                "event_times": result.times.tolist(),
                "cif_full": {str(k): v.tolist() for k, v in result.cumulative_incidence.items()},
                "survival_full": result.survival.tolist(),
                "bootstrap": None if boot is None else {
                    "lower": {str(k): v.tolist() for k, v in boot.lower.items()},
                    "upper": {str(k): v.tolist() for k, v in boot.upper.items()},
                    "accepted": boot.accepted_draws, "requested": boot.requested_draws,
                    "confidence": 0.95, "seed": boot.seed,
                },
            }
        except (ValueError, TypeError) as exc:
            st.error(f"Analysis could not run: {exc}")

    saved = st.session_state.get("competing_risks_result")
    if not saved:
        return
    section_title(3, "Cumulative-incidence results")
    m1, m2, m3 = st.columns(3)
    m1.metric("Patients", f"{saved['n']:,}")
    m2.metric("Censored", f"{saved['censored']:,}")
    m3.metric("Observed causes", str(len(saved["events"])))
    rows = []
    for i, horizon in enumerate(saved["times"]):
        row = {"Time (years)": horizon, "Event-free survival": saved["survival"][i]}
        for cause, values in saved["cif"].items():
            label = saved["labels"][cause]
            row[f"{label} · CIF"] = values[i]
            if saved["bootstrap"] is not None:
                low = saved["bootstrap"]["lower"][cause][i]
                high = saved["bootstrap"]["upper"][cause][i]
                row[f"{label} · 95% CI"] = f"{low:.3f}–{high:.3f}"
        rows.append(row)
    st.dataframe(pd.DataFrame(rows).style.format({
        col: "{:.3f}" for col in pd.DataFrame(rows).columns
        if col == "Event-free survival" or col.endswith("· CIF")
    }), hide_index=True, use_container_width=True)

    chart_rows = []
    for cause, values in saved["cif"].items():
        for horizon, value in zip(saved["times"], values):
            chart_rows.append({"Time (years)": horizon, "Cumulative incidence": value,
                               "Event cause": saved["labels"][cause]})
    for horizon, value in zip(saved["times"], saved["survival"]):
        chart_rows.append({"Time (years)": horizon, "Cumulative incidence": value,
                           "Event cause": "Event-free survival"})
    chart = pd.DataFrame(chart_rows)
    fig = px.line(chart, x="Time (years)", y="Cumulative incidence", color="Event cause",
                  markers=True, title="Event-free survival and cause-specific cumulative incidence")
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_range=[0, 1])
    st.plotly_chart(fig, use_container_width=True)

    counts = [{"Event code": int(k), "Event cause": saved["labels"][k], "Events": v}
              for k, v in saved["events"].items()]
    st.subheader("Observed events by cause")
    st.dataframe(pd.DataFrame(counts), hide_index=True, use_container_width=True)
    if saved["bootstrap"] is not None:
        b = saved["bootstrap"]
        st.caption(
            f"95% patient-level percentile intervals · {b['accepted']:,}/{b['requested']:,} accepted draws · "
            f"seed {b['seed']}. Intervals describe sampling variability, not uncertainty in model structure or confounding."
        )
    st.caption(
        "Aalen–Johansen estimates assume independent right-censoring and correctly classified mutually exclusive causes. "
        "Competing events remain part of the risk process and are not treated as ordinary censoring for the CIF. "
        "No delayed entry, recurrent events, covariate adjustment, Fine–Gray regression, causal inference or extrapolation is included."
    )
