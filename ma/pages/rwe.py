"""Real-world evidence lab: emulate a target trial, then see what the design broke."""
import json
import pandas as pd
import streamlit as st

from ma.rwe_weighting import analyse_doubly_robust, analyse_iptw
from ma.rwe_missingness import analyse_missing_outcomes
from ma.rwe_sensitivity import calculate_e_value
from ma.rwe_ipcw import analyse_ipcw
from ma.rwe_bootstrap import bootstrap_aipw, bootstrap_ipcw
from ma.rwe_heterogeneity import analyse_subgroup_heterogeneity
from ma.rwe_interactions import analyse_aipw_interactions
from ma.rwe_survival import analyse_survival
from ma.rwe_cox import analyse_cox, bootstrap_cox
from ma.rwe_competing import analyse_competing_risks, bootstrap_competing_risks
from ma.rwe_fine_gray import (
    analyse_fine_gray, analyse_fine_gray_time_varying_treatment, bootstrap_fine_gray, bootstrap_standardized_fine_gray_risks,
)
from ma.rwe_fine_gray_bootstrap import bootstrap_fine_gray_time_varying_treatment
from ma.rwe_estimand_comparison import compare_competing_risk_estimands
from ma.rwe_protocol import (
    ASSIGNMENT_OPTIONS, TIME_ZERO_OPTIONS, CONTRAST_OPTIONS, ANALYSIS_OPTIONS,
    CONFOUNDING_OPTIONS, ADHERENCE_OPTIONS, COMPETING_OPTIONS, MISSING_OPTIONS,
    TrialProtocol, assess_protocol, protocol_to_dict,
)
from ma.rwe import (
    ADJUSTERS,
    COMPARATORS,
    INDEX_RULES,
    Design,
    evaluate,
    make_cohort,
)
from ma.ui import page_header, pill_html, section_title, tile_html


@st.cache_data(show_spinner=False)
def _cohort():
    return make_cohort()


@st.cache_data(show_spinner=False)
def _competing_risk_bootstrap(cohort):
    return bootstrap_competing_risks(cohort, n_bootstrap=100)


@st.cache_data(show_spinner=False)
def _fine_gray_bootstrap(cohort):
    return bootstrap_fine_gray(cohort, n_bootstrap=100)



@st.cache_data(show_spinner=False)
def _fine_gray_standardized_bootstrap(cohort):
    return bootstrap_standardized_fine_gray_risks(cohort, n_bootstrap=100)


@st.cache_data(show_spinner=False)
def _fine_gray_time_varying_bootstrap(cohort):
    return bootstrap_fine_gray_time_varying_treatment(cohort, n_bootstrap=100)


@st.cache_data(show_spinner=False)
def _estimand_comparison(cohort):
    return compare_competing_risk_estimands(cohort)


@st.cache_data(show_spinner=False)
def _cox_bootstrap(cohort):
    return bootstrap_cox(cohort, n_bootstrap=100)


