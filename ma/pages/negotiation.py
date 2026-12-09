"""A multi-turn payer negotiation with a zone of possible agreement you cannot see."""
import pandas as pd
import streamlit as st

from ma import data, model
from ma.ui import page_header, pill_html, section_title, tile_html

# What the payer will really pay, as a discount off list, held back until the end.
CEILING_DISCOUNT = {
    "Commercial PBM": 0.30,
    "Medicare Part D plan": 0.34,
    "Medicaid PDL": 0.26,
    "NHS England": 0.38,
    "GKV (AMNOG)": 0.28,
    "CEPS": 0.32,
}
STATE = "negotiation_state"


def _new_deal(archetype: str, list_price: float, floor: float) -> dict:
    ceiling = list_price * (1 - CEILING_DISCOUNT.get(archetype, 0.30))
    return {
        "archetype": archetype,
        "negotiation": model.Negotiation(list_price=list_price, company_floor=floor,
                                         payer_reservation=ceiling),
        "walked": False,
        "closed": False,
    }


def _company_rounds(deal: model.Negotiation) -> int:
    return sum(1 for o in deal.offers if o.party == "company")


def _finished(deal: model.Negotiation, state: dict) -> bool:
    return bool(state["walked"] or deal.agreed_price is not None
                or _company_rounds(deal) >= deal.max_rounds)


def _transcript(state: dict) -> str:
    deal = state["negotiation"]
    lines = [f"# Negotiation transcript — {state['archetype']}", "",
             f"List price: £{deal.list_price:,.0f}",
             f"Company floor: £{deal.company_floor:,.0f}", ""]
    for offer in deal.offers:
        who = "Company" if offer.party == "company" else "Payer"
        lines.append(f"- Round {offer.round} — **{who}** offered £{offer.price:,.0f} "
                     f"({deal.discount_pct(offer.price):,.1f}% off list)")
    lines += ["", f"Outcome: {deal.status() if not state['walked'] else 'Company walked away'}"]
    return "\n".join(lines)


def _coaching(state: dict) -> list[str]:
    deal = state["negotiation"]
    zone = deal.zopa
    notes = []
    if zone is None:
        notes.append("No deal was possible: your floor was above what this payer would ever pay. "
                     "In practice you would have learned that from the archetype before round one.")
        return notes
    lo, hi = zone
    if state["walked"]:
        notes.append(f"You walked away from a zone between £{lo:,.0f} and £{hi:,.0f}. "
                     "Walking away is only rational when your next-best alternative beats the whole zone.")
    elif deal.agreed_price is not None:
        mid = (lo + hi) / 2
        if deal.agreed_price <= mid:
            notes.append(f"You agreed at £{deal.agreed_price:,.0f}, below the midpoint of £{mid:,.0f}. "
                         "The payer's ceiling was £{hi:,.0f}: patience was worth money.".format(hi=hi))
        else:
            notes.append(f"You agreed at £{deal.agreed_price:,.0f}, above the midpoint of £{mid:,.0f}. "
                         "You captured most of the available value without stalling the deal.")
    else:
        notes.append(f"The zone was £{lo:,.0f}–£{hi:,.0f} and you ran out of rounds. "
                     "A deal was available; silence is not a strategy in a five-round process.")
    notes.append("Anchor high but credibly, move in shrinking steps, and make the payer state its "
                 "constraint rather than guessing it.")
    return notes


