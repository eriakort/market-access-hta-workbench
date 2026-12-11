"""Agreement (MEA) Designer page."""
import pandas as pd
import plotly.express as px
import streamlit as st

from ma import mea
from ma.ui import page_header, section_title, tile_html


def render():
    page_header("Pricing & contracts · Agreements", "Agreement (MEA) designer",
                "Compare a confidential discount, a price-volume cap and an outcomes-based deal for a chronic therapy, "
                "and an upfront payment versus an outcomes-based annuity for a one-time therapy.",
                chip="Used in Missions 5 and 10")
    tab_chronic, tab_one = st.tabs(["Chronic therapy", "One-time therapy"])

    with tab_chronic:
        left, right = st.columns([1, 1.7], gap="large")
        with left:
            with st.container(border=True):
                section_title(1, "Product and population", "illustrative defaults")
                price = st.number_input("Annual list price per patient (£)", value=3000.0, step=100.0, key="mea_p")
                n = st.number_input("Patients treated in the year", value=40000, step=1000, key="mea_n")
                st.divider()
                section_title(2, "Agreement terms")
                d = st.slider("Confidential discount (%)", 0, 70, 25, key="mea_d") / 100
                cap = st.number_input("Price-volume cap (patients at full price)", value=30000, step=1000, key="mea_cap")
                rebate = st.slider("Rebate above the cap (%)", 0, 100, 60, key="mea_reb") / 100
                trial_r = st.slider("Response rate in the trial (%)", 5, 100, 60, key="mea_r") / 100
                rw_r = st.slider("Response rate in practice (%)", 5, 100, 50, key="mea_rw",
                                 help="Outcomes deals move this risk to the company.") / 100
                months = st.slider("Response assessed after (months)", 1, 12, 6, key="mea_m")
                refund = st.slider("Refund for non-responders' first months (%)", 0, 100, 100, key="mea_ref") / 100
                admin = st.number_input("Payer admin cost per patient for outcomes tracking (£)", value=40.0,
                                        step=10.0, key="mea_admin")
        rows = mea.compare_chronic(n, price, d, cap, rebate, rw_r, months, refund, admin)
        planned = mea.outcomes_based(n, price, trial_r, months, refund)
        df = pd.DataFrame(rows)
        with right:
            section_title(3, "Results", "one year")
            best = df.iloc[1:].sort_values("Payer total").iloc[0]
            a, b = st.columns(2)
            short = best["Design"].split(" (")[0]
            a.markdown(tile_html("Cheapest for the payer", short, f"£{best['Payer total'] / 1e6:,.1f}m incl. admin"),
                       unsafe_allow_html=True)
            gap = rows[3]["Company revenue"] - planned
            sign = "−" if gap < 0 else "+"
            b.markdown(tile_html("Outcomes deal: real-world vs trial", f"{sign}£{abs(gap) / 1e6:,.1f}m",
                                 "company revenue if practice response differs from the trial",
                                 tone="caution" if gap < 0 else "positive"), unsafe_allow_html=True)
            chart = df.melt(id_vars="Design", value_vars=["Payer total", "Company revenue"], var_name="View",
                            value_name="£")
            chart["£m"] = chart["£"] / 1e6
            fig = px.bar(chart, y="Design", x="£m", color="View", barmode="group", orientation="h",
                         color_discrete_map={"Payer total": "#1E3A8A", "Company revenue": "#0F766E"})
            fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=330, legend_title_text="")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df.style.format({"Payer drug cost": "£{:,.0f}", "Payer admin cost": "£{:,.0f}",
                                          "Payer total": "£{:,.0f}", "Company revenue": "£{:,.0f}",
                                          "Effective price (% of list)": "{:.0%}"}),
                         hide_index=True, use_container_width=True)
            st.caption("Interview angle: payers often prefer a simple discount, because an outcomes deal only beats "
                       "it when the outcome is measurable, cheap to track and genuinely uncertain.")


        section_title(4, "Stress-test contract value over time",
                      "Carry cohort persistence, price growth and discounting through the agreement term.")
        from ma.mea_portfolio import simulate_chronic_contracts
        x1, x2, x3 = st.columns(3)
        years_multi = x1.slider("Agreement duration (years)", 1, 10, 5, key="mea_multi_years")
        persistence = x2.slider("Annual patient persistence (%)", 0, 100, 80,
                                key="mea_multi_persist") / 100
        growth = x3.slider("Annual list-price growth (%)", 0, 15, 2,
                           key="mea_multi_growth") / 100
        discount_rate = st.slider("Annual discount rate for NPV (%)", 0, 15, 3,
                                   key="mea_multi_discount") / 100
        try:
            portfolio = simulate_chronic_contracts(
                patients=int(n), annual_price=float(price), years=int(years_multi),
                annual_persistence=persistence, annual_price_growth=growth,
                discount_rate=discount_rate, confidential_discount=float(d),
                volume_cap=int(cap), above_cap_rebate=float(rebate),
                response_rate=float(rw_r), assessment_months=int(months),
                nonresponse_refund=float(refund), admin_cost_per_patient=float(admin),
            )
            contract_df = pd.DataFrame(portfolio["contracts"])
            k1, k2 = st.columns(2)
            cheapest = contract_df.sort_values("payer_npv").iloc[0]
            k1.metric("Lowest payer NPV", cheapest["contract"], f"£{cheapest['payer_npv']:,.0f}")
            highest = contract_df.sort_values("company_revenue_npv", ascending=False).iloc[0]
            k2.metric("Highest company revenue NPV", highest["contract"],
                      f"£{highest['company_revenue_npv']:,.0f}")
            st.dataframe(contract_df, hide_index=True, use_container_width=True)
            annual_df = pd.DataFrame(portfolio["annual"])
            st.download_button("Download multi-year contract cash flows (.csv)",
                               annual_df.to_csv(index=False), file_name="mea_multi_year_cashflows.csv",
                               mime="text/csv", key="mea_multi_year_csv")
            st.caption(portfolio["interpretation"])
        except ValueError as exc:
            st.error(f"Resolve the contract assumptions before interpreting results: {exc}")

    with tab_one:
        left, right = st.columns([1, 1.7], gap="large")
        with left:
            with st.container(border=True):
                p1 = st.number_input("One-time list price ($)", value=2_000_000.0, step=100_000.0, key="mea_gt_p")
                years = st.slider("Annuity length (years)", 2, 10, 5, key="mea_gt_y")
                fail = st.slider("Annual chance a patient stops responding (%)", 0, 40, 5, key="mea_gt_f") / 100
                rate = st.slider("Company discount rate (%)", 0.0, 12.0, 8.0, key="mea_gt_r") / 100
        pay = mea.annuity_payments(p1, years, fail)
        with right:
            a, b, c = st.columns(3)
            a.markdown(tile_html("Payer year 1", f"${pay[0] / 1e6:,.2f}m", f"vs ${p1 / 1e6:,.2f}m upfront"),
                       unsafe_allow_html=True)
            b.markdown(tile_html("Expected total paid", f"${sum(pay) / 1e6:,.2f}m", f"{sum(pay) / p1:.0%} of list"),
                       unsafe_allow_html=True)
            c.markdown(tile_html("Company value today", f"${mea.npv(pay, rate) / 1e6:,.2f}m",
                                 f"NPV at {rate:.0%}", tone="caution"), unsafe_allow_html=True)
            sched = pd.DataFrame({"Year": range(1, years + 1), "Expected payment ($m)": [x / 1e6 for x in pay]})
            fig = px.bar(sched, x="Year", y="Expected payment ($m)", color_discrete_sequence=["#0F766E"])
            fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=300)
            st.plotly_chart(fig, use_container_width=True)
            st.caption("The annuity spreads the payer's budget impact and shares the durability risk; the company "
                       "bears the cost of waiting and the risk that responses fade.")
