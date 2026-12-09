"""Payer negotiation game page."""
import pandas as pd
import streamlit as st

from ma import negotiation as ng
from ma.ui import page_header, pill_html, section_title, tile_html


def _state():
    if "payer_game" not in st.session_state:
        st.session_state["payer_game"] = {"rounds": [], "closed": False}
    return st.session_state["payer_game"]


def render():
    page_header("Practise · Payer negotiation", "Negotiate access for an obesity medicine",
                "You have five rounds. The payer has a cost-effectiveness threshold and a budget it will not reveal. "
                "Trade discount, population, a budget cap and an outcomes condition, and read its replies.",
                chip="Illustrative case numbers")
    s = _state()
    left, right = st.columns([1, 1.5], gap="large")
    with left:
        with st.container(border=True):
            section_title("", "Your offer", f"round {len(s['rounds']) + 1} of {ng.MAX_ROUNDS}")
            st.caption(f"List price £{ng.LIST_PRICE:,.0f} per patient-year · {ng.UPTAKE:.0%} of eligible patients "
                       "treated in year 1")
            d = st.slider("Confidential discount (%)", 0, 80, 10, key="pgame_d") / 100
            pop = st.radio("Eligible population", list(ng.POPULATIONS), key="pgame_pop")
            cap = st.radio("Annual budget cap (company rebates spend above it)", list(ng.CAPS), horizontal=True,
                           key="pgame_cap")
            out = st.radio("Outcomes condition", list(ng.OUTCOMES), key="pgame_out")
            preview = ng.evaluate(d, pop, cap, out)
            st.caption(f"Your revenue if accepted: £{preview['revenue'] / 1e6:,.0f}m · patients treated "
                       f"{preview['patients']:,.0f}")
            disabled = s["closed"] or len(s["rounds"]) >= ng.MAX_ROUNDS
            if st.button("Make this offer", type="primary", disabled=disabled, key="pgame_submit"):
                s["rounds"].append({"offer": (d, pop, cap, out), "result": preview,
                                    "reply": ng.payer_reply(preview)})
                if preview["accepted"] or len(s["rounds"]) >= ng.MAX_ROUNDS:
                    s["closed"] = True
                st.rerun()
            if st.button("Start again", key="pgame_reset"):
                st.session_state["payer_game"] = {"rounds": [], "closed": False}
                st.rerun()
    with right:
        section_title("", "Payer replies")
        if not s["rounds"]:
            st.info("Make your first offer. Tip: work out what the payer's two tests are before you concede on price.")
        for i, r in enumerate(s["rounds"], 1):
            d, pop, cap, out = r["offer"]
            tone = "positive" if r["result"]["accepted"] else "negative"
            st.markdown(pill_html(f"Round {i}", "neutral") + pill_html("Accepted" if r["result"]["accepted"]
                                                                     else "Rejected", tone), unsafe_allow_html=True)
            st.markdown(f"**You:** {d:.0%} discount · {pop.split(' (')[0].lower()} population · cap {cap} · {out}  \n"
                        f"**Payer:** {r['reply']}")
        if s["closed"]:
            final = s["rounds"][-1]["result"]
            (best_offer, best) = ng.best_deal()
            achieved = final["revenue"] if final["accepted"] else 0.0
            st.divider()
            section_title("", "Debrief")
            a, b, c = st.columns(3)
            a.markdown(tile_html("Your deal", f"£{achieved / 1e6:,.0f}m", "year-1 revenue" if achieved else "no deal",
                                 tone="positive" if achieved else "negative"), unsafe_allow_html=True)
            b.markdown(tile_html("Best possible", f"£{best['revenue'] / 1e6:,.0f}m",
                                 f"{best_offer[0]:.0%} · {best_offer[1].split(' (')[0]} · cap {best_offer[2]}"),
                       unsafe_allow_html=True)
            c.markdown(tile_html("Score", f"{achieved / best['revenue']:.0%}", "of the best acceptable deal"),
                       unsafe_allow_html=True)
            st.markdown(f"The payer's hidden limits were an ICER of **£{ng.PAYER['threshold']:,.0f}/QALY** and a "
                        f"year-one budget of **£{ng.PAYER['budget'] / 1e6:,.0f}m**. A budget cap lets you keep a "
                        "broad population and a higher price while guaranteeing the payer's budget: the logic of "
                        "price-volume agreements.")
            rows = [{"Round": i, "ICER (£/QALY)": round(r["result"]["icer"]),
                     "Year-1 spend (£m)": round(r["result"]["spend"] / 1e6, 1),
                     "Revenue (£m)": round(r["result"]["revenue"] / 1e6, 1)} for i, r in enumerate(s["rounds"], 1)]
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