def render(go_to=None):
    cohort = _cohort()
    page_header(
        "Analyse · Real-world evidence",
        "Design the trial you wish you had run",
        "A claims database, a new medicine and a cardiovascular outcome. The drug is genuinely "
        "protective, yet most designs will still get the answer wrong. Build the emulated trial and "
        "watch the estimate move.",
        chip="New",
    )

    section_title("1", "Your protocol", "Every control below maps to a documented pitfall.")
    c1, c2, c3 = st.columns(3)
    index_rule = c1.radio("Index date", list(INDEX_RULES), format_func=INDEX_RULES.get, key="rwe_index")
    comparator = c2.radio("Comparator", list(COMPARATORS), format_func=COMPARATORS.get, key="rwe_comp")
    adjust = c3.multiselect("Adjustment set", list(ADJUSTERS),
                            default=["age", "prior_cvd", "visits"],
                            format_func=ADJUSTERS.get, key="rwe_adjust")
    d1, d2 = st.columns(2)
    censor = d1.checkbox("Censor at gaps in enrolment", value=True, key="rwe_censor")
    excl = d2.checkbox("Exclude prior cardiovascular events", value=True, key="rwe_excl")

    design = Design(index_rule=index_rule, comparator=comparator, adjust=tuple(adjust),
                    censor_gaps=censor, exclude_prior_event=excl)
    result = evaluate(cohort, design)
    a, ref = result.analysis, result.reference

    section_title("2", "What your design estimates",
                  "One-year risk of the outcome, standardised over the adjustment set you chose.")
    gap_tone = "positive" if abs(result.bias) < 0.25 else "negative"
    tiles = st.columns(4)
    tiles[0].markdown(tile_html("Your risk difference", f"{a.rd:+.1f} pp",
                                f"{a.n_exposed:,} vs {a.n_comparator:,} patients"), unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Reference design", f"{ref.rd:+.1f} pp",
                                "new-user, active comparator, fully adjusted"), unsafe_allow_html=True)
    tiles[2].markdown(tile_html("Gap to reference", f"{result.bias:+.1f} pp",
                                result.direction, tone=gap_tone), unsafe_allow_html=True)
    tiles[3].markdown(tile_html("Protocol checklist", f"{result.score}/100",
                                f"{sum(i.status == 'pass' for i in result.items)} of "
                                f"{len(result.items)} items met"), unsafe_allow_html=True)

    st.markdown(
        f"Your arms: {pill_html(f'exposed {a.risk_exposed:.1f}%', 'info')} "
        f"{pill_html(f'comparator {a.risk_comparator:.1f}%', 'neutral')} "
        f"{pill_html(f'reference {ref.risk_exposed:.1f}% vs {ref.risk_comparator:.1f}%', 'positive')}",
        unsafe_allow_html=True,
    )
    st.caption("A negative risk difference means the drug looked protective. The reference design is "
               "the one a good protocol would have pre-specified; the gap is what your choices did to it.")

    section_title("3", "What your design broke",
                  "Each finding names the mechanism, not just the label — that is what a reviewer will say.")
    if not result.findings:
        st.markdown(pill_html("No classic bias triggered", "positive"), unsafe_allow_html=True)
        st.caption("This design matches the reference. Try a diagnosis-code index date or a non-user "
                   "comparator to see how quickly a defensible-looking design goes wrong.")
    for f in result.findings:
        st.markdown(
            f"{pill_html(f.title, f.severity)} &nbsp;"
            f"<span style='color:#5B6576'>{f.mechanism}</span>",
            unsafe_allow_html=True,
        )
        st.markdown(f.message)
        st.caption(f"Fix: {f.fix}")

    section_title("4", "What a reviewer would still ask",
                  "A STaRT-RWE-style read of the protocol your choices imply.")
    rows = [{"Item": i.item, "Status": i.status.capitalize(), "Note": i.note} for i in result.items]
    st.dataframe(rows, use_container_width=True, hide_index=True)


    section_title("5", "Go beyond stratification: propensity-score IPTW",
                  "Fit a propensity model using measured baseline covariates, apply stabilised inverse-probability "
                  "weights, and inspect covariate balance and effective sample size.")
    try:
        weighted = analyse_iptw(cohort)
        w1, w2, w3, w4 = st.columns(4)
        w1.markdown(tile_html("IPTW risk difference", f"{weighted.risk_difference:+.2f} pp",
                              "treated minus active comparator"), unsafe_allow_html=True)
        w2.markdown(tile_html("Treated effective N", f"{weighted.ess_treated:.0f}",
                              f"from {weighted.n_treated:,} treated"), unsafe_allow_html=True)
        w3.markdown(tile_html("Comparator effective N", f"{weighted.ess_comparator:.0f}",
                              f"from {weighted.n_comparator:,} comparators"), unsafe_allow_html=True)
        w4.markdown(tile_html("Max |SMD| after weighting", f"{weighted.max_abs_smd_after:.3f}",
                              "target convention: ≤0.10"), unsafe_allow_html=True)
        st.caption(
            f"Unweighted risks: {weighted.risk_treated:.2f}% treated vs "
            f"{weighted.risk_comparator:.2f}% comparator. Propensity-score range: "
            f"{weighted.propensity_min:.3f}–{weighted.propensity_max:.3f}; "
            f"upper weight cap: {weighted.weight_cap:.2f}."
        )
        balance = [
            {"Baseline covariate": name, "SMD before": weighted.balance_before[name],
             "SMD after IPTW": weighted.balance_after[name]}
            for name in weighted.balance_before
        ]
        st.dataframe(balance, use_container_width=True, hide_index=True)
        for warning in weighted.warnings:
            st.warning(warning)
        st.info(
            "IPTW targets balance on the covariates in the propensity model. It does not prove "
            "exchangeability, fix positivity violations, or address unmeasured confounding. "
            "The synthetic cohort deliberately retains unmeasured frailty."
        )
    except ValueError as exc:
        st.error(f"IPTW analysis could not be estimated: {exc}")


    section_title("6", "Cross-check: doubly robust AIPW",
                  "Augmented inverse-probability weighting combines the propensity model with separate outcome "
                  "models. Compare its marginal risk difference and uncertainty with IPTW.")
    try:
        dr = analyse_doubly_robust(cohort)
        d1, d2, d3, d4 = st.columns(4)
        d1.markdown(tile_html("AIPW risk difference", f"{dr.risk_difference:+.2f} pp",
                              "marginal treated minus comparator"), unsafe_allow_html=True)
        d2.markdown(tile_html("95% CI lower", f"{dr.ci_lower:+.2f} pp",
                              "influence-curve approximation"), unsafe_allow_html=True)
        d3.markdown(tile_html("95% CI upper", f"{dr.ci_upper:+.2f} pp",
                              "influence-curve approximation"), unsafe_allow_html=True)
        d4.markdown(tile_html("Standard error", f"{dr.standard_error:.2f} pp",
                              f"{dr.n:,} eligible patients"), unsafe_allow_html=True)
        st.caption(
            f"Modelled marginal risks: {dr.risk_treated:.2f}% treated vs "
            f"{dr.risk_comparator:.2f}% comparator. Propensity-score range: "
            f"{dr.propensity_min:.3f}–{dr.propensity_max:.3f}."
        )
        for warning in dr.warnings:
            st.warning(warning)
        st.info(
            "Double robustness is not a guarantee that this estimate is unbiased. It requires "
            "the causal identification assumptions and at least one correctly specified nuisance "
            "model; the interval is an educational approximation."
        )
    except ValueError as exc:
        st.error(f"Doubly robust analysis could not be estimated: {exc}")



    section_title("7", "Quantify residual confounding: E-value",
                  "Translate the AIPW marginal risks to a risk ratio and assess how strong an unmeasured "
                  "confounder would need to be associated with treatment and outcome to explain away the point estimate.")
    try:
        dr_for_evalue = analyse_doubly_robust(cohort)
        evalue = calculate_e_value(dr_for_evalue.risk_treated, dr_for_evalue.risk_comparator)
        ev1, ev2 = st.columns(2)
        ev1.markdown(tile_html("AIPW risk ratio", f"{evalue.risk_ratio:.3f}",
                               evalue.direction), unsafe_allow_html=True)
        ev2.markdown(tile_html("E-value", f"{evalue.e_value:.2f}",
                               "risk-ratio scale"), unsafe_allow_html=True)
        st.info(
            f"On the risk-ratio scale, an unmeasured confounder would need associations of at least "
            f"{evalue.e_value:.2f}-fold with both treatment and outcome, conditional on measured covariates, "
            "to explain away this point estimate under the E-value assumptions."
        )
        st.warning(
            "This is a point-estimate E-value only. It is not a probability that confounding exists, "
            "does not account for multiple unmeasured confounders or model misspecification, and does not "
            "replace a confidence-limit E-value or a prespecified quantitative bias analysis. "
            "The AIPW risks and this synthetic exercise are illustrative."
        )
    except ValueError as exc:
        st.warning(f"E-value could not be calculated: {exc}")

    section_title("8", "Stress-test incomplete follow-up",
                  "Retain eligible patients whose one-year outcome is not fully observed. Set the event risk "
                  "you believe applies to missing outcomes in each arm and see how the marginal risk difference moves.")
    try:
        baseline_missing = analyse_missing_outcomes(cohort)
        m1, m2 = st.columns(2)
        assumed_treated = m1.slider(
            "Assumed event risk among missing treated patients (%)",
            min_value=0.0, max_value=100.0,
            value=float(round(baseline_missing.complete_case_risk_treated, 1)),
            step=0.5, key="rwe_missing_treated",
        )
        assumed_comparator = m2.slider(
            "Assumed event risk among missing comparator patients (%)",
            min_value=0.0, max_value=100.0,
            value=float(round(baseline_missing.complete_case_risk_comparator, 1)),
            step=0.5, key="rwe_missing_comparator",
        )
        missing = analyse_missing_outcomes(
            cohort, assumed_treated / 100.0, assumed_comparator / 100.0
        )
        m1, m2, m3, m4 = st.columns(4)
        m1.markdown(tile_html("Sensitivity risk difference", f"{missing.risk_difference:+.2f} pp",
                              "treated minus comparator"), unsafe_allow_html=True)
        complete_rd = (missing.complete_case_risk_treated
                       - missing.complete_case_risk_comparator)
        m2.markdown(tile_html("Complete-case difference", f"{complete_rd:+.2f} pp",
                              "observed outcomes only"), unsafe_allow_html=True)
        m3.markdown(tile_html("Missing treated outcomes", f"{missing.missing_treated:,}",
                              f"of {missing.n_treated:,} eligible"), unsafe_allow_html=True)
        m4.markdown(tile_html("Missing comparator outcomes", f"{missing.missing_comparator:,}",
                              f"of {missing.n_comparator:,} eligible"), unsafe_allow_html=True)
        st.caption(
            f"Assumed missing-outcome risks: {missing.assumed_missing_risk_treated:.1f}% treated and "
            f"{missing.assumed_missing_risk_comparator:.1f}% comparator. "
            f"Modelled risks: {missing.risk_treated:.2f}% vs {missing.risk_comparator:.2f}%."
        )
        st.info(
            f"Extreme assignment bounds for the risk difference are "
            f"{missing.rd_lower_bound:+.2f} to {missing.rd_upper_bound:+.2f} percentage points "
            "(all missing treated outcomes assumed event-free and all missing comparator outcomes events, "
            "then the reverse). These are assumption bounds, not confidence intervals."
        )
        st.warning(
            "This pattern-mixture exercise makes missing-not-at-random assumptions visible; it does not "
            "estimate inverse-probability-of-censoring weights or correct selection automatically. "
            "Observed events before loss of coverage remain events. The synthetic cohort is not clinical evidence."
        )
    except ValueError as exc:
        st.error(f"Missing-outcome sensitivity analysis could not be estimated: {exc}")

    section_title("9", "Adjust for incomplete follow-up: fixed-horizon IPCW",
                  "Model the probability that each patient's one-year outcome is observed, conditional on treatment and measured baseline covariates. Stabilised inverse-probability-of-censoring weights reweight the observed outcomes.")
    try:
        ipcw = analyse_ipcw(cohort)
        c1, c2, c3, c4 = st.columns(4)
        c1.markdown(tile_html("IPCW risk difference", f"{ipcw.risk_difference:+.2f} pp",
                              "treated minus active comparator"), unsafe_allow_html=True)
        c2.markdown(tile_html("Treated observed", f"{ipcw.observed_treated:,}",
                              f"{ipcw.observation_rate_treated:.1f}% of eligible"), unsafe_allow_html=True)
        c3.markdown(tile_html("Comparator observed", f"{ipcw.observed_comparator:,}",
                              f"{ipcw.observation_rate_comparator:.1f}% of eligible"), unsafe_allow_html=True)
        c4.markdown(tile_html("Max |SMD| after", f"{ipcw.max_abs_smd_after:.3f}",
                              "baseline covariate balance"), unsafe_allow_html=True)
        st.caption(
            f"Weighted risks: {ipcw.risk_treated:.2f}% treated vs {ipcw.risk_comparator:.2f}% comparator. "
            f"Observation-model probability range: {ipcw.observation_probability_min:.3f}–"
            f"{ipcw.observation_probability_max:.3f}; upper stabilised-weight cap: {ipcw.weight_cap:.2f}. "
            f"Effective sample sizes: {ipcw.ess_treated:.0f} treated and {ipcw.ess_comparator:.0f} comparator."
        )
        censoring = [
            {"Arm": "Treated", "Eligible": ipcw.n_treated, "Observed": ipcw.observed_treated,
             "Censored before endpoint": ipcw.censored_treated,
             "Observation rate": f"{ipcw.observation_rate_treated:.1f}%"},
            {"Arm": "Active comparator", "Eligible": ipcw.n_comparator, "Observed": ipcw.observed_comparator,
             "Censored before endpoint": ipcw.censored_comparator,
             "Observation rate": f"{ipcw.observation_rate_comparator:.1f}%"},
        ]
        st.dataframe(censoring, use_container_width=True, hide_index=True)
        balance = [
            {"Baseline covariate": name, "SMD before": ipcw.balance_before[name],
             "SMD after IPCW": ipcw.balance_after[name]}
            for name in ipcw.balance_before
        ]
        st.dataframe(balance, use_container_width=True, hide_index=True)
        for warning in ipcw.warnings:
            st.warning(warning)
        st.info(
            "This is a fixed-horizon observation model: it estimates the probability that the one-year "
            "endpoint is observed, then weights observed outcomes. A production analysis may need a "
            "time-varying pooled-logistic censoring model, time-updated predictors, prespecified weight "
            "truncation, and robust or bootstrap uncertainty estimates."
        )
    except ValueError as exc:
        st.error(f"IPCW analysis could not be estimated: {exc}")

    section_title("10", "Quantify estimator uncertainty: patient-level bootstrap",
                  "Resample patients and refit the nuisance models in each replicate. Compare percentile intervals with the AIPW influence-curve approximation.")
    try:
        with st.spinner("Running patient-level bootstrap (100 replicates per estimator)…"):
            aipw_boot = bootstrap_aipw(cohort, n_bootstrap=100)
            ipcw_boot = bootstrap_ipcw(cohort, n_bootstrap=100)
        for label, result_boot in (("AIPW", aipw_boot), ("IPCW", ipcw_boot)):
            st.markdown(f"**{label} bootstrap**")
            b1, b2, b3, b4 = st.columns(4)
            b1.markdown(tile_html("Risk difference", f"{result_boot.estimate:+.2f} pp",
                                  "patient-level resampling"), unsafe_allow_html=True)
            b2.markdown(tile_html("Bootstrap SE", f"{result_boot.standard_error:.2f} pp",
                                  "replicate standard deviation"), unsafe_allow_html=True)
            b3.markdown(tile_html("95% percentile CI",
                                  f"{result_boot.ci_lower:+.2f} to {result_boot.ci_upper:+.2f} pp",
                                  "percentile interval"), unsafe_allow_html=True)
            b4.markdown(tile_html("Successful replicates",
                                  f"{result_boot.successful_replicates}/{result_boot.requested_replicates}",
                                  f"{result_boot.failed_replicates} failed"), unsafe_allow_html=True)
        st.warning(
            "Bootstrap intervals quantify sampling variability under this resampling scheme; they do not "
            "remove confounding, selection bias, positivity violations, or model misspecification. "
            "Percentile intervals can be unstable in small or highly weighted samples. A protocol should "
            "pre-specify the resampling unit, replicate count, interval method, and handling of failed fits."
        )
    except ValueError as exc:
        st.error(f"Bootstrap inference could not be estimated: {exc}")

    section_title("11", "Explore treatment-effect heterogeneity",
                  "Refit AIPW within age and baseline cardiovascular-disease subgroups. Treat these as exploratory estimates, not proof that effects differ.")
    try:
        heterogeneity = analyse_subgroup_heterogeneity(cohort)
        if heterogeneity.estimates:
            rows = [{
                "Subgroup": f"{item.dimension}: {item.subgroup}",
                "N": item.n, "Treated": item.treated, "Comparator": item.comparator,
                "Treated risk (%)": round(item.risk_treated, 2),
                "Comparator risk (%)": round(item.risk_comparator, 2),
                "AIPW RD (pp)": round(item.risk_difference, 2),
                "95% CI (pp)": f"{item.ci_lower:+.2f} to {item.ci_upper:+.2f}",
            } for item in heterogeneity.estimates]
            st.dataframe(rows, use_container_width=True, hide_index=True)
        for skipped in heterogeneity.skipped:
            st.caption(f"Not estimated: {skipped}")
        st.warning(
            "Subgroup-specific confidence intervals overlap neither prove nor disprove interaction. "
            "These analyses are exploratory, involve multiple comparisons, and may be underpowered. "
            "A confirmatory claim requires a prespecified treatment-by-subgroup interaction test, "
            "adequate sample size, multiplicity control, and clinical justification. "
            "Unmeasured confounding remains within every subgroup."
        )
    except ValueError as exc:
        st.error(f"Subgroup analysis could not be estimated: {exc}")

    section_title("12", "Test treatment-by-subgroup interaction",
                  "Compare the subgroup-specific AIPW risk differences directly. The contrast is the second subgroup RD minus the reference subgroup RD.")
    try:
        interactions = analyse_aipw_interactions(cohort)
        if interactions.estimates:
            interaction_rows = [{
                "Potential modifier": item.dimension,
                "Reference subgroup": item.reference_subgroup,
                "Comparison subgroup": item.comparison_subgroup,
                "Reference RD (pp)": round(item.reference_rd, 2),
                "Comparison RD (pp)": round(item.comparison_rd, 2),
                "Difference in RDs (pp)": round(item.interaction_contrast, 2),
                "95% Wald CI (pp)": f"{item.ci_lower:+.2f} to {item.ci_upper:+.2f}",
                "Wald p-value": f"{item.p_value:.3f}",
            } for item in interactions.estimates]
            st.dataframe(interaction_rows, use_container_width=True, hide_index=True)
        for skipped in interactions.skipped:
            st.caption(f"Not estimated: {skipped}")
        st.warning(
            "These are approximate Wald contrasts built from separate subgroup AIPW fits; the "
            "standard error assumes the disjoint subgroup estimates are independent. The p-values "
            "are exploratory, unadjusted for the two candidate modifiers, and do not establish "
            "clinical effect modification. Confirmatory use requires a prespecified interaction "
            "model, multiplicity strategy, adequate power, and sensitivity analyses. Residual "
            "confounding and model misspecification can affect every subgroup estimate."
        )
    except ValueError as exc:
        st.error(f"Interaction analysis could not be estimated: {exc}")

    section_title("13", "Time-to-event analysis: Kaplan–Meier and log-rank",
                  "Move beyond a binary one-year endpoint. Estimate unadjusted survival curves, one-year event risk, restricted mean survival time (RMST), and a global log-rank comparison.")
    try:
        survival = analyse_survival(cohort)
        s1, s2, s3, s4 = st.columns(4)
        s1.markdown(tile_html("Treated 1-year event risk", f"{survival.treated.risk_365 * 100:.1f}%",
                              f"{survival.treated.events:,} events / {survival.treated.n:,} patients"), unsafe_allow_html=True)
        s2.markdown(tile_html("Comparator 1-year event risk", f"{survival.comparator.risk_365 * 100:.1f}%",
                              f"{survival.comparator.events:,} events / {survival.comparator.n:,} patients"), unsafe_allow_html=True)
        s3.markdown(tile_html("RMST difference", f"{survival.rmst_difference_days:+.1f} days",
                              "treated minus comparator"), unsafe_allow_html=True)
        s4.markdown(tile_html("Log-rank p-value", f"{survival.logrank_p_value:.4f}",
                              f"χ²(1) = {survival.logrank_chi_square:.2f}"), unsafe_allow_html=True)
        curve_times = sorted({0.0, 365.0} | {point.day for point in survival.treated.curve}
                             | {point.day for point in survival.comparator.curve})
        def _survival_at(curve, day):
            value = 1.0
            for point in curve:
                if point.day > day:
                    break
                value = point.survival
            return value * 100.0
        curve_data = [{
            "Day": day,
            "Treated survival (%)": _survival_at(survival.treated.curve, day),
            "Active comparator survival (%)": _survival_at(survival.comparator.curve, day),
        } for day in curve_times]
        st.line_chart(curve_data, x="Day", y=["Treated survival (%)", "Active comparator survival (%)"])
        st.caption(
            f"One-year survival difference (treated minus comparator): "
            f"{survival.survival_difference_365:+.2f} percentage points. "
            f"One-year risk difference: {survival.risk_difference_365:+.2f} percentage points."
        )
        for warning in survival.warnings:
            st.warning(warning)
    except ValueError as exc:
        st.error(f"Time-to-event analysis could not be estimated: {exc}")


    section_title("14", "Build a target-trial protocol and estimand",
                  "Turn the design into a reviewable protocol specification. The checks flag omissions and internal inconsistencies; they do not certify causal validity.")
    with st.form("rwe_target_trial_protocol"):
        protocol_title = st.text_input("Protocol title", value="Comparative effectiveness of treatment A versus active comparator")
        p1, p2 = st.columns(2)
        target_population = p1.text_area("Target population", value="Adults with the condition of interest who are eligible for either strategy", height=75)
        estimand_population = p2.text_area("Estimand population", value="All eligible new users at baseline", height=75)
        p1, p2 = st.columns(2)
        inclusion = p1.text_area("Inclusion criteria", value="Document diagnosis, disease stage, and baseline eligibility window", height=75)
        exclusion = p2.text_area("Exclusion criteria", value="Exclude prior outcome events when estimating first occurrence", height=75)
        p1, p2 = st.columns(2)
        treatment = p1.text_area("Treatment strategy", value="Initiate treatment A at baseline and follow the assigned strategy", height=75)
        comparator_strategy = p2.text_area("Comparator strategy", value="Initiate the active comparator at the same baseline", height=75)
        p1, p2, p3 = st.columns(3)
        assignment = p1.selectbox("Assignment mechanism", ASSIGNMENT_OPTIONS)
        time_zero = p2.selectbox("Time-zero alignment", TIME_ZERO_OPTIONS)
        followup_days = p3.number_input("Follow-up (days)", min_value=1, max_value=3650, value=365, step=30)
        outcome = st.text_input("Primary outcome", value="First occurrence of the prespecified clinical outcome")
        p1, p2 = st.columns(2)
        censoring = p1.selectbox("Censoring strategy", (
            "Administrative end or loss of observable coverage",
            "Administrative end only",
            "Other prespecified censoring strategy",
        ))
        contrast = p2.selectbox("Causal contrast", CONTRAST_OPTIONS)
        p1, p2 = st.columns(2)
        analysis_method = p1.selectbox("Primary analysis", ANALYSIS_OPTIONS)
        confounding = p2.selectbox("Confounding-control strategy", CONFOUNDING_OPTIONS)
        p1, p2 = st.columns(2)
        adherence = p1.selectbox("Adherence / deviation handling", ADHERENCE_OPTIONS)
        competing = p2.selectbox("Competing-event strategy", COMPETING_OPTIONS)
        missing = st.selectbox("Missing-data strategy", MISSING_OPTIONS)
        submitted = st.form_submit_button("Assess protocol and generate estimand", type="primary")
    if submitted:
        protocol = TrialProtocol(
            title=protocol_title, target_population=target_population,
            inclusion_criteria=inclusion, exclusion_criteria=exclusion,
            treatment_strategy=treatment, comparator_strategy=comparator_strategy,
            assignment_mechanism=assignment, time_zero=time_zero, outcome=outcome,
            follow_up_days=int(followup_days), censoring_strategy=censoring,
            causal_contrast=contrast, analysis_method=analysis_method,
            confounding_strategy=confounding, adherence_strategy=adherence,
            competing_event_strategy=competing, missing_data_strategy=missing,
            estimand_population=estimand_population,
        )
        st.session_state["rwe_protocol_assessment"] = protocol_to_dict(protocol)
    protocol_export = st.session_state.get("rwe_protocol_assessment")
    if protocol_export:
        assessment = protocol_export["assessment"]
        q1, q2 = st.columns(2)
        q1.markdown(tile_html("Protocol completeness score", f"{assessment['score']}/100",
                              "automated consistency screen"), unsafe_allow_html=True)
        q2.markdown(tile_html("Review status",
                              "Ready for expert review" if assessment["ready_for_review"] else "Critical gaps remain",
                              "not regulatory or causal validation",
                              tone="positive" if assessment["ready_for_review"] else "negative"),
                    unsafe_allow_html=True)
        st.markdown("**Generated estimand**")
        st.info(protocol_export["estimand_statement"])
        findings = assessment["findings"]
        if findings:
            st.dataframe([{
                "Severity": item["severity"].capitalize(),
                "Domain": item["domain"],
                "Finding": item["finding"],
                "Recommended action": item["recommendation"],
            } for item in findings], use_container_width=True, hide_index=True)
        else:
            st.success("No issues were flagged by the automated checks.")
        st.download_button(
            "Download protocol and assessment (JSON)",
            data=json.dumps(protocol_export, indent=2),
            file_name="target_trial_protocol.json",
            mime="application/json",
        )
        st.caption("A high score only means the selected fields passed these limited checks. Confirm clinical relevance, causal assumptions, estimand attributes, diagnostics, and analysis details with expert review.")


    section_title("15", "Covariate-adjusted survival: Cox proportional hazards",
                  "Estimate adjusted hazard ratios alongside Kaplan–Meier curves. Review the exploratory Schoenfeld-residual time-trend screen before interpreting the model.")
    try:
        cox = analyse_cox(cohort)
        treatment_cox = cox.coefficients[0]
        a, b, c = st.columns(3)
        a.markdown(tile_html("Adjusted treatment HR", f"{treatment_cox.hazard_ratio:.2f}",
                             f"95% CI {treatment_cox.ci_lower:.2f}–{treatment_cox.ci_upper:.2f}"))
        b.markdown(tile_html("Observed events", f"{cox.events:,}", f"Eligible patients: {cox.n:,}"))
        c.markdown(tile_html("Model fit", "Converged" if cox.converged else "Not converged",
                             f"Newton iterations: {cox.iterations}",
                             tone="positive" if cox.converged else "negative"))
        st.markdown("**Adjusted hazard ratios**")
        st.dataframe([{
            "Covariate": item.covariate,
            "Hazard ratio": item.hazard_ratio,
            "95% CI lower": item.ci_lower,
            "95% CI upper": item.ci_upper,
            "Model-based SE (log HR)": item.standard_error,
            "Model-based 95% CI": f"{item.ci_lower:.2f}–{item.ci_upper:.2f}",
            "Model-based p-value": item.p_value,
            "Robust sandwich SE (log HR)": item.robust_standard_error,
            "Robust sandwich 95% CI": f"{item.robust_ci_lower:.2f}–{item.robust_ci_upper:.2f}",
            "Robust sandwich p-value": item.robust_p_value,
        } for item in cox.coefficients], use_container_width=True, hide_index=True)
        st.caption(
            "The table reports both model-based and patient-level sandwich standard errors. "
            "The sandwich estimator uses the fitted Cox score residuals with Efron tie handling; "
            "its normal-approximation interval is asymptotic and has no small-sample correction."
        )
        st.markdown("**Exploratory proportional-hazards diagnostic**")
        st.caption("A residual-versus-log-time correlation screen; p<0.05 is a flag to investigate, not a definitive PH test.")
        st.dataframe([{
            "Covariate": item.covariate,
            "Residual/time correlation": item.residual_time_correlation,
            "Screen p-value": item.p_value,
            "Flag": "Investigate" if item.possible_violation else "No flag",
        } for item in cox.diagnostics], use_container_width=True, hide_index=True)
        residual_plot = pd.DataFrame([
            {"Log event time": event_time, "Schoenfeld residual": residual,
             "Covariate": item.covariate}
            for item in cox.diagnostics
            for event_time, residual in item.residual_points
        ])
        if not residual_plot.empty:
            st.markdown("**Event-time residual plot**")
            st.scatter_chart(
                residual_plot,
                x="Log event time",
                y="Schoenfeld residual",
                color="Covariate",
                use_container_width=True,
            )
            st.caption(
                "Each point is the event-time mean Schoenfeld residual for a covariate, "
                "plotted against log(time + 1). Tied failures use the Efron-average expected "
                "covariate. A systematic trend around zero can indicate time-varying effects; "
                "this remains an unscaled exploratory screen, not a formal PH test."
            )
        st.markdown("**Treatment-effect proportionality sensitivity**")
        tv = cox.time_varying_treatment
        st.caption(
            "A nested extended Cox model adds one treatment × log(time + 1) interaction. "
            "The likelihood-ratio test evaluates this single functional form; it is not a global PH test."
        )
        st.metric("Treatment × log-time interaction LRT p-value", f"{tv.p_value:.4g}")
        st.dataframe([{
            "Follow-up day": item.day,
            "Time-specific adjusted HR": item.hazard_ratio,
            "95% CI lower": item.ci_lower,
            "95% CI upper": item.ci_upper,
        } for item in tv.estimates], use_container_width=True, hide_index=True)
        st.caption(
            "Time-specific HRs are conditional model-based estimates from the extended model. "
            "They are not causal effects and should not be selected post hoc to support a preferred conclusion."
        )
        st.markdown("**Patient-level coefficient influence screen**")
        st.dataframe([{
            "Covariate": item.covariate,
            "Maximum |DFBETA|": item.maximum_absolute_dfbeta,
            "Records above screen": item.flagged_records,
            "Screening threshold": item.screening_threshold,
        } for item in cox.influence_diagnostics], use_container_width=True, hide_index=True)
        st.caption(
            "DFBETA approximates the standardised coefficient change associated with deleting "
            "one patient, using the fitted information matrix and patient-level score residuals. "
            "The 2/sqrt(n) threshold is a heuristic screen, not a deletion rule. Review source "
            "records, coding and model specification; retain observations unless a defensible "
            "data-quality or protocol reason supports correction or exclusion."
        )
        st.markdown("**Patient-level martingale and deviance residuals**")
        residual = cox.residual_diagnostics
        st.metric("Records with |deviance residual| > 2", residual.flagged_deviance_records)
        st.caption(
            f"Maximum |martingale residual|: {residual.maximum_absolute_martingale:.3f}; "
            f"median |deviance residual|: {residual.median_absolute_deviance:.3f}. "
            "Residuals are plotted against the fitted linear predictor. Values beyond ±2 "
            "are a review prompt, not an exclusion rule."
        )
        residual_frame = pd.DataFrame([{
            "Fitted linear predictor": item[0],
            "Martingale residual": item[1],
            "Deviance residual": item[2],
        } for item in residual.points])
        st.markdown("Martingale residuals")
        st.scatter_chart(
            residual_frame, x="Fitted linear predictor", y="Martingale residual"
        )
        st.markdown("Deviance residuals")
        st.scatter_chart(
            residual_frame, x="Fitted linear predictor", y="Deviance residual"
        )
        st.caption(
            "These are descriptive diagnostics based on a Breslow baseline cumulative "
            "hazard. They do not constitute a formal global goodness-of-fit test or "
            "validate proportional hazards, functional form, or causal assumptions."
        )
        st.markdown("**One-year absolute-risk calibration**")
        calibration_frame = pd.DataFrame([{
            "Predicted net risk (%)": 100 * item.predicted_net_risk,
            "Observed KM net risk (%)": 100 * item.observed_km_net_risk,
            "Risk group": f"Group {item.group}",
            "Patients": item.n,
        } for item in cox.calibration])
        st.dataframe(calibration_frame, use_container_width=True, hide_index=True)
        st.line_chart(
            calibration_frame.set_index("Risk group")[[
                "Predicted net risk (%)", "Observed KM net risk (%)"
            ]]
        )
        summary = cox.calibration_summary
        cal_left, cal_middle, cal_right = st.columns(3)
        cal_left.metric("Mean predicted one-year net risk", f"{100 * summary.mean_predicted_net_risk:.1f}%")
        cal_middle.metric("Observed one-year KM net risk", f"{100 * summary.observed_km_net_risk:.1f}%")
        cal_right.metric(
            "Calibration-in-the-large difference",
            f"{100 * summary.calibration_in_large_difference:+.1f} pp",
            help="Observed overall KM net risk minus mean predicted net risk; positive values indicate underprediction.",
        )
        st.metric(
            "Apparent Cox calibration slope", f"{summary.calibration_slope:.2f}",
            help=(f"95% model-based CI: {summary.calibration_slope_ci_lower:.2f}–"
                  f"{summary.calibration_slope_ci_upper:.2f}. A slope of 1 is ideal; "
                  "below 1 can indicate predictions are too extreme."),
        )
        st.caption(
            "Patients are ranked by predicted one-year net risk and split into up to five "
            "groups. Observed risk is 1−Kaplan–Meier within each group. Competing deaths are "
            "treated as censored to match the cause-specific Cox model; therefore this is "
            "net-risk calibration, not calibration of the real-world cumulative incidence. "
            "Grouped calibration is descriptive and is not external validation."
        )
        st.markdown("**Continuous-covariate functional-form sensitivity**")
        st.caption(
            "Each continuous term (age, HbA1c, visits) is compared with a model that adds one "
            "quadratic term. The likelihood-ratio screen tests whether that added term improves "
            "partial likelihood; it does not replace spline plots or clinical judgement."
        )
        st.dataframe([{
            "Covariate": item.covariate,
            "LR statistic": item.likelihood_ratio_statistic,
            "Degrees of freedom": item.degrees_of_freedom,
            "Quadratic-term p-value": item.p_value,
            "Screen": "Investigate" if item.possible_nonlinearity else "No flag",
        } for item in cox.functional_form_diagnostics], use_container_width=True, hide_index=True)
        st.caption(
            "A patient-level bootstrap is available on demand. It resamples patients and refits "
            "the adjusted Cox model; the percentile interval is reported on the hazard-ratio scale."
        )
        if st.button("Calculate adjusted Cox bootstrap interval (100 replicates)",
                     key="rwe_cox_bootstrap"):
            try:
                with st.spinner("Running Cox patient-level bootstrap (100 replicates)…"):
                    cox_boot = _cox_bootstrap(cohort)
                st.metric(
                    "Bootstrap 95% percentile CI for adjusted treatment HR",
                    f"{cox_boot.ci_lower:.2f}–{cox_boot.ci_upper:.2f}",
                    help=(
                        f"Bootstrap SE on log-HR scale: {cox_boot.standard_error_log_hr:.3f}. "
                        f"{cox_boot.successful_replicates}/{cox_boot.requested_replicates} "
                        "replicates successful."
                    ),
                )
                st.caption(
                    f"Bootstrap SE on log-HR scale: {cox_boot.standard_error_log_hr:.3f}; "
                    f"{cox_boot.successful_replicates}/{cox_boot.requested_replicates} "
                    f"replicates successful ({cox_boot.failed_replicates} failed)."
                )
            except ValueError as exc:
                st.warning(f"Cox bootstrap interval could not be estimated: {exc}")
        for warning in cox.warnings:
            st.warning(warning)
    except ValueError as exc:
        st.error(f"Adjusted Cox analysis could not be estimated: {exc}")


    section_title("16", "Competing risks: Aalen–Johansen cumulative incidence",
                  "Estimate the one-year probability of MACE while treating non-MACE death as a competing event, not as ordinary censoring.")
    try:
        competing_risks = analyse_competing_risks(cohort)
        left, right = st.columns(2)
        left.markdown(tile_html("MACE cumulative incidence · treated",
                                f"{100 * competing_risks.treated.cif_365:.1f}%",
                                f"{competing_risks.treated.events:,} MACE events"), unsafe_allow_html=True)
        right.markdown(tile_html("MACE cumulative incidence · comparator",
                                 f"{100 * competing_risks.comparator.cif_365:.1f}%",
                                 f"{competing_risks.comparator.events:,} MACE events"), unsafe_allow_html=True)
        st.metric("Unadjusted one-year MACE CIF difference (treated − comparator)",
                  f"{competing_risks.cif_difference_365:+.1f} percentage points")
        try:
            cif_bootstrap = _competing_risk_bootstrap(cohort)
            st.caption(
                f"Patient-level bootstrap 95% percentile CI: "
                f"{cif_bootstrap.ci_lower:+.1f} to {cif_bootstrap.ci_upper:+.1f} pp "
                f"(SE {cif_bootstrap.standard_error:.2f}; "
                f"{cif_bootstrap.successful_replicates}/{cif_bootstrap.requested_replicates} "
                "replicates successful)."
            )
        except ValueError as exc:
            st.warning(f"Competing-risk bootstrap interval could not be estimated: {exc}")
        st.dataframe([{
            "Arm": arm.arm,
            "Eligible N": arm.n,
            "MACE events": arm.events,
            "Competing deaths": arm.competing_events,
            "Censored": arm.censored,
            "MACE CIF": f"{100 * arm.cif_365:.1f}%",
            "Death CIF": f"{100 * arm.competing_cif_365:.1f}%",
        } for arm in (competing_risks.treated, competing_risks.comparator)],
            use_container_width=True, hide_index=True)
        curve_rows = []
        for arm in (competing_risks.treated, competing_risks.comparator):
            for point in arm.curve:
                curve_rows.append({
                    "Day": point.day,
                    f"{arm.arm} · MACE CIF": 100 * point.cif_event,
                    f"{arm.arm} · death CIF": 100 * point.cif_competing,
                })
        st.markdown("**Cumulative-incidence curves**")
        st.line_chart(curve_rows, x="Day", y=[
            "Treated · MACE CIF", "Active comparator · MACE CIF",
            "Treated · death CIF", "Active comparator · death CIF",
        ])
        for warning in competing_risks.warnings:
            st.warning(warning)
    except ValueError as exc:
        st.error(f"Competing-risk analysis could not be estimated: {exc}")

    section_title("17", "Adjusted competing-risk regression: Fine–Gray",
                  "Model the MACE subdistribution hazard while retaining patients who experience non-MACE death in the subdistribution risk set.")
    try:
        fine_gray = analyse_fine_gray(cohort)
        fg1, fg2, fg3 = st.columns(3)
        fg1.markdown(tile_html(
            "Adjusted treatment sHR", f"{fine_gray.treatment_sahr:.2f}",
            f"95% CI {fine_gray.treatment_ci_lower:.2f}–{fine_gray.treatment_ci_upper:.2f}",
        ), unsafe_allow_html=True)
        fg2.markdown(tile_html("MACE events", f"{fine_gray.mace_events:,}",
                               f"Competing deaths: {fine_gray.competing_deaths:,}"))
        fg3.markdown(tile_html("Model fit", "Converged" if fine_gray.converged else "Not converged",
                               f"Newton iterations: {fine_gray.iterations}",
                               tone="positive" if fine_gray.converged else "negative"))
        st.dataframe([{
            "Covariate": item.covariate,
            "Subdistribution HR": item.subdistribution_hazard_ratio,
            "95% CI lower": item.ci_lower,
            "95% CI upper": item.ci_upper,
            "Standard error (log sHR)": item.standard_error,
            "Wald p-value": item.p_value,
        } for item in fine_gray.coefficients], use_container_width=True, hide_index=True)
        st.caption(
            f"Eligible N={fine_gray.n:,}; MACE={fine_gray.mace_events:,}; "
            f"competing deaths={fine_gray.competing_deaths:,}; censored={fine_gray.censored:,}. "
            f"Treatment Wald p-value: {fine_gray.treatment_p_value:.4g}."
        )
        st.caption(
            f"Event support by treatment arm — MACE: treated {fine_gray.treatment_mace_events:,}, "
            f"comparator {fine_gray.comparator_mace_events:,}; "
            f"descriptive MACE events per coefficient: {fine_gray.events_per_parameter:.1f}; "
            f"information-matrix condition number: {fine_gray.information_condition_number:.2g}."
        )
        with st.expander("Patient-level coefficient influence (DFBETA screening)"):
            st.dataframe([{
                "Covariate": item.covariate,
                "Maximum |DFBETA|": item.maximum_absolute_dfbeta,
                "Records above threshold": item.flagged_records,
                "Screening threshold": item.screening_threshold,
            } for item in fine_gray.influence_diagnostics],
                use_container_width=True, hide_index=True)
            st.caption(
                "Approximate case-influence screening uses patient-level score contributions and "
                "the fitted inverse information matrix. The 2/sqrt(n) threshold is a heuristic, "
                "not a deletion rule or formal outlier test. The censoring-weight model is treated "
                "as fixed for this diagnostic; inspect flagged records and rerun prespecified "
                "sensitivity analyses rather than automatically excluding patients."
            )
        from ma.rwe_fine_gray import standardize_fine_gray_risks
        standardized = standardize_fine_gray_risks(cohort)
        st.markdown("**Proportional subdistribution-hazards sensitivity**")
        st.caption(
            "Test whether the treatment association changes over follow-up using a treatment × "
            "centred log-time interaction. The treatment sHR is parameterised at day 180."
        )
        try:
            time_varying_fg = analyse_fine_gray_time_varying_treatment(cohort)
            st.dataframe([{
                "Follow-up day": item.day,
                "Time-specific treatment sHR": item.subdistribution_hazard_ratio,
                "95% CI lower": item.ci_lower,
                "95% CI upper": item.ci_upper,
            } for item in time_varying_fg.estimates], use_container_width=True, hide_index=True)
            st.metric(
                "Treatment × log-time likelihood-ratio p-value",
                f"{time_varying_fg.likelihood_ratio_p_value:.4g}",
                help=(
                    f"LR statistic {time_varying_fg.likelihood_ratio_statistic:.3f}; "
                    "one degree of freedom, comparing the interaction model with the proportional model."
                ),
            )
            for warning in time_varying_fg.warnings:
                st.caption(warning)
            st.caption(
                "Model-based Wald intervals are shown above. A patient-level bootstrap is available "
                "on demand to refit both Fine–Gray models and the censoring weights in each replicate."
            )
            if st.button(
                "Calculate time-varying Fine–Gray bootstrap intervals (100 replicates)",
                key="rwe_fine_gray_time_varying_bootstrap",
            ):
                try:
                    with st.spinner(
                        "Refitting time-varying Fine–Gray models across 100 patient bootstrap samples…"
                    ):
                        time_varying_boot = _fine_gray_time_varying_bootstrap(cohort)
                    st.dataframe([{
                        "Follow-up day": item.day,
                        "Time-specific treatment sHR": item.estimate,
                        "95% bootstrap CI lower": item.ci_lower,
                        "95% bootstrap CI upper": item.ci_upper,
                        "Bootstrap SE (log-sHR)": item.standard_error_log_sahr,
                    } for item in time_varying_boot.estimates],
                        use_container_width=True, hide_index=True)
                    st.caption(
                        f"{time_varying_boot.successful_replicates}/"
                        f"{time_varying_boot.requested_replicates} replicates successful; "
                        f"{time_varying_boot.failed_replicates} failed. Percentile intervals are "
                        "calculated on the log-sHR scale and quantify patient-sampling variability "
                        "under the fitted model."
                    )
                except ValueError as exc:
                    st.warning(f"Time-varying Fine–Gray bootstrap could not be estimated: {exc}")
        except ValueError as exc:
            st.warning(f"Time-varying Fine–Gray sensitivity could not be estimated: {exc}")

        st.markdown("**Covariate-standardized absolute MACE risk**")
        sr1, sr2, sr3 = st.columns(3)
        sr1.metric("Treated standardized risk", f"{100 * standardized.treated_risk:.1f}%")
        sr2.metric("Comparator standardized risk", f"{100 * standardized.comparator_risk:.1f}%")
        sr3.metric("Standardized risk difference", f"{100 * standardized.risk_difference:+.1f} pp")

        st.caption(
            "A patient-level bootstrap can quantify sampling uncertainty for these standardized risks. "
            "Each replicate refits the Fine–Gray model and recomputes both counterfactual risks."
        )
        if st.button("Calculate standardized-risk bootstrap intervals (100 replicates)",
                     key="rwe_fine_gray_standardized_bootstrap"):
            try:
                with st.spinner("Refitting standardized Fine–Gray risks across 100 patient bootstrap samples…"):
                    standardized_boot = _fine_gray_standardized_bootstrap(cohort)
                st.dataframe([
                    {
                        "Standardized outcome": "Treated risk",
                        "95% bootstrap percentile CI": (
                            f"{100 * standardized_boot.treated_ci_lower:.1f}%–"
                            f"{100 * standardized_boot.treated_ci_upper:.1f}%"
                        ),
                        "Bootstrap SE": f"{100 * standardized_boot.treated_standard_error:.2f} pp",
                    },
                    {
                        "Standardized outcome": "Comparator risk",
                        "95% bootstrap percentile CI": (
                            f"{100 * standardized_boot.comparator_ci_lower:.1f}%–"
                            f"{100 * standardized_boot.comparator_ci_upper:.1f}%"
                        ),
                        "Bootstrap SE": f"{100 * standardized_boot.comparator_standard_error:.2f} pp",
                    },
                    {
                        "Standardized outcome": "Risk difference",
                        "95% bootstrap percentile CI": (
                            f"{100 * standardized_boot.risk_difference_ci_lower:+.1f} to "
                            f"{100 * standardized_boot.risk_difference_ci_upper:+.1f} pp"
                        ),
                        "Bootstrap SE": f"{100 * standardized_boot.risk_difference_standard_error:.2f} pp",
                    },
                ], use_container_width=True, hide_index=True)
                st.caption(
                    f"{standardized_boot.successful_replicates}/{standardized_boot.requested_replicates} "
                    f"replicates successful; {standardized_boot.failed_replicates} failed. "
                    "Intervals quantify patient-sampling variability under the fitted model."
                )
            except ValueError as exc:
                st.warning(f"Standardized-risk bootstrap could not be estimated: {exc}")
        st.caption(
            f"Model-based standardized subdistribution risks through day {standardized.horizon_days}; "
            f"predictions average both counterfactual treatment assignments over the same {standardized.n:,} "
            "eligible patients. These are not observed Aalen–Johansen estimates."
        )
        st.info(
            "The subdistribution hazard ratio is not a risk ratio and is not the cause-specific hazard ratio. "
            "Read it alongside the absolute Aalen–Johansen cumulative-incidence curves above."
        )
        st.caption(
            "A patient-level bootstrap is available on demand. It refits the adjusted model "
            "and censoring weights in each replicate; this avoids delaying the initial page load."
        )
        if st.button("Calculate Fine–Gray bootstrap interval (100 replicates)",
                     key="rwe_fine_gray_bootstrap"):
            try:
                with st.spinner("Running Fine–Gray patient-level bootstrap (100 replicates)…"):
                    fg_boot = _fine_gray_bootstrap(cohort)
                st.metric(
                    "Bootstrap 95% percentile CI for adjusted treatment sHR",
                    f"{fg_boot.ci_lower:.2f}–{fg_boot.ci_upper:.2f}",
                    help=(
                        f"Bootstrap SE on log-sHR scale: {fg_boot.standard_error_log_sahr:.3f}. "
                        f"{fg_boot.successful_replicates}/{fg_boot.requested_replicates} "
                        "replicates successful."
                    ),
                )
                st.caption(
                    f"Bootstrap SE on log-sHR scale: {fg_boot.standard_error_log_sahr:.3f}; "
                    f"{fg_boot.successful_replicates}/{fg_boot.requested_replicates} "
                    f"replicates successful ({fg_boot.failed_replicates} failed)."
                )
            except ValueError as exc:
                st.warning(f"Fine–Gray bootstrap interval could not be estimated: {exc}")
        for warning in fine_gray.warnings:
            st.warning(warning)
    except ValueError as exc:
        st.error(f"Adjusted Fine–Gray analysis could not be estimated: {exc}")

    section_title("18", "Interpret the competing-risk estimands side by side",
                  "Compare the cause-specific hazard, Fine–Gray subdistribution hazard, and absolute cumulative-incidence difference without treating them as interchangeable.")
    try:
        comparison = _estimand_comparison(cohort)
        st.dataframe([
            {
                "Estimand": "Cause-specific hazard ratio",
                "Estimate": comparison.cause_specific_hr,
                "95% CI": f"{comparison.cause_specific_ci_lower:.2f}–{comparison.cause_specific_ci_upper:.2f}",
                "Analysis set N": comparison.cause_specific_n,
                "Events": comparison.cause_specific_events,
                "Interpretation": "Instantaneous MACE hazard among patients still event-free; competing death is censored.",
            },
            {
                "Estimand": "Fine–Gray subdistribution HR",
                "Estimate": comparison.subdistribution_hr,
                "95% CI": f"{comparison.subdistribution_ci_lower:.2f}–{comparison.subdistribution_ci_upper:.2f}",
                "Analysis set N": comparison.fine_gray_n,
                "Events": comparison.fine_gray_events,
                "Interpretation": "Relative subdistribution hazard linked to the MACE cumulative-incidence function; competing deaths remain represented in the risk set.",
            },
            {
                "Estimand": "Unadjusted 1-year MACE CIF difference",
                "Estimate": comparison.cif_difference_pp,
                "95% CI": "Not adjusted",
                "Analysis set N": comparison.cif_n,
                "Events": comparison.cif_events,
                "Interpretation": "Absolute treated-minus-comparator probability difference from Aalen–Johansen.",
            },
        ], use_container_width=True, hide_index=True)
        st.info(
            "These estimates answer different questions. A cause-specific HR is not a Fine–Gray sHR, "
            "and neither is an absolute risk difference. The Aalen–Johansen contrast is unadjusted; "
            "the regression estimates are adjusted associations. Do not select a model by which p-value "
            "is smaller — prespecify the estimand based on the clinical and payer decision."
        )
        st.warning(
            "The underlying analyses use related but not identical eligibility/censoring implementations "
            "and simplified model-based inference. This side-by-side view is a teaching comparison, not "
            "a formal head-to-head estimator validation. Residual confounding, informative censoring, "
            "model misspecification, and the synthetic nature of the cohort remain."
        )
    except ValueError as exc:
        st.warning(f"Competing-risk estimand comparison could not be completed: {exc}")

    with st.expander("Why the cohort behaves this way"):
        st.markdown(
            "The cohort is synthetic but not arbitrary: the patients who get treated are the sicker "
            "ones (more visits, worse control, more prior disease), and the drug genuinely cuts the "
            "hazard. That combination is what makes confounding by indication so convincing — the "
            "crude comparison is biased in a direction that looks like a finding.\n\n"
            "Two things are deliberately unmeasurable in the data: severity itself, and the fact that "
            "disenrolment tracks illness. Visit frequency is the only proxy you are offered for the "
            "first, which is why leaving it out leaves residual confounding."
        )
