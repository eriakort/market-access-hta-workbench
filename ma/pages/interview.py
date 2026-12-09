"""Interview Prep Hub: timed cases, rubric scoring, question bank, progress."""
import pandas as pd
import streamlit as st

from ma import progress as prog
from ma.interview import CASES, PATHS, QUESTIONS, RUBRIC, RUBRIC_LEVELS
from ma.pages.common import countdown, get_progress
from ma.ui import page_header, pill_html, section_title, tile_html


def _matches(paths, chosen):
    return chosen == "All paths" or chosen in paths


def render(go_to, module_labels):
    page_header("Learn · Interview prep", "Rehearse the interview, not just the content",
                "Timed cases with model-answer outlines and a scoring rubric, a question bank that brings back what you "
                "miss, and progress you can download and reload.",
                chip=f"{len(CASES)} cases · {len(QUESTIONS)} questions")
    progress = get_progress()
    path = st.radio("Career path", PATHS, horizontal=True, key="iv_path")
    tab_cases, tab_bank, tab_prog = st.tabs(["Case practice", "Question bank", "My progress"])

    with tab_cases:
        cases = [c for c in CASES if _matches(c["paths"], path)]
        titles = [c["title"] for c in cases]
        title = st.selectbox("Case", titles, key="iv_case")
        case = cases[titles.index(title)]
        left, right = st.columns([1.6, 1], gap="large")
        with left:
            with st.container(border=True):
                st.markdown("".join(pill_html(p, "info") for p in case["paths"]) +
                            pill_html(f"{case['prep']} min prep · {case['present']} min present", "neutral"),
                            unsafe_allow_html=True)
                st.subheader(case["title"])
                st.markdown(case["brief"])
                st.markdown("**Data provided**")
                st.markdown("\n".join(f"- {d}" for d in case["data"]))
                st.markdown("**Tools in this app**")
                bcols = st.columns(len(case["modules"]))
                for col, key in zip(bcols, case["modules"]):
                    col.button(f"{module_labels[key]} →", key=f"iv_go_{case['id']}_{key}",
                               on_click=go_to, args=(key,))
        with right:
            section_title("", "Preparation timer")
            countdown(case["prep"], key=case["id"])
            notes = st.text_area("Your answer notes", height=180, key=f"iv_notes_{case['id']}",
                                 placeholder="Framework, key numbers, recommendation…")

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
        reveal = st.toggle("Show the model-answer outline", key=f"iv_reveal_{case['id']}")
        if reveal:
            with st.container(border=True):
                st.markdown("**A strong answer would…**")
                st.markdown("\n".join(f"{i}. {step}" for i, step in enumerate(case["outline"], 1)))
                st.markdown("**Common pitfalls**")
                st.markdown("\n".join(f"- {p}" for p in case["pitfalls"]))

        section_title("", "Score yourself", "1 = missing · 4 = strong")
        scols = st.columns(len(RUBRIC))
        scores = {}
        for col, (key, label, help_text) in zip(scols, RUBRIC):
            scores[key] = col.select_slider(label, options=list(RUBRIC_LEVELS), value=2,
                                            format_func=RUBRIC_LEVELS.get, help=help_text,
                                            key=f"iv_score_{case['id']}_{key}")
        if st.button("Save this attempt", type="primary", key=f"iv_save_{case['id']}"):
            prog.record_case(progress, case["id"], scores, notes)
            st.success("Saved to your progress. Download it from the My progress tab to keep it.")
        attempts = progress["cases"].get(case["id"], [])
        if attempts:
            st.caption(f"{len(attempts)} attempt(s) · last average {prog.case_average(attempts[-1]):.1f} / 4")

    with tab_bank:
        qs = [q for q in QUESTIONS if _matches(q[2], path)]
        cats = sorted({q[1] for q in qs})
        cat = st.radio("Category", ["All"] + cats, horizontal=True, key="iv_cat")
        qs = [q for q in qs if cat == "All" or q[1] == cat]
        ids = [q[0] for q in qs]
        boxes = [progress["questions"].get(q, 1) for q in ids]
        b1, b2, b3 = st.columns(3)
        b1.markdown(tile_html("To review", boxes.count(1), "box 1 · comes back first", tone="caution"),
                    unsafe_allow_html=True)
        b2.markdown(tile_html("Getting there", boxes.count(2), "box 2"), unsafe_allow_html=True)
        b3.markdown(tile_html("Known", boxes.count(3), "box 3", tone="positive"), unsafe_allow_html=True)
        qid = prog.next_question(progress, ids)
        if qid:
            q = next(x for x in qs if x[0] == qid)
            with st.container(border=True):
                st.markdown(pill_html(q[1], "info"), unsafe_allow_html=True)
                st.subheader(q[3])
                st.text_area("Say or type your answer first", key=f"iv_ans_{qid}", height=100)
                with st.expander("Model answer"):
                    st.markdown("\n".join(f"- {b}" for b in q[4]))
                c1, c2, _ = st.columns([1, 1, 3])
                c1.button("I knew it", type="primary", key=f"iv_knew_{qid}",
                          on_click=prog.update_box, args=(progress, qid, True))
                c2.button("Review again", key=f"iv_again_{qid}",
                          on_click=prog.update_box, args=(progress, qid, False))

    with tab_prog:
        rows = []
        for c in CASES:
            att = progress["cases"].get(c["id"], [])
            rows.append({"Case": c["title"], "Attempts": len(att),
                         "Last average (of 4)": round(prog.case_average(att[-1]), 1) if att else None})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        known = sum(1 for v in progress["questions"].values() if v == prog.MAX_BOX)
        st.caption(f"Question bank: {known} of {len(QUESTIONS)} known · Policy radar: "
                   f"{sum(progress['quiz'].values())} of {len(progress['quiz'])} answered correctly")
        d1, d2 = st.columns(2)
        d1.download_button("Download my progress (JSON)", prog.to_json(progress),
                           file_name="workbench-progress.json", mime="application/json")
        up = d2.file_uploader("Load a progress file", type=["json"], key="iv_upload")
        if up is not None and st.session_state.get("iv_loaded") != up.name + str(up.size):
            try:
                st.session_state["progress"] = prog.from_json(up.getvalue().decode("utf-8"))
                st.session_state["iv_loaded"] = up.name + str(up.size)
                st.success("Progress loaded.")
            except (ValueError, UnicodeDecodeError) as e:
                st.error(f"Could not load that file: {e}")
