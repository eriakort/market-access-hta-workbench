"""Interview Prep Hub: timed cases, rubric scoring, question bank, progress."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma import knowledge_test as kt
from ma import progress as prog
from ma.interview import CASES, LEVELS, PATHS, QUESTIONS, RUBRIC, RUBRIC_LEVELS, SENIOR_IDS, level_of
from ma.pages.common import countdown, get_progress
from ma.ui import page_header, pill_html, section_title, tile_html


def _matches(paths, chosen):
    return chosen == "All paths" or chosen in paths


def _level_ok(qid, level):
    return level == "All levels" or level_of(qid) == level


def _start_test(pool_ids, n, level, path, minutes):
    run = st.session_state.get("kt_run", 0) + 1
    st.session_state["kt_run"] = run
    st.session_state["kt"] = {"ids": kt.draw(pool_ids, n), "i": 0, "revealed": [], "covered": {}, "done": False,
                              "saved": False, "level": level, "path": path, "minutes": minutes, "run": run}


def _covered(state, qid, n_points):
    return [bool(st.session_state.get(f"kt_{state['run']}_{qid}_{j}", False)) for j in range(n_points)]


def _test_tab(progress, path):
    state = st.session_state.get("kt")
    by_id = {q[0]: q for q in QUESTIONS}
    if not state:
        st.markdown("A mock test drawn at random from the question bank. Answer each question, reveal the key "
                    "points, and tick the ones your answer covered. Your score is the share of key points covered.")
        c1, c2, c3 = st.columns(3)
        level = c1.radio("Level", LEVELS, index=2, horizontal=True, key="kt_level")
        pool = [q for q in QUESTIONS if _matches(q[2], path) and _level_ok(q[0], level)]
        cats = sorted({q[1] for q in pool})
        chosen = c2.multiselect("Categories", cats, default=cats, key="kt_cats")
        pool = [q for q in pool if q[1] in chosen]
        n = c3.select_slider("Questions", [5, 10, 15, 20], value=10, key="kt_n")
        minutes = c3.select_slider("Minutes per question (timer)", [0, 2, 3, 5], value=3, key="kt_min",
                                   help="0 hides the timer.")
        st.caption(f"{len(pool)} questions match · path: {path}")
        st.button("Start test", type="primary", key="kt_start", disabled=not pool,
                  on_click=_start_test, args=([q[0] for q in pool], n, level, path, minutes))
        return

    ids = state["ids"]
    if not state["done"]:
        i = state["i"]
        q = by_id[ids[i]]
        st.progress((i + 1) / len(ids), text=f"Question {i + 1} of {len(ids)}")
        with st.container(border=True):
            st.markdown(pill_html(q[1], "info") + pill_html(level_of(q[0]), "neutral"), unsafe_allow_html=True)
            st.subheader(q[3])
            if state["minutes"]:
                countdown(state["minutes"], key=f"kt{state['run']}_{i}")
            st.text_area("Your answer (say it aloud or type it)", key=f"kt_ans_{state['run']}_{q[0]}", height=140)
            if q[0] not in state["revealed"]:
                if st.button("Reveal key points", type="primary", key=f"kt_rev_{state['run']}_{i}"):
                    state["revealed"].append(q[0])
                    st.rerun()
            else:
                st.markdown("**Tick each point your answer covered**")
                for j, point in enumerate(q[4]):
                    st.checkbox(point, key=f"kt_{state['run']}_{q[0]}_{j}")
        c1, c2, _ = st.columns([1, 1, 3])
        last = i == len(ids) - 1
        if c1.button("Finish test" if last else "Next question", type="primary", key=f"kt_next_{state['run']}_{i}",
                     disabled=q[0] not in state["revealed"]):
            # keep the ticks: checkbox state is dropped once its widget stops rendering
            state["covered"][q[0]] = _covered(state, q[0], len(q[4]))
            if last:
                state["done"] = True
            else:
                state["i"] += 1
            st.rerun()
        if c2.button("Abandon test", key=f"kt_quit_{state['run']}"):
            st.session_state.pop("kt")
            st.rerun()
        return

    qs = [by_id[x] for x in ids]
    result = kt.score(qs, state["covered"])
    if not state["saved"]:
        kt.record(progress, result, state["level"], state["path"])
        state["saved"] = True
    solid = sum(1 for r in result["rows"] if r["share"] >= kt.PASS_MARK)
    weakest = min(result["by_category"], key=result["by_category"].get) if result["by_category"] else "–"
    a, b, c = st.columns(3)
    a.markdown(tile_html("Score", f"{result['overall']:.0%}", "of key points covered",
                         tone="positive" if result["overall"] >= kt.PASS_MARK else "caution"),
               unsafe_allow_html=True)
    b.markdown(tile_html("Solid answers", f"{solid} of {len(qs)}", f"≥{kt.PASS_MARK:.0%} of points covered"),
               unsafe_allow_html=True)
    c.markdown(tile_html("Weakest area", weakest,
                         f"{result['by_category'].get(weakest, 0):.0%} covered" if qs else ""),
               unsafe_allow_html=True)
    cats = sorted(result["by_category"], key=result["by_category"].get)
    fig = go.Figure(go.Bar(x=[result["by_category"][c] * 100 for c in cats], y=cats, orientation="h",
                           marker_color="#0F766E", text=[f"{result['by_category'][c]:.0%}" for c in cats],
                           textposition="outside"))
    fig.add_vline(x=kt.PASS_MARK * 100, line_dash="dot", line_color="#B91C1C")
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=60 + 44 * len(cats),
                      margin=dict(l=10, r=40, t=10, b=30), xaxis=dict(range=[0, 110], title="% of key points covered"))
    st.plotly_chart(fig, use_container_width=True)
    table = pd.DataFrame([{"Question": r["question"], "Category": r["category"],
                           "Covered": f"{r['covered']} / {r['points']}"} for r in result["rows"]])
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.caption(f"The {kt.PASS_MARK:.0%} benchmark is this app's practice target, not an interview standard. "
               "Results are saved in My progress.")
    c1, c2, _ = st.columns([1.4, 1, 2])
    if c1.button(f"Send {len(result['weak'])} weaker answers to review", key=f"kt_review_{state['run']}",
                 disabled=not result["weak"]):
        for qid in result["weak"]:
            prog.update_box(progress, qid, False)
        st.success("Added to the question bank's review box.")
    if c2.button("Start a new test", type="primary", key=f"kt_new_{state['run']}"):
        st.session_state.pop("kt")
        st.rerun()


def render(go_to, module_labels):
    page_header("Learn · Interview prep", "Rehearse the interview, not just the content",
                "Timed cases with model-answer outlines and a scoring rubric, a question bank that brings back what you "
                "miss, and progress you can download and reload.",
                chip=f"{len(CASES)} cases · {len(QUESTIONS)} questions ({len(SENIOR_IDS)} senior)")
    progress = get_progress()
    path = st.radio("Career path", PATHS, horizontal=True, key="iv_path")
    tab_cases, tab_bank, tab_test, tab_prog = st.tabs(["Case practice", "Question bank", "Test your knowledge",
                                                       "My progress"])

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
        f1, f2 = st.columns([1, 2])
        level = f1.radio("Level", LEVELS, horizontal=True, key="iv_level")
        qs = [q for q in QUESTIONS if _matches(q[2], path) and _level_ok(q[0], level)]
        cats = sorted({q[1] for q in qs})
        cat = f2.selectbox("Category", ["All"] + cats, key="iv_cat")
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
                st.markdown(pill_html(q[1], "info") + pill_html(level_of(q[0]), "neutral"), unsafe_allow_html=True)
                st.subheader(q[3])
                st.text_area("Say or type your answer first", key=f"iv_ans_{qid}", height=100)
                with st.expander("Model answer"):
                    st.markdown("\n".join(f"- {b}" for b in q[4]))
                c1, c2, _ = st.columns([1, 1, 3])
                c1.button("I knew it", type="primary", key=f"iv_knew_{qid}",
                          on_click=prog.update_box, args=(progress, qid, True))
                c2.button("Review again", key=f"iv_again_{qid}",
                          on_click=prog.update_box, args=(progress, qid, False))

    with tab_test:
        _test_tab(progress, path)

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
        tests = progress.get("tests", [])
        if tests:
            section_title("", "Knowledge tests")
            st.dataframe(pd.DataFrame([{"Date": t["at"][:10], "Level": t["level"], "Path": t["path"],
                                        "Questions": t["questions"], "Score": f"{t['score']:.0%}"}
                                       for t in reversed(tests)]), hide_index=True, use_container_width=True)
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
