"""Access KPI dashboard: read the numbers, then name the barrier behind the shift."""
import pandas as pd
import plotly.express as px
import streamlit as st

from ma import ai, kpi
from ma.pages import aicritique
from ma.ui import page_header, pill_html, section_title, tile_html


@st.cache_data(show_spinner=False)
def _cases():
    return kpi.cases()


def _labels(cases):
    return {c.id: f"{c.segment} — {c.headline}" for c in cases}


def _severity_tone(severity):
    return "negative" if severity == "high" else "caution"


def _evidence(case, diag):
    """The only facts the optional critique may use: the tiles plus their source."""
    rows = [{"label": t["label"], "value": t["value"], "source_title": case.source_title,
             "source_url": case.source_url, "last_verified": case.last_verified,
             "verified": case.verified == "yes"} for t in kpi.tiles(diag.months)]
    rows.append({"label": "Payer segment", "value": case.segment,
                 "source_title": case.source_title, "source_url": case.source_url,
                 "last_verified": case.last_verified, "verified": case.verified == "yes"})
    return ai.pack(rows)


def _rubric(case, assessment):
    return tuple(ai.RubricPoint(code=e.code, label=e.label, why=e.why,
                                met=e.label in assessment.covered) for e in case.elements)


def _show_result(case, assessment, diag):
    section_title("3", "How you did",
                  "Sixty points for the barrier and forty for the action — a diagnosis without a plan "
                  "is not the job.")
    st.markdown(pill_html(assessment.verdict, assessment.tone), unsafe_allow_html=True)
    tiles = st.columns(3)
    tiles[0].markdown(tile_html("Score", f"{assessment.score:.0f}/100", "60 barrier · 40 action"),
                      unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Barrier", "Correct" if assessment.correct else "Missed",
                                f"the signature ranked it #{diag.correct_rank}",
                                tone="positive" if assessment.correct else "negative"),
                      unsafe_allow_html=True)
    tiles[2].markdown(tile_html("Action elements", f"{len(assessment.covered)}/{len(case.elements)}",
                                "named in your answer",
                                tone="positive" if not assessment.missing else "caution"),
                      unsafe_allow_html=True)

    for finding in assessment.findings:
        st.markdown(f"{pill_html(finding.severity.upper() + ' PRIORITY', _severity_tone(finding.severity))}"
                    f" **{finding.title}**", unsafe_allow_html=True)
        st.caption(finding.message)
        st.markdown(f"→ {finding.fix}")

    with st.expander("The ranking the engine produced", expanded=True):
        st.dataframe(
            [{"Barrier": h.label, "Fit": f"{h.score:.2f}", "True cause": "yes" if h.code == case.cause_code else "",
              "Why": h.because} for h in diag.ranking],
            use_container_width=True, hide_index=True,
        )
        st.caption("Fit is the average agreement between the observed move and that barrier's signature, "
                   "across all seven metrics. A barrier that predicts a move the data does not show scores "
                   "nothing on that metric.")

    st.markdown("**What the numbers say**")
    st.markdown(case.evidence_note)
    st.markdown("**Model action**")
    st.markdown(f"> {case.model_action}")

    key = f"kpi_{case.id}"
    aicritique.panel(key=key, task=f"{case.question} {case.action_prompt}",
                     answer=st.session_state.get(f"kpi_action_{case.id}") or "",
                     rubric=_rubric(case, assessment), evidence=_evidence(case, diag),
                     audience="an access lead in a launch review", word_limit=90)

    st.download_button("Download this case as Markdown",
                       kpi.case_markdown(case, assessment)
                       + ai.artefact_footer(aicritique.stored(key)),
                       file_name=f"kpi-{case.id}.md", mime="text/markdown", key=f"kpi_md_{case.id}")
    st.caption(f"{case.source_title} · last checked {case.last_verified} · verified: {case.verified}")


def render(go_to=None):
    cases = _cases()
    labels = _labels(cases)
    page_header(
        "Practise · Access KPI dashboard",
        "Something moved — name the barrier",
        "Twelve months for one payer segment and something changed in month seven. Read the deltas, "
        "pick the barrier that explains them, and write the action you would take. This is the question "
        "an access lead gets asked in a launch review.",
        chip="New",
    )
    st.info("**Synthetic teaching data.** The series is generated in `ma/kpi.py` from a per-segment "
            "baseline and the cause's signature — there are no real payer or patient figures here. "
            "The exercise is the reasoning, not the numbers.")

    case_id = st.selectbox("Case", list(labels), format_func=labels.get, key="kpi_case")
    case = kpi.case_by_id(case_id)
    diag = kpi.diagnose(case)

    section_title("1", "The series",
                  "Months 1-6 are the baseline window; months 7-12 follow the change. "
                  "Every figure is a monthly value for this segment.")
    tiles = kpi.tiles(diag.months)
    for start in range(0, len(tiles), 3):
        cols = st.columns(3)
        for col, tile in zip(cols, tiles[start:start + 3]):
            col.markdown(tile_html(tile["label"], tile["value"], f"{tile['delta']} vs baseline",
                                   tone=tile["tone"]), unsafe_allow_html=True)

    frame = pd.DataFrame(kpi.indexed(diag.months)).melt(
        id_vars="Month", var_name="Metric", value_name="Index")
    fig = px.line(frame, x="Month", y="Index", color="Metric", markers=True)
    fig.add_hline(y=100, line_dash="dot", line_color="#94A3B8")
    fig.update_layout(height=380, margin=dict(l=8, r=8, t=8, b=8), legend_title_text="",
                      yaxis_title="Index (baseline = 100)", xaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("The monthly table"):
        st.dataframe(kpi.table_rows(diag.months), use_container_width=True, hide_index=True)

    section_title("2", "What explains the step?", case.question)
    choice = st.radio("Your read", case.option_codes, format_func=lambda code: case.option(code).label,
                      index=None, key=f"kpi_choice_{case.id}")
    action = st.text_area(case.action_prompt, height=130, key=f"kpi_action_{case.id}",
                          placeholder="Barrier · volume consequence · economics · the one thing you do next.")
    st.caption(f"{kpi.words(action)} / {kpi.MAX_ACTION_WORDS} words")

    results = st.session_state.setdefault("kpi_results", {})
    if st.button("Check my read", key=f"kpi_check_{case.id}", type="primary", disabled=choice is None):
        results[case.id] = kpi.assess(case, choice, action)
    if choice is None:
        st.caption("Pick a barrier first — the written action is scored on top of the pick.")

    assessment = results.get(case.id)
    if assessment is None:
        st.caption("The ranking and the model action appear once you commit to a read.")
        return
    _show_result(case, assessment, diag)
