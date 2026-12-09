"""Competency map: rate yourself against the framework, then work the plan it generates."""
import streamlit as st

from ma.competencies import (
    MAX_CARDS,
    RATING_LABELS,
    REVIEW_MODULE,
    build_plan,
    diagnose,
    group_by_domain,
    load,
    numeric_cards,
    plan_markdown,
    review_queue,
)
from ma.progress import empty_progress, record_competency
from ma.ui import page_header, pill_html, section_title, tile_html


@st.cache_data(show_spinner=False)
def _statements():
    return load()


def _name(labels, key):
    if key == REVIEW_MODULE:
        return "Numbers review"
    return labels.get(key, key)


def render(go_to=None):
    rows = _statements()
    labels = st.session_state.get("module_labels", {})
    page_header(
        "Practise · Competency self-assessment",
        "Rate yourself against the job, then work the plan",
        "Six domains and twenty-one statements, each mapped to the module that trains it. "
        "Rate yourself honestly: the diagnosis and the four-week plan are generated from your "
        "ratings, and an unrated statement counts as a gap.",
        chip="New",
    )
    progress = st.session_state.setdefault("progress", empty_progress())

    section_title("1", "Rate yourself",
                  "1 Aware · 2 Can explain · 3 Can do · 4 Can defend. Leave blank if you have not tried it.")
    ratings = {}
    saved = progress.get("competencies", {})
    for domain, group in group_by_domain(rows):
        with st.expander(f"{domain} · {len(group)} statement{'s' if len(group) > 1 else ''}"):
            for s in group:
                key = f"comp_{s.id}"
                # Streamlit drops widget state when you leave the page, so restore the saved
                # rating (also after loading a progress file) before drawing the widget.
                if key not in st.session_state and s.id in saved:
                    st.session_state[key] = saved[s.id]
                    value = st.radio(s.text, list(RATING_LABELS), format_func=RATING_LABELS.get,
                                     horizontal=True, key=key, help=s.why)
                else:
                    value = st.radio(s.text, list(RATING_LABELS), format_func=RATING_LABELS.get,
                                     index=None, horizontal=True, key=key, help=s.why)
                if value:
                    ratings[s.id] = value
    record_competency(progress, ratings)

    diag = diagnose(rows, ratings)
    plan = build_plan(rows, ratings)
    cards = numeric_cards()
    queue = review_queue(cards, progress, limit=MAX_CARDS)
    weakest = diag.weak_domains[0]

    section_title("2", "Where you stand",
                  "Weighted by how central the app judges each capability to access roles "
                  "(weights 1–3, set in data/competencies.csv), not by how easy it is to fix.")
    tiles = st.columns(4)
    tiles[0].markdown(tile_html("Readiness", f"{diag.score}/100",
                                f"{diag.band} · {diag.rated_count} of {diag.total} rated"), unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Weakest domain", weakest.domain, f"{weakest.score}/100",
                                tone="caution"), unsafe_allow_html=True)
    tiles[2].markdown(tile_html("Gaps to close", str(len(diag.weak)),
                                "at 2 or below, or unrated"), unsafe_allow_html=True)
    tiles[3].markdown(tile_html("Your plan", f"{len(plan.blocks)} blocks",
                                f"{plan.minutes} minutes over {plan.weeks} weeks"), unsafe_allow_html=True)

    section_title("3", "By domain", "Domain scores are weighted; a 0 means nothing rated in that domain.")
    st.dataframe(
        [{"Domain": d.domain, "Score": f"{d.score}/100", "Rated": f"{d.rated}/{d.total}",
          "Mean": d.mean, "Band": d.band, "Weighted gap": d.missing} for d in diag.by_domain],
        use_container_width=True, hide_index=True,
    )

    if diag.weak:
        section_title("4", "Fix these first",
                      "Ordered by weight, so the highest-value gap is at the top — that is where an interviewer starts.")
        for s in diag.weak[:6]:
            st.markdown(f"{pill_html(s.domain, 'info')} &nbsp;{s.text}", unsafe_allow_html=True)
            st.caption(f"{s.why} · trained in {_name(labels, s.module)}")
            if go_to:
                st.button(f"Open {_name(labels, s.module)}", key=f"comp_go_{s.id}",
                          on_click=go_to, args=(s.module,))
    else:
        st.markdown(pill_html("Nothing at 2 or below — the plan below becomes maintenance", "positive"),
                    unsafe_allow_html=True)

    section_title("5", "Your four-week plan",
                  "Fifteen-minute blocks, modules interleaved so nothing gets rehearsed in isolation, "
                  "and every fourth block is retrieval rather than new input.")
    for week in range(1, plan.weeks + 1):
        week_blocks = [b for b in plan.blocks if b.week == week]
        if not week_blocks:
            continue
        with st.expander(f"Week {week} · {len(week_blocks)} blocks · {len(week_blocks) * 15} minutes",
                         expanded=week == 1):
            st.dataframe(
                [{"Day": b.weekday, "Module": _name(labels, b.module), "Focus": b.title,
                  "Kind": "Retrieval" if b.kind == "review" else "New input", "Min": b.minutes}
                 for b in week_blocks],
                use_container_width=True, hide_index=True,
            )

    section_title("6", "Numbers review queue",
                  "Thresholds decay fastest and they are what an interview asks you to quote. "
                  "Cards are ordered by the same Leitner boxes as the interview question bank; each keeps its "
                  "caveat, because several ranges are benchmarks or proxies, not official thresholds.")
    st.caption(f"{len(cards)} numeric facts in the queue · the lowest boxes come back first")
    for card in queue[:6]:
        with st.expander(card["prompt"]):
            st.markdown(f"**{card['answer']}**")

    st.download_button("Download the plan as Markdown", plan_markdown(plan, diag, labels),
                       file_name="competency-plan.md", mime="text/markdown", key="comp_md")
    st.caption("The statements and the six domains are this workbench's own, informed by the ISPOR HEOR "
               "Competencies Framework (41 competencies in 13 domains); they are not ISPOR's wording.")
