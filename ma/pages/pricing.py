"""Pricing Rules Lab: IRA, AMNOG guardrails, French EU price guarantee, UK VPAG."""
import pandas as pd
import streamlit as st

from ma import pricing_rules as pr
from ma.ui import page_header, pill_html, tile_html

NOTE = ("Teaching models of each system's main rule, simplified as stated under each result. "
        "Sources and dates are in Policy radar.")


def render(convert, fmt_money):
    page_header("Pricing & contracts · Pricing rules", "How each system turns evidence into a price ceiling",
                "Four rules interviewers expect you to explain and apply: the US negotiation ceiling, Germany's AMNOG "
                "guardrails, France's EU price guarantee and the UK's VPAG rebate.", chip="Used in 3 interview cases")
    st.caption(NOTE)
    t_us, t_de, t_fr, t_uk = st.tabs(["US · IRA negotiation", "Germany · AMNOG", "France · ASMR", "UK · VPAG"])

    with t_us:
        c1, c2 = st.columns([1, 1.6], gap="large")
        with c1:
            with st.container(border=True):
                kind = st.radio("Product type", list(pr.IRA_ELIGIBLE_AFTER), horizontal=True, key="ira_kind")
                approval = st.number_input("FDA approval year", 2000, 2030, 2019, key="ira_appr")
                first_sel, first_price = pr.ira_timeline(approval, kind)
                min_years = first_price - approval
                years = st.slider("Years since approval when the negotiated price applies", min_years, 30, min_years,
                                  key=f"ira_years_{kind}")
                non_famp = st.number_input("Non-federal average manufacturer price, per unit ($)", value=1000.0,
                                           step=50.0, key="ira_nfamp")
                net = st.number_input("Current Medicare net price, per unit ($)", value=700.0, step=50.0,
                                      key="ira_net")
        with c2:
            ceiling, pct = pr.ira_mfp_ceiling(non_famp, net, years)
            a, b, c = st.columns(3)
            a.markdown(tile_html("Earliest selection", first_sel, f"{pr.IRA_ELIGIBLE_AFTER[kind]} years after approval"),
                       unsafe_allow_html=True)
            b.markdown(tile_html("Statutory %", f"{pct:.0%}", f"{years} years since approval"), unsafe_allow_html=True)
            c.markdown(tile_html("Price ceiling", f"${ceiling:,.0f}",
                                 "net price is lower" if net < pct * non_famp else "% of non-FAMP binds",
                                 tone="caution"), unsafe_allow_html=True)
            st.dataframe(pd.DataFrame({"Years since approval": ["Under 12", "12 to 16", "Over 16"],
                                       "Ceiling (share of non-FAMP)": ["75%", "65%", "40%"],
                                       "Applies to you": [years < 12, 12 <= years <= 16, years > 16]}),
                         hide_index=True, use_container_width=True)
            st.caption("Simplified: uses today's non-FAMP (the statute inflation-adjusts a reference year), and "
                       "ignores orphan and small-biotech rules and spending thresholds. The ceiling is a maximum; "
                       "negotiated prices have often been well below it.")

    with t_de:
        c1, c2 = st.columns([1, 1.6], gap="large")
        with c1:
            with st.container(border=True):
                cat = st.selectbox("G-BA added-benefit rating", pr.AMNOG_CATEGORIES, index=4, key="de_cat")
                comp = st.number_input("Comparator annual therapy cost (€)", value=60000.0, step=1000.0, key="de_comp")
                patented = st.toggle("Comparator still patent-protected", value=True, key="de_pat")
                negotiated = st.number_input("Negotiated reimbursement amount you expect (€/year)", value=54000.0,
                                             step=1000.0, key="de_neg")
                confidential = st.toggle("Choose a confidential price (Medical Research Act)", key="de_conf")
        with c2:
            cap, rule = pr.amnog_price_rule(cat, comp, patented)
            tone = "negative" if cat in ("No added benefit", "Less benefit") else (
                "caution" if cat in ("Minor", "Non-quantifiable") else "positive")
            st.markdown(pill_html(cat, tone), unsafe_allow_html=True)
            a, b = st.columns(2)
            a.markdown(tile_html("Guardrail ceiling", f"€{cap:,.0f}" if cap is not None else "No cap", rule,
                                 tone=tone), unsafe_allow_html=True)
            final = min(negotiated, cap) if cap is not None else negotiated
            if confidential:
                final = pr.mfg_confidential(final)
            b.markdown(tile_html("Reimbursement amount", f"€{final:,.0f}",
                                 "after the 9% confidential-price discount" if confidential else
                                 "capped by the guardrail" if cap is not None and negotiated > cap else "as negotiated"),
                       unsafe_allow_html=True)
            if cap is not None and negotiated > cap:
                st.warning(f"Your expected price is €{negotiated - cap:,.0f} above what the guardrail allows.")
            st.caption("Simplified: ignores orphan-drug rules, combination discounts, subgroup-specific ratings and "
                       "the AMNOG reform under discussion in 2026. A confidential price also requires proof of "
                       "significant R&D in Germany.")

    with t_fr:
        c1, c2 = st.columns([1, 1.6], gap="large")
        with c1:
            with st.container(border=True):
                asmr = st.select_slider("ASMR rating (I = major improvement, V = none)", pr.ASMR_LEVELS, value="III",
                                        key="fr_asmr")
                prices = {}
                for country, cur, default in [("Germany", "EUR", 3000.0), ("Italy", "EUR", 2700.0),
                                              ("Spain", "EUR", 2500.0), ("UK", "GBP", 2400.0)]:
                    local = st.number_input(f"{country} list price ({cur})", value=default, step=100.0,
                                            key=f"fr_{country}")
                    prices[country] = convert(local, cur, "EUR")
                made = st.toggle("Mainly produced in France", key="fr_made")
        with c2:
            floor = pr.fr_price_guarantee(asmr, prices, made)
            a, b = st.columns(2)
            a.markdown(tile_html("EU price guarantee", "Yes" if floor is not None else "No",
                                 "ASMR I–III" if floor is not None else "ASMR IV–V: case by case at most",
                                 tone="positive" if floor is not None else "caution"), unsafe_allow_html=True)
            b.markdown(tile_html("French list-price floor", f"€{floor:,.0f}" if floor is not None else "—",
                                 ("highest EU4 price (French production)" if made else "lowest EU4 price")
                                 if floor is not None else "negotiated with CEPS"), unsafe_allow_html=True)
            st.dataframe(pd.DataFrame({"Country": list(prices), "List price (€)": [round(v) for v in prices.values()]}),
                         hide_index=True, use_container_width=True)
            st.caption("Simplified: the guarantee has conditions and a set duration, and the September 2026 "
                       "framework agreement replaces fixed price-stability periods with a lifecycle trajectory. "
                       "UK price converted at the sidebar rate.")

    with t_uk:
        c1, c2 = st.columns([1, 1.6], gap="large")
        with c1:
            with st.container(border=True):
                lp = st.number_input("List price per pack (£)", value=1000.0, step=50.0, key="uk_list")
                disc = st.slider("Confidential NICE discount (%)", 0, 80, 25, key="uk_disc") / 100
                scheme = st.radio("Scheme", list(pr.UK_SCHEMES), key="uk_scheme")
        with c2:
            net, sales, pay = pr.uk_net_revenue(lp, disc, pr.UK_SCHEMES[scheme])
            a, b, c = st.columns(3)
            a.markdown(tile_html("Net sales", f"£{sales:,.0f}", "after the confidential discount"), unsafe_allow_html=True)
            b.markdown(tile_html("Scheme payment", f"£{pay:,.0f}", f"{pr.UK_SCHEMES[scheme]:.1%} of net sales",
                                 tone="caution"), unsafe_allow_html=True)
            c.markdown(tile_html("Net revenue", f"£{net:,.0f}", f"{net / lp:.0%} of list"), unsafe_allow_html=True)
            st.caption("VPAG 2026: 14.5% headline rate plus a 1% investment programme payment. The statutory scheme "
                       "rate for 2026 was set at 24.3%; DHSC consulted on lowering it to 16.5%. Newer medicines only.")
