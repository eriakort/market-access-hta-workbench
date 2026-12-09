"""Model audit page: review a submitted model, then see what the defects cost.

The learner is handed a model that a colleague submitted. They read the cover
note's claims, inspect the model's actual settings and matrices, and tick the
statements they can evidence. Marking is computed by :mod:`ma.audit`, which
also rebuilds the model with every defect repaired so the ICER impact is shown
rather than asserted.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from ma import audit
from ma.ui import page_header, section_title, tile_html

STATE_KEY = "audit_attempt_{key}"


def _matrix_frame(states, matrix, totals: bool = False) -> pd.DataFrame:
    names = [s.name for s in states]
    frame = pd.DataFrame(np.asarray(matrix, dtype=float), index=names, columns=names).round(3)
    frame.index.name = "From \\ To"
    if totals:
        frame["Row total"] = frame.sum(axis=1).round(3)
    return frame


def _settings_frame(case: audit.AuditCase) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "What the model actually does": [
                "Cycles run",
                "Cycle length (years)",
                "Horizon covered (years)",
                "Discount applied to costs",
                "Discount applied to outcomes",
                "Half-cycle correction",
                "Time basis of probabilities",
            ],
            "Submitted value": [
                f"{case.cycles}",
                f"{case.cycle_length:g}",
                f"{case.horizon_years:g}",
                f"{case.cost_discount:.1%}",
                f"{case.outcome_discount:.1%}",
                "Applied" if case.applies_half_cycle else "Not applied",
                "Annual rates" if case.rates_are_annual else "Per cycle",
            ],
        }
    )


def _render_submission(case: audit.AuditCase) -> None:
    section_title(1, "The submission",
                  "The cover note's claims are above. Everything below is what the model does — "
                  "your job is to find where the two disagree, and where the model is wrong "
                  "regardless of what it claims.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Drug arm — states**")
        st.dataframe(
            pd.DataFrame(
                [{"State": s.name, "Cost per cycle": f"{case.currency}{s.cost:,.0f}",
                  "Utility per year": f"{s.utility:.2f}", "Dead": "yes" if s.dead else ""}
                 for s in case.treated_states]
            ),
            hide_index=True,
        )
        st.markdown("**Drug arm — transition matrix**")
        st.dataframe(_matrix_frame(case.treated_states, case.treated))
    with right:
        st.markdown("**Comparator — states**")
        st.dataframe(
            pd.DataFrame(
                [{"State": s.name, "Cost per cycle": f"{case.currency}{s.cost:,.0f}",
                  "Utility per year": f"{s.utility:.2f}", "Dead": "yes" if s.dead else ""}
                 for s in case.control_states]
            ),
            hide_index=True,
        )
        st.markdown("**Comparator — transition matrix**")
        st.dataframe(_matrix_frame(case.control_states, case.control))

    st.markdown("**Model settings as run**")
    st.dataframe(_settings_frame(case), hide_index=True)
    st.caption(f"Start states — drug arm: {case.treated_start}; comparator: {case.control_start}. "
               f"Willingness-to-pay threshold: {case.currency}{case.threshold:,.0f} per QALY.")


def _render_audit(case: audit.AuditCase) -> None:
    section_title(2, "Your audit",
                  "Tick only the statements you can demonstrate from the model. Ticking something "
                  "you merely suspect costs you as much as missing a real defect.")
    key = STATE_KEY.format(key=case.key)
    ticks: list[str] = []
    columns = st.columns(2)
    for i, cand in enumerate(case.candidates):
        with columns[i % 2]:
            if st.checkbox(cand.text, key=f"tick_{case.key}_{cand.id}"):
                ticks.append(cand.id)

    left, right = st.columns([2, 1])
    with left:
        confidence = st.slider(
            "How confident are you that this audit is complete?", 1, 5, 3,
            key=f"conf_{case.key}",
            help="Calibration matters as much as detection: an audit you are sure of that misses "
                 "a material defect is more dangerous than one you know is thin.",
        )
    with right:
        st.write("")
        st.write("")
        if st.button("Submit audit", type="primary", key=f"submit_{case.key}"):
            st.session_state[key] = {"selected": tuple(ticks), "confidence": confidence}

    attempt = st.session_state.get(key)
    if not attempt:
        st.caption("Nothing submitted yet — the feedback and the ICER impact appear here.")
        return

    result = audit.score(case, attempt["selected"])
    _render_result(case, result, attempt["confidence"])


def _render_result(case: audit.AuditCase, result: audit.AuditResult, confidence: int) -> None:
    section_title(3, "How your audit scored",
                  "Marking is computed from the model itself, not from a fixed answer key.")
    columns = st.columns(4)
    tone = "positive" if result.score >= 70 else ("caution" if result.score >= 40 else "negative")
    columns[0].markdown(
        tile_html("Audit score", f"{result.score:.0f}/100",
                  f"F1 of {result.precision:.0%} precision, {result.recall:.0%} recall", tone),
        unsafe_allow_html=True)
    columns[1].markdown(
        tile_html("Defects found", f"{len(result.found)} of {result.defects}",
                  "material defects identified" if result.defects else "no defects in this pack"),
        unsafe_allow_html=True)
    columns[2].markdown(
        tile_html("False alarms", f"{len(result.false_alarms)}",
                  "statements you flagged that are not defects",
                  "negative" if result.false_alarms else "positive"),
        unsafe_allow_html=True)
    columns[3].markdown(
        tile_html("Your confidence", f"{confidence}/5",
                  "overconfident" if confidence >= 4 and result.score < 70
                  else ("well calibrated" if abs(confidence - result.score / 20) <= 1 else "cautious")),
        unsafe_allow_html=True)
    st.markdown(f"**{result.verdict}**")

    for cand in case.candidates:
        finding = result.findings[cand.check] if cand.check else None
        is_defect = bool(finding and finding.breached)
        picked = cand.id in set(result.found + result.false_alarms)
        if is_defect and picked:
            st.success(f"**Found — {cand.domain}.** {finding.evidence}\n\n**Fix:** {finding.fix}")
        elif is_defect:
            st.error(f"**Missed — {cand.domain}.** {finding.evidence}\n\n**Fix:** {finding.fix}")
        elif picked:
            st.warning(f"**False alarm.** {cand.note}")
        else:
            st.caption(f"Correctly cleared — {cand.note or 'not a defect in this model.'}")

    _render_impact(case)


def _render_impact(case: audit.AuditCase) -> None:
    impact = audit.impact(case)
    section_title(4, "What the defects did to the answer",
                  "The model rebuilt with every diagnosed defect repaired — same states, same data.")
    columns = st.columns(3)
    columns[0].markdown(
        tile_html("As submitted", f"{case.currency}{impact.icer_submitted:,.0f}" if np.isfinite(impact.icer_submitted) else "not estimable",
                  f"{case.currency}{impact.cost_submitted:,.0f} cost · {impact.qaly_submitted:.3f} QALYs"),
        unsafe_allow_html=True)
    columns[1].markdown(
        tile_html("After repair", f"{case.currency}{impact.icer_repaired:,.0f}",
                  f"{case.currency}{impact.cost_repaired:,.0f} cost · {impact.qaly_repaired:.3f} QALYs",
                  "positive" if impact.icer_repaired < case.threshold else "caution"),
        unsafe_allow_html=True)
    columns[2].markdown(
        tile_html("Decision after repair", impact.status_repaired,
                  f"at {case.currency}{case.threshold:,.0f} per QALY"),
        unsafe_allow_html=True)
    st.markdown(impact.note)

    treated, _ = audit.repair(case)
    with st.expander("The repaired model"):
        st.markdown(f"Horizon extended to **{impact.horizon_repaired:g} years**, every row "
                    "renormalised, dead states absorbing, both streams discounted at the same rate "
                    "and the half-cycle correction actually applied.")
        st.dataframe(_matrix_frame(treated.states, treated.transition, totals=True))
        st.caption("Row totals of 1.000 are the point: no probability mass is created or destroyed.")


def render() -> None:
    page_header(
        "Analyse · Model audit",
        "Find the defects before the payer does",
        "A colleague's model lands on your desk with a cover note. Some of what it claims is true, "
        "some is not, and some of it is wrong whether or not it claims otherwise. Audit it.",
        chip="Philips / AdViSHE · planted defects · ICER impact",
    )

    keys = [c.key for c in audit.CASES]
    labels = {c.key: c.title for c in audit.CASES}
    chosen = st.radio("Model pack", keys, format_func=lambda k: labels[k], horizontal=True,
                      key="audit_case")
    case = audit.case_by_key(chosen)

    st.markdown(f"**{case.setting}.** {case.brief}")
    st.markdown("**What the cover note claims**")
    st.markdown("\n".join(f"- {claim}" for claim in case.claims))

    _render_submission(case)
    _render_audit(case)

    with st.expander("The checklist a reviewer is actually working from"):
        for domain, prompt in audit.FRAMEWORK:
            st.markdown(f"**{domain}** — {prompt}")
        st.caption(audit.FRAMEWORK_SOURCE)
