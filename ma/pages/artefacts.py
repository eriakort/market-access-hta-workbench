"""Assemble a payer-ready dossier: the artefact a market access team is judged on."""
import pandas as pd
import streamlit as st

from ma import data
from ma.ui import page_header, pill_html, section_title, tile_html

STATE = "dossier_notes"


def _notes() -> dict:
    return st.session_state.setdefault(STATE, {})


def _dossier_markdown(ctx: dict, sections: pd.DataFrame, notes: dict) -> str:
    head = [
        f"# Global value dossier — {ctx['product']}",
        "",
        f"**Indication:** {ctx['indication']}",
        f"**Comparator:** {ctx['comparator']}",
        f"**Annual net price:** £{ctx['price']:,.0f}",
        f"**Base-case ICER:** £{ctx['icer']:,.0f} per QALY",
        f"**Requested position:** {ctx['position']}",
        f"**Version:** {'pre-approval information exchange (PIE)' if ctx['pie'] else 'approved product'}",
        "",
    ]
    if ctx["pie"]:
        head += [
            "> **PIE version.** Contains pre-approval information to help payer planning. "
            "Every statement must be non-promotional and fair-balanced: no comparative claims "
            "beyond what has been published, and no promotion of an unapproved use.",
            "",
        ]
    body = []
    for row in sections.itertuples():
        note = notes.get(row.section, {})
        body += [
            f"## {row.section}",
            f"*{row.domain}*",
            "",
            f"- **Status:** {'drafted' if note.get('drafted') else 'not drafted'}",
            f"- **Required elements:** {row.required_elements}",
            f"- **Reviewer will ask:** {row.reviewer_question}",
        ]
        if note.get("text"):
            body += ["", f"> {note['text']}"]
        body.append("")
    body += [
        "---",
        f"Section list and reviewer questions follow {sections.iloc[0]['source_title']} "
        f"({sections.iloc[0]['source_url']}), checked {sections.iloc[0]['last_verified']}.",
    ]
    return "\n".join(head + body)


def render():
    page_header(
        "Practise · Artefacts", "Build the dossier a payer committee actually reads",
        "A global value dossier is the artefact market access teams are hired to produce. Work through "
        "the AMCP Format sections, answer the reviewer's question in each, and export a draft.", chip="AMCP Format")

    sections = data.dossier_sections()
    notes = _notes()

    section_title(1, "Product context", "These values fill the dossier header and keep the sections honest.")
    c1, c2, c3 = st.columns(3)
    product = c1.text_input("Product", "Tirzepatide", key="dos_product")
    indication = c2.text_input("Indication", "Chronic weight management, adults with obesity", key="dos_indication")
    comparator = c3.text_input("Main comparator", "Semaglutide 2.4 mg", key="dos_comparator")
    c4, c5, c6 = st.columns(3)
    price = c4.number_input("Annual net price (£)", 0.0, 500_000.0, 6_500.0, step=250.0, key="dos_price")
    icer = c5.number_input("Base-case ICER (£/QALY)", 0.0, 1_000_000.0, 28_000.0, step=1_000.0, key="dos_icer")
    position = c6.selectbox("Requested position", ["Tier 2 with prior authorisation", "Tier 3 with step therapy",
                                                   "Preferred brand, no PA", "Covered with quantity limit"],
                            key="dos_position")
    pie = st.checkbox("Pre-approval information exchange (PIE) version", key="dos_pie",
                      help="Use before approval, when the product cannot be promoted yet.")

    section_title(2, "Draft the sections", "Tick a section only when the required elements are genuinely covered.")
    drafted = 0
    by_domain: dict[str, list[int]] = {}
    for i, row in enumerate(sections.itertuples()):
        key_done, key_text = f"dos_done_{i}", f"dos_txt_{i}"
        stored = notes.get(row.section, {})
        with st.expander(f"{'✅' if stored.get('drafted') else '▢'}  {row.section} — {row.domain}"):
            st.caption(f"**Required elements:** {row.required_elements}")
            st.caption(f"**Reviewer will ask:** {row.reviewer_question}")
            done = st.checkbox("Drafted and defensible", value=bool(stored.get("drafted")), key=key_done)
            text = st.text_area("Your content", value=stored.get("text", ""), key=key_text, height=110,
                                placeholder="Write the argument you would submit, in two or three sentences.")
            notes[row.section] = {"drafted": done, "text": text}
        drafted += int(done)
        by_domain.setdefault(row.domain, [0, 0])
        by_domain[row.domain][0] += int(done)
        by_domain[row.domain][1] += 1

    total = len(sections)
    pct = drafted / total if total else 0.0
    section_title(3, "Submission readiness")
    t1, t2, t3 = st.columns(3)
    t1.markdown(tile_html("Sections drafted", f"{drafted} / {total}", "AMCP Format sections"),
                unsafe_allow_html=True)
    t2.markdown(tile_html("Completeness", f"{pct * 100:,.0f}%", "before committee review"),
                unsafe_allow_html=True)
    tone = "positive" if pct >= 0.85 else ("caution" if pct >= 0.5 else "negative")
    verdict = ("Submission-ready" if pct >= 0.85 else
               "Needs work before it goes out" if pct >= 0.5 else "Not ready to submit")
    t3.markdown(tile_html("Verdict", verdict, "honest self-assessment", tone=tone), unsafe_allow_html=True)

    if by_domain:
        frame = pd.DataFrame([{"Domain": d, "Drafted": v[0], "Sections": v[1],
                               "Complete (%)": round(100 * v[0] / v[1])} for d, v in by_domain.items()])
        st.dataframe(frame, hide_index=True, use_container_width=True)

    missing = [r.section for r in sections.itertuples()
               if not notes.get(r.section, {}).get("drafted")]
    if missing:
        st.markdown(pill_html(f"Still missing: {', '.join(missing[:4])}"
                              + (" …" if len(missing) > 4 else ""), "caution"), unsafe_allow_html=True)

    section_title(4, "Export the draft", "A dossier that never leaves the tool is a note, not an artefact.")
    ctx = {"product": product, "indication": indication, "comparator": comparator, "price": price,
           "icer": icer, "position": position, "pie": pie}
    text = _dossier_markdown(ctx, sections, notes)
    st.download_button("Download the dossier draft (.md)", text,
                       file_name=f"{product.lower().replace(' ', '-')}-dossier-draft.md", key="dos_download")
    with st.expander("Preview the draft"):
        st.markdown(text)

    with st.expander("What separates a strong dossier from a complete one"):
        st.markdown(
            "**Complete** means every section exists. **Strong** means every section answers the "
            "reviewer's question in the first sentence, and every number is traceable.\n\n"
            "Three habits that get noticed:\n\n"
            "1. **Lead with the decision.** The executive summary asks for a specific position "
            "(tier, PA criteria, price) rather than describing the product.\n"
            "2. **Show the comparison the payer uses.** A head-to-head against the incumbent beats a "
            "placebo comparison, even when the placebo result is more flattering.\n"
            "3. **Disclose the weak point yourself.** An acknowledged limitation with a mitigation reads "
            "as competence; a limitation the committee finds reads as concealment.\n\n"
            "The PIE toggle matters because the rules change before approval: information must be "
            "non-promotional, and the format exists so payers can plan a formulary cycle without "
            "waiting for a launch.")
