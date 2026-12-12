"""Two-arm descriptive competing-risks comparison workbench."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from ma.competing_risks import compare_competing_risks, bootstrap_competing_risks_comparison
from ma.ui import page_header, section_title


def render():
    page_header(
        "Analyse · Competing risks",
        "Comparative competing-risks analysis",
        "Compare cause-specific cumulative incidence between two independent cohorts using Aalen–Johansen estimates.",
    )
    st.warning(
        "This is a descriptive, unadjusted comparison. It does not estimate a causal treatment effect. "
        "Differences may reflect baseline risk, case mix, follow-up, treatment selection or other confounding."
    )
    upload = st.file_uploader(
        "Two-arm patient-level CSV (arm, follow_up_years, event_type)",
        type=["csv"], key="cr_comparison_upload",
        help="One row per patient. event_type 0 = censored; positive integer codes = mutually exclusive event causes.",
    )
    if upload is None:
        st.info("Upload de-identified data with exactly two arm labels and the required columns.")
        return
    try:
        if upload.size > 2 * 1024 * 1024:
            raise ValueError("CSV exceeds the 2 MB upload limit.")
        frame = pd.read_csv(upload)
        required = {"arm", "follow_up_years", "event_type"}
        if not required.issubset(frame.columns):
            raise ValueError("CSV must contain arm, follow_up_years and event_type columns.")
        if frame["arm"].isna().any():
            raise ValueError("arm labels cannot be missing.")
        frame["arm"] = frame["arm"].astype(str).str.strip()
        if (frame["arm"] == "").any():
            raise ValueError("arm labels cannot be empty.")
        arms = sorted(frame["arm"].unique())
        if len(arms) != 2:
            raise ValueError("The dataset must contain exactly two non-empty arm labels.")
        frame["follow_up_years"] = pd.to_numeric(frame["follow_up_years"], errors="raise")
        raw = pd.to_numeric(frame["event_type"], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(raw).all() or not np.equal(raw, np.floor(raw)).all():
            raise ValueError("event_type must contain integer codes; use 0 for censoring.")
        frame["event_type"] = raw.astype(int)
        for arm in arms:
            subset = frame[frame["arm"] == arm]
            if len(subset) < 2:
                raise ValueError(f"Arm {arm!r} must contain at least two records.")
        common_max = min(float(frame.loc[frame.arm == a, "follow_up_years"].max()) for a in arms)
        if not np.isfinite(common_max) or common_max <= 0:
            raise ValueError("Both arms need positive, finite follow-up.")
    except (ValueError, TypeError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Could not read the comparative dataset: {exc}")
        return

    section_title(1, "Define the comparison")
    treatment = st.selectbox("Treatment / index arm", arms, index=0, key="cr_comp_treatment")
    comparator_options = [a for a in arms if a != treatment]
    comparator = comparator_options[0]
    st.caption(f"Comparator arm: **{comparator}**")
    causes = sorted(int(c) for c in frame.event_type.unique() if c > 0)
    if not causes:
        st.error("At least one observed event cause is required.")
        return
    labels = {}
    cols = st.columns(min(3, len(causes)))
    for i, cause in enumerate(causes):
        labels[cause] = cols[i % len(cols)].text_input(
            f"Event code {cause}", value=f"Cause {cause}", key=f"cr_comp_cause_{cause}"
        ).strip() or f"Cause {cause}"

    section_title(2, "Evaluation horizons and bootstrap")
    defaults = sorted(set(float(round(x, 2)) for x in np.linspace(common_max / 4, common_max, 4) if x > 0))
    raw_grid = st.text_input("Evaluation times in years (comma-separated)",
                             value=", ".join(map(str, defaults)), key="cr_comp_horizons")
    use_bootstrap = st.checkbox("Calculate stratified patient-bootstrap intervals", value=True,
                                key="cr_comp_bootstrap")
    draws = st.slider("Bootstrap draws", 100, 2000, 500, step=100,
                      disabled=not use_bootstrap, key="cr_comp_draws")
    seed = st.number_input("Random seed", min_value=0, max_value=2**32 - 1, value=2026,
                           step=1, key="cr_comp_seed", disabled=not use_bootstrap)

    if st.button("Compare cumulative incidence", type="primary", key="run_cr_comparison"):
        try:
            grid = np.asarray([float(v.strip()) for v in raw_grid.split(",") if v.strip()], dtype=float)
            if len(grid) == 0 or np.any(np.diff(grid) < 0) or np.any(grid > common_max):
                raise ValueError(f"Enter ascending evaluation times no greater than {common_max:g} years.")
            t = frame[frame.arm == treatment]
            c = frame[frame.arm == comparator]
            result = compare_competing_risks(
                t.follow_up_years.to_numpy(), t.event_type.to_numpy(),
                c.follow_up_years.to_numpy(), c.event_type.to_numpy(), grid,
            )
            boot = None
            if use_bootstrap:
                boot = bootstrap_competing_risks_comparison(
                    t.follow_up_years.to_numpy(), t.event_type.to_numpy(),
                    c.follow_up_years.to_numpy(), c.event_type.to_numpy(),
                    grid, draws=int(draws), seed=int(seed),
                )
            st.session_state["cr_comparison_result"] = {
                "treatment": treatment, "comparator": comparator, "times": grid.tolist(),
                "causes": list(result["causes"]), "labels": {str(k): labels[k] for k in result["causes"]},
                "treatment_cif": {str(k): v.tolist() for k,v in result["treatment_cif"].items()},
                "comparator_cif": {str(k): v.tolist() for k,v in result["comparator_cif"].items()},
                "difference": {str(k): v.tolist() for k,v in result["risk_difference"].items()},
                "ratio": {str(k): v.tolist() for k,v in result["risk_ratio"].items()},
                "bootstrap": None if boot is None else {
                    "lower": {str(k): v.tolist() for k,v in boot.difference_lower.items()},
                    "upper": {str(k): v.tolist() for k,v in boot.difference_upper.items()},
                    "accepted": boot.accepted_draws, "requested": boot.requested_draws, "seed": boot.seed,
                },
                "n_treatment": len(t), "n_comparator": len(c),
            }
        except (ValueError, TypeError) as exc:
            st.error(f"Comparison could not run: {exc}")

    saved = st.session_state.get("cr_comparison_result")
    if not saved:
        return
    section_title(3, "Between-arm results")
    a,b = st.columns(2)
    a.metric(saved["treatment"], f"{saved['n_treatment']:,} patients")
    b.metric(saved["comparator"], f"{saved['n_comparator']:,} patients")
    rows = []
    for cause in saved["causes"]:
        key = str(cause)
        for i, horizon in enumerate(saved["times"]):
            difference = saved["difference"][key][i]
            row = {
                "Event cause": saved["labels"][key], "Time (years)": horizon,
                f"{saved['treatment']} CIF": saved["treatment_cif"][key][i],
                f"{saved['comparator']} CIF": saved["comparator_cif"][key][i],
                "Risk difference (percentage points)": 100 * difference,
                "Risk ratio": saved["ratio"][key][i],
            }
            if saved["bootstrap"] is not None:
                low = saved["bootstrap"]["lower"][key][i] * 100
                high = saved["bootstrap"]["upper"][key][i] * 100
                row["Risk difference 95% CI (pp)"] = f"{low:.2f} to {high:.2f}"
            rows.append(row)
    table = pd.DataFrame(rows)
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.caption("Risk difference = treatment/index CIF minus comparator CIF. Positive values indicate higher observed incidence in the treatment/index cohort; negative values indicate lower observed incidence. Ratios are undefined when comparator CIF is zero.")

    chart_rows = []
    for cause in saved["causes"]:
        key = str(cause)
        for arm_key, arm_name in [("treatment_cif", saved["treatment"]), ("comparator_cif", saved["comparator"])]:
            for time, value in zip(saved["times"], saved[arm_key][key]):
                chart_rows.append({"Time (years)": time, "Cumulative incidence": value,
                                   "Event cause": saved["labels"][key], "Cohort": arm_name})
    fig = px.line(pd.DataFrame(chart_rows), x="Time (years)", y="Cumulative incidence",
                  color="Cohort", facet_col="Event cause", markers=True,
                  title="Cause-specific cumulative incidence by cohort")
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis_range=[0, 1])
    st.plotly_chart(fig, use_container_width=True)
    if saved["bootstrap"] is not None:
        b = saved["bootstrap"]
        st.caption(
            f"Stratified patient-level percentile intervals · {b['accepted']:,}/{b['requested']:,} accepted draws · "
            f"seed {b['seed']}. Resampling is performed separately within each cohort and preserves cohort sizes."
        )
    st.caption(
        "The comparison is unadjusted and descriptive. The bootstrap quantifies sampling variability conditional on "
        "the two observed cohorts; it does not address confounding, selection bias, informative censoring, missing data "
        "or model uncertainty. Do not interpret differences as causal treatment effects without an appropriate design "
        "and adjustment strategy. Independent right-censoring and correctly classified mutually exclusive event causes are assumed."
    )
