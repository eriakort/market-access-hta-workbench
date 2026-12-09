"""Capability map: what you have practised, and what to practise next."""
import pandas as pd
import streamlit as st

from ma import data
from ma.pages.common import get_progress
from ma.ui import page_header, pill_html, section_title, tile_html


def _go(key: str) -> None:
    """Button callback: runs before the nav radio is rebuilt, so it is safe."""
    st.session_state["nav"] = key


def _evidence(progress: dict) -> str:
    cases = sum(len(v) for v in progress["cases"].values())
    quiz = sum(1 for v in progress["quiz"].values() if v)
    boxes = len(progress["questions"])
    return f"{cases} case attempts · {quiz} quiz answers · {boxes} questions reviewed"


def render():
    page_header(
        "Practise · Capability map", "What you can do, and what to practise next",
        "Every competency an HEOR hire is expected to demonstrate, mapped to the module that builds it. "
        "Open a module and it counts as practised; case scores and quiz answers add evidence.", chip="Gap analysis")

    competencies = data.competencies()
    labels = st.session_state.get("module_labels", {})
    visited = st.session_state.get("visited", set())
    progress = get_progress()

    competencies = competencies.copy()
    competencies["practised"] = competencies["module_key"].isin(visited)
    practised = int(competencies["practised"].sum())
    total = len(competencies)
    pct = practised / total if total else 0.0

    section_title(1, "Where you stand", "Opening a module counts as exposure, not mastery. Read it that way.")
    t1, t2, t3 = st.columns(3)
    t1.markdown(tile_html("Competencies practised", f"{practised} / {total}", "in this session"),
                unsafe_allow_html=True)
    t2.markdown(tile_html("Coverage", f"{pct * 100:,.0f}%", "of the mapped competency set"),
                unsafe_allow_html=True)
    tone = "positive" if pct >= 0.7 else ("caution" if pct >= 0.4 else "negative")
    t3.markdown(tile_html("Practice evidence", _evidence(progress), "from saved progress", tone=tone),
                unsafe_allow_html=True)

    section_title(2, "By domain", "A thin domain is the fastest place to gain interview credibility.")
    rows = []
    for domain, group in competencies.groupby("domain", sort=False):
        rows.append({"Domain": domain, "Competencies": len(group),
                     "Practised": int(group["practised"].sum()),
                     "Coverage (%)": round(100 * group["practised"].mean())})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    section_title(3, "The full map", "Status is per session: your progress file carries the rest.")
    view = competencies[["domain", "competency", "module_key", "why_it_matters", "practised"]].copy()
    view["status"] = view["practised"].map({True: "Practised", False: "Not yet"})
    view["module"] = view["module_key"].map(lambda k: labels.get(k, k))
    st.dataframe(view[["domain", "competency", "module", "status", "why_it_matters"]],
                 hide_index=True, use_container_width=True)

    section_title(4, "Practise next", "Three gaps, chosen in the order that builds on what you know.")
    gaps = competencies[~competencies["practised"]]
    if gaps.empty:
        st.markdown(pill_html("Every mapped competency has been opened. Re-run the cases and the "
                              "question bank to keep them sharp.", "positive"), unsafe_allow_html=True)
        return
    for row in gaps.head(3).itertuples():
        c1, c2 = st.columns([3, 1])
        c1.markdown(f"**{row.competency}**  \n*{row.domain}* — {row.why_it_matters}")
        c2.button(f"Open {labels.get(row.module_key, row.module_key)}", key=f"dash_go_{row.module_key}",
                  on_click=_go, args=(row.module_key,), use_container_width=True)

    with st.expander("How to use this map honestly"):
        st.markdown(
            "Coverage measures exposure, not skill. The signal that you can actually do this work is a "
            "**saved case attempt with a rubric score**, a **negotiation you closed above the midpoint**, "
            "or a **dossier draft you would be willing to send**.\n\n"
            "A useful routine: pick one gap, read the module, then immediately attempt the matching "
            "mission or negotiation. Retrieval right after study is what makes the knowledge stick.")
