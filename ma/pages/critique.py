"""Critique the Submission page."""
import streamlit as st

from ma import critique as cq
from ma.ui import page_header, pill_html, section_title, tile_html


def render():
    page_header("Practise · Critique the submission", "Find what the committee will find",
                "Read a company's evidence summary, flag the problems that matter, and avoid flagging what is fine. "
                "This is the core skill for HTA-body roles and for anticipating them in pharma.",
                chip="Payer / HTA interview skill")
    titles = [s["title"] for s in cq.SCENARIOS]
    title = st.selectbox("Submission", titles, key="cq_scen")
    sc = cq.SCENARIOS[titles.index(title)]
    left, right = st.columns([1.2, 1], gap="large")
    with left:
        with st.container(border=True):
            section_title("", "Company submission summary")
            st.markdown("\n".join(f"- {line}" for line in sc["summary"]))
    with right:
        section_title("", "Which of these are real problems?", "tick only the ones you would raise")
        flagged = [iid for iid, text, *_ in sc["issues"] if st.checkbox(text, key=f"cq_{sc['id']}_{iid}")]
        submitted = st.button("Check my critique", type="primary", key=f"cq_check_{sc['id']}")
    if submitted:
        st.session_state[f"cq_done_{sc['id']}"] = True
    if st.session_state.get(f"cq_done_{sc['id']}"):
        pts, max_pts, found, missed, false_alarms = cq.score(sc, flagged)
        st.divider()
        a, b, c = st.columns(3)
        a.markdown(tile_html("Score", f"{pts} / {max_pts}", "+3/+2/+1 by impact, −1 per decoy"), unsafe_allow_html=True)
        b.markdown(tile_html("Found", f"{len(found)} of {len(found) + len(missed)}", "real issues", tone="positive"),
                   unsafe_allow_html=True)
        c.markdown(tile_html("False alarms", len(false_alarms), "decoys flagged",
                             tone="negative" if false_alarms else None), unsafe_allow_html=True)
        for iid, text, real, impact, why in sc["issues"]:
            hit = iid in flagged
            if real:
                tag = pill_html(f"{impact} impact", "negative" if impact == "High" else "caution" if impact == "Medium"
                                else "neutral") + pill_html("Found" if hit else "Missed", "positive" if hit else "info")
            else:
                tag = pill_html("Not a flaw", "neutral") + (pill_html("False alarm", "negative") if hit else "")
            st.markdown(f"{tag}<br>**{text}**: {why}", unsafe_allow_html=True)
