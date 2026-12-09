"""Submission writing mode: draft the three-part answer each HTA body decides on."""
import pandas as pd
import streamlit as st

from ma import ai, submission
from ma.pages import aicritique
from ma.ui import page_header, pill_html, section_title, tile_html

STATE = "submission_drafts"


def _drafts() -> dict:
    return st.session_state.setdefault(STATE, {})


def _key(market: submission.Market, part_key: str) -> str:
    return f"sub_{market.key}_{part_key}"


def _element_checklist(part: submission.Part, scored: submission.PartScore) -> None:
    """Show what the reviewer looks for, ticked where the draft contains it."""
    pills = []
    for element in part.elements:
        met = element.label in scored.covered
        tone = "positive" if met else "negative"
        mark = "Met" if met else "Missing"
        pills.append(pill_html(f"{mark} · {element.label}", tone))
    st.markdown(" ".join(pills), unsafe_allow_html=True)
    for element in part.elements:
        if element.label in scored.missing:
            st.caption(f"**Why it matters:** {element.why}")


def _part_block(market: submission.Market, part: submission.Part, scored: submission.PartScore) -> None:
    st.markdown(f"**{part.prompt}**")
    key = _key(market, part.key)
    st.text_area(
        f"{part.title} — target {part.word_budget} words",
        key=key,
        height=150,
        placeholder=part.prompt,
        label_visibility="collapsed",
    )
    words = len((st.session_state.get(key) or "").split())
    tone = "negative" if words > part.word_budget else ("caution" if words == 0 else "positive")
    st.markdown(
        " ".join([
            pill_html(f"{words} words", tone),
            pill_html(f"{scored.score:.0f}/100", "positive" if scored.score >= 85 else "caution"),
            pill_html(f"{len(scored.covered)}/{len(part.elements)} elements", "neutral"),
        ]),
        unsafe_allow_html=True,
    )
    _element_checklist(part, scored)


def _ai_evidence(market: submission.Market) -> ai.EvidencePack:
    """The sourced rows a critique may use: this market's rules and its source."""
    return ai.pack([
        {"label": "Market", "value": market.market},
        {"label": "Body and framework", "value": f"{market.body} — {market.framework}"},
        {"label": "Decision rule", "value": market.decision},
        {"label": "What differs from other markets", "value": market.difference},
        {"label": "Source", "value": market.source_title, "source_url": market.source_url,
         "last_verified": market.last_verified},
    ])


def _ai_rubric(part: submission.Part, scored: submission.PartScore) -> tuple[ai.RubricPoint, ...]:
    return tuple(ai.RubricPoint(code=e.code, label=e.label, why=e.why, met=e.label in scored.covered)
                 for e in part.elements)


def render() -> None:
    page_header(
        "Analyse",
        "Submission writing",
        "The same three questions in every market — what you claim, what proves it, what you want — "
        "answered under seven different rule sets. Draft the answer and see what the body will notice.",
        chip="P1.4",
    )

    markets = submission.markets()
    labels = [f"{m.body} — {m.market}" for m in markets]
    choice = st.radio("Market", labels, horizontal=False, key="sub_market", label_visibility="collapsed")
    market = markets[labels.index(choice)]

    st.caption(f"**{market.body}** · {market.framework} · decision: {market.decision}")

    drafts = _drafts()
    scores = {part.key: (st.session_state.get(_key(market, part.key)) or "") for part in market.parts}
    assessment = submission.assess(market, scores)

    tiles = st.columns(4)
    with tiles[0]:
        st.markdown(tile_html("Your score", f"{assessment.score:.0f}/100", assessment.verdict,
                              tone=assessment.tone), unsafe_allow_html=True)
    with tiles[1]:
        st.markdown(tile_html("Elements met", f"{assessment.covered}/{assessment.required}",
                              "what the body looks for", tone="neutral"), unsafe_allow_html=True)
    with tiles[2]:
        st.markdown(tile_html("Weakest part", assessment.weakest, "fix this first", tone="caution"),
                    unsafe_allow_html=True)
    with tiles[3]:
        st.markdown(tile_html("Model answer", "100/100", "the same facts, written for this body",
                              tone="positive"), unsafe_allow_html=True)

    section_title("1", "Write the three parts", "One text box per decision the body makes.")
    for part in market.parts:
        with st.container(border=True):
            _part_block(market, part, assessment.part(part.key))

    def _fill(market, drafts):
        for key, text in drafts.items():
            st.session_state[_key(market, key)] = text

    def _clear(market):
        for part in market.parts:
            st.session_state[_key(market, part.key)] = ""

    actions = st.columns([1, 1, 2])
    with actions[0]:
        st.button("Load the model answer", use_container_width=True, key=f"sub_load_{market.key}",
                  on_click=_fill, args=(market, market.model_drafts()))
    with actions[1]:
        st.button("Clear", use_container_width=True, key=f"sub_clear_{market.key}",
                  on_click=_clear, args=(market,))

    section_title("2", "What the reviewer will say", "Ordered by how much it costs you.")
    if not assessment.findings:
        st.success("Nothing outstanding against this body's rules. Check the language, then submit.")
    for finding in assessment.findings:
        tone = {"high": "negative", "medium": "caution", "low": "neutral"}[finding.severity]
        st.markdown(
            f"{pill_html(finding.severity.upper(), tone)} **{finding.title}**  \n"
            f"{finding.message}  \n_Fix:_ {finding.fix}",
            unsafe_allow_html=True,
        )

    section_title("3", "Optional AI critique", "A second reader, governed — or nothing at all when no provider is configured.")
    part_titles = {part.key: part.title for part in market.parts}
    part_key = st.selectbox("Part to critique", list(part_titles), format_func=part_titles.get,
                            key=f"sub_ai_part_{market.key}")
    part = market.part(part_key)
    aicritique.panel(
        key=f"sub_{market.key}_{part.key}",
        task=part.prompt,
        answer=st.session_state.get(_key(market, part.key)) or "",
        rubric=_ai_rubric(part, assessment.part(part.key)),
        evidence=_ai_evidence(market),
        audience=f"{market.body} reviewers",
        word_limit=max(part.word_budget, 60),
    )

    section_title("4", "The model answer", "Same product, same data — written for this body.")
    model = submission.assess(market, market.model_drafts())
    st.caption(f"Model answer scores {model.score:.0f}/100 against {market.body}.")
    for part in market.parts:
        st.markdown(f"**{part.title}.** {market.model[part.key]}")
    st.caption(f"Source: {market.source_title} — {market.source_url} (verified {market.last_verified}).")

    section_title("5", "What changes between markets", "The lesson that survives the exam.")
    st.dataframe(pd.DataFrame(submission.differences()), hide_index=True, use_container_width=True)
    st.caption(
        "The product does not change. The comparator, the outcome that decides, the threshold and the ask all do — "
        "and an answer carried across a border without rewriting it reads as one the author did not understand."
    )