def render():
    page_header(
        "Practise · Negotiation", "Negotiate with a payer who will not show its ceiling",
        "Five rounds, a hidden zone of possible agreement, and a score for the value you keep. "
        "Pick a payer archetype and start talking.", chip="Multi-turn simulator")

    archetypes = data.negotiation_archetypes()

    section_title(1, "Choose your payer", "Each archetype negotiates differently. Read its opening move before you set a floor.")
    names = list(archetypes["archetype"])
    chosen = st.selectbox("Payer archetype", names, key="neg_archetype")
    row = archetypes[archetypes["archetype"] == chosen].iloc[0]
    c1, c2 = st.columns(2)
    c1.markdown(f"**Priority:** {row['priority']}\n\n**Opening move:** {row['opening_move']}")
    c2.markdown(f"**Walk-away logic:** {row['walk_away_logic']}\n\n**Tactics:** {row['tactics']}")

    section_title(2, "Set your position", "Your floor is the lowest price you can accept. Make it defensible, not wishful.")
    c1, c2, c3 = st.columns(3)
    list_price = c1.number_input("List price per patient per year (£)", 100.0, 500_000.0, 12_000.0,
                                 step=500.0, key="neg_list")
    floor = c2.number_input("Your floor (£)", 0.0, 500_000.0, 7_000.0, step=250.0, key="neg_floor")
    if c3.button("Start a new negotiation", type="primary", use_container_width=True, key="neg_start"):
        st.session_state[STATE] = _new_deal(chosen, list_price, floor)

    state = st.session_state.get(STATE)
    if not state:
        st.info("Set a list price and a floor, then start the negotiation. You will get five offers.")
        with st.expander("How the scoring works"):
            st.markdown(
                "**Value captured (60 points)** — where your agreed price sits inside the hidden zone of "
                "possible agreement. Agreeing at the payer's ceiling scores 100; agreeing at your floor scores 0.\n\n"
                "**Speed (25 points)** — fewer rounds score higher, because long negotiations cost both sides "
                "money in delays to access.\n\n"
                "**Agreement (15 points)** — closing at all. A failed negotiation scores zero on everything, "
                "because no value was created.")
        return

    deal: model.Negotiation = state["negotiation"]
    done = _finished(deal, state)

    section_title(3, "The table", f"{state['archetype']} · list £{deal.list_price:,.0f} · your floor £{deal.company_floor:,.0f}")
    if deal.offers:
        frame = pd.DataFrame([{
            "Round": o.round,
            "Party": "Company" if o.party == "company" else "Payer",
            "Offer (£)": round(o.price),
            "Discount off list (%)": round(deal.discount_pct(o.price), 1),
        } for o in deal.offers])
        st.dataframe(frame, hide_index=True, use_container_width=True)
    else:
        st.caption("No offers yet. The payer is waiting for you to open.")

    status = "Company walked away" if state["walked"] else deal.status()
    tone = {"Agreement reached": "positive", "Company walked away": "negative"}.get(status, "caution")
    st.markdown(pill_html(status, tone), unsafe_allow_html=True)

    if not done:
        section_title(4, "Your move", "Make an offer, hold your price, accept theirs, or walk.")
        offer = st.number_input("Your offer (£)", 0.0, 500_000.0, float(round(deal.list_price * 0.85)),
                                step=100.0, key="neg_offer")
        b1, b2, b3, b4 = st.columns(4)
        if b1.button("Send offer", type="primary", use_container_width=True, key="neg_send"):
            deal.add("company", offer)
            if deal.agreed_price is None and _company_rounds(deal) < deal.max_rounds:
                deal.add("payer", deal.payer_counter())
            st.rerun()
        if b2.button("Hold my last price", use_container_width=True, key="neg_hold",
                     disabled=not any(o.party == "company" for o in deal.offers)):
            last_company = [o for o in deal.offers if o.party == "company"][-1]
            deal.add("company", last_company.price)
            if _company_rounds(deal) < deal.max_rounds:
                deal.add("payer", deal.payer_counter())
            st.rerun()
        payer_offers = [o for o in deal.offers if o.party == "payer"]
        if b3.button("Accept their offer", use_container_width=True, key="neg_accept",
                     disabled=not payer_offers):
            deal.add("company", payer_offers[-1].price)
            st.rerun()
        if b4.button("Walk away", use_container_width=True, key="neg_walk"):
            state["walked"] = True
            st.rerun()

        if payer_offers:
            last = payer_offers[-1].price
            st.caption(f"Their last offer is £{last:,.0f}, which is {deal.discount_pct(last):,.1f}% off list. "
                       f"That is £{abs(last - deal.company_floor):,.0f} "
                       f"{'above' if last > deal.company_floor else 'below'} your floor.")
        return

    section_title(4, "How you did", "The zone is revealed now that the negotiation is closed.")
    score = deal.score()
    tiles = st.columns(4)
    tiles[0].markdown(tile_html("Value captured", f"{score['value_captured']:,.0f}",
                                "out of 100, inside the zone"), unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Speed", f"{score['speed']:,.0f}",
                                f"{len(deal.offers)} offers exchanged"), unsafe_allow_html=True)
    tiles[2].markdown(tile_html("Total score", f"{score['total']:,.0f}",
                                "out of 100", tone="positive" if score["total"] >= 60 else "caution"),
                      unsafe_allow_html=True)
    zone = deal.zopa
    tiles[3].markdown(tile_html("Hidden zone",
                                f"£{zone[0]:,.0f}–£{zone[1]:,.0f}" if zone else "none",
                                "your floor to their ceiling"), unsafe_allow_html=True)

    for note in _coaching(state):
        st.markdown(f"- {note}")

    st.download_button("Download the transcript (.md)", _transcript(state),
                       file_name="negotiation_transcript.md", key="neg_download")
    if st.button("Try this archetype again", key="neg_again"):
        st.session_state[STATE] = _new_deal(state["archetype"], deal.list_price, deal.company_floor)
        st.rerun()

    with st.expander("The lesson behind the score"):
        st.markdown(
            "A payer's ceiling is set by its alternatives, not by your value story: the therapeutic "
            "alternative's net cost, the budget it has for this category, and the political cost of "
            "saying no. Your floor is set by yours: manufacturing cost, the price you need to defend in "
            "other markets, and the cost of a missed launch.\n\n"
            "The zone between them is the only value that exists to be split. Everything else in the "
            "conversation — the clinical data, the unmet need, the pharmacoeconomic model — changes the "
            "size of the zone rather than who wins inside it. That is why evidence generation is a "
            "pricing activity.")
