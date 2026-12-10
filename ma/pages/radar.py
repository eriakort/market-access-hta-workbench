"""Policy Radar: sourced, dated quiz on current market access policy."""
import streamlit as st

from ma import quiz, data, policy_quality
from ma.pages.common import get_progress
from ma.ui import page_header, pill_html, tile_html


def render():
    bank = quiz.load_quiz()
    page_header("Learn · Policy radar", "Know the rules interviewers ask about",
                "Short questions on current pricing and HTA policy. Every answer links to its source and the date it "
                "was checked. Source authority and freshness are screened separately from factual verification.",
                chip=f"{len(bank)} questions")
    progress = get_progress()
    topics = sorted(bank["topic"].unique())
    chosen = st.multiselect("Topics", topics, default=topics, key="qz_topics")
    sub = bank[bank["topic"].isin(chosen)].reset_index(drop=True)
    results = {k: v for k, v in progress["quiz"].items() if k in set(sub["id"])}
    correct, answered, pct = quiz.score(results)
    t1, t2, t3 = st.columns(3)
    t1.markdown(tile_html("Answered", f"{answered} / {len(sub)}"), unsafe_allow_html=True)
    t2.markdown(tile_html("Correct", correct, tone="positive" if correct else None), unsafe_allow_html=True)
    t3.markdown(tile_html("Score", f"{pct:.0f}%"), unsafe_allow_html=True)

    queue = policy_quality.audit_policy_sources(
        data.frame("hta_markets.csv"), data.frame("thresholds.csv"),
        data.frame("jca_facts.csv"), bank,
    )
    summary = policy_quality.review_summary(queue)
    q1, q2, q3, q4, q5 = st.columns(5)
    q1.metric("Policy records screened", summary["records"])
    q2.metric("Primary-source links", summary["primary"])
    q3.metric("Secondary-source links", summary["secondary"])
    q4.metric("Needs review", summary["unverified"])
    q5.metric("Stale records", summary["stale"])
    with st.expander("Policy source-quality review queue", expanded=False):
        st.caption(
            "A primary-source URL is not proof that every statement in a row is supported. "
            "Secondary sources need corroboration; stale, missing and unclassified provenance needs review. "
            "Threshold classifications distinguish official ranges, informal references, teaching proxies "
            "and markets without a fixed numeric threshold. This screen never labels a claim factually verified."
        )
        columns = ["record_type", "record", "classification", "source_title", "source_tier",
                   "last_verified", "age_days", "review_status", "claim"]
        view = queue[columns].copy()
        st.dataframe(view, hide_index=True, use_container_width=True)
        for _, row in queue[queue["review_status"] != "Primary source listed — verify claim scope"].iterrows():
            if row["source_url"]:
                st.markdown(f"- **{row['record_type']} · {row['record']}** — "
                            f"[Open cited source]({row['source_url']}) · {row['review_status']}")
    if sub.empty:
        st.info("Pick at least one topic.")
        return
    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    mode = st.radio("Mode", ["Quiz", "Flashcards"], horizontal=True, key="qz_mode")

    if mode == "Quiz":
        idx = st.session_state.get("qz_idx", 0) % len(sub)
        row = sub.iloc[idx]
        with st.container(border=True):
            st.markdown(pill_html(row["topic"], "info") + pill_html(f"Question {idx + 1} of {len(sub)}", "neutral"),
                        unsafe_allow_html=True)
            st.subheader(row["question"])
            answer = st.radio("Your answer", quiz.options_for(row), index=None, key=f"qz_ans_{row['id']}")
            c1, c2, _ = st.columns([1, 1, 3])
            if c1.button("Check", type="primary", key=f"qz_check_{row['id']}", disabled=answer is None):
                ok = quiz.is_correct(row, answer)
                progress["quiz"][row["id"]] = ok
                st.session_state[f"qz_fb_{row['id']}"] = ok
            if c2.button("Next question →", key=f"qz_next_{row['id']}"):
                st.session_state["qz_idx"] = idx + 1
                st.rerun()
            fb = st.session_state.get(f"qz_fb_{row['id']}")
            if fb is not None:
                (st.success if fb else st.error)(("Correct. " if fb else f"Not quite: the answer is {row['correct']}. ")
                                                 + row["explanation"])
                st.caption(f"Source: [{row['source_title']}]({row['source_url']}) · checked {row['last_verified']}")
    else:
        for _, row in sub.iterrows():
            with st.expander(row["question"]):
                st.markdown(f"**{row['correct']}**. {row['explanation']}")
                st.caption(f"Source: [{row['source_title']}]({row['source_url']}) · checked {row['last_verified']}")
