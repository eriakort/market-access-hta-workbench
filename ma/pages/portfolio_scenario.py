"""Interactive multi-market access portfolio planner."""
import pandas as pd
import streamlit as st

from ma.portfolio_scenario import MarketScenario, evaluate_portfolio
from ma.ui import page_header, section_title, tile_html


DEFAULTS = pd.DataFrame([
    ("United States", "USD", 1, 1_000_000, 0.12, 0.72, 0.05, 0.18, 18000, 0.28, 0.02, 0.82, 45),
    ("England", "GBP", 1, 900_000, 0.10, 0.65, 0.04, 0.16, 9500, 0.24, 0.015, 0.86, 28),
    ("Germany", "EUR", 2, 850_000, 0.11, 0.78, 0.05, 0.20, 11200, 0.18, 0.02, 0.85, 22),
    ("France", "EUR", 2, 700_000, 0.09, 0.62, 0.03, 0.14, 10400, 0.22, 0.015, 0.84, 25),
    ("Italy", "EUR", 3, 600_000, 0.08, 0.58, 0.03, 0.12, 9800, 0.20, 0.01, 0.83, 20),
], columns=[
    "Market", "Currency", "Launch year", "Covered lives", "Eligible rate", "Access rate",
    "Uptake Y1", "Uptake Y3", "Annual list price", "Rebate rate", "Price growth",
    "Persistence", "Admin cost / eligible",
])


def render():
    page_header(
        "Analyse · Portfolio planning", "Integrated market access portfolio planner",
        "Sequence launches across markets and translate access, uptake, persistence, price and rebates "
        "into local-currency payer costs and manufacturer receipt proxies.",
        chip="Multi-market scenario",
    )
    st.warning(
        "All default inputs are illustrative teaching assumptions, not market forecasts or observed access rates. "
        "Replace them with sourced, product-specific assumptions before using the outputs."
    )
    horizon = st.slider("Model horizon (years)", 1, 10, 5, key="portfolio_horizon")
    discount = st.slider("Annual discount rate (%)", 0.0, 15.0, 3.0, 0.5, key="portfolio_discount") / 100
    section_title("1", "Market assumptions", "Add, remove or edit markets. Each market retains its own currency.")
    defaults = DEFAULTS.copy()
    defaults["Launch year"] = defaults["Launch year"].clip(upper=horizon)
    edited = st.data_editor(
        defaults, num_rows="dynamic", hide_index=True, use_container_width=True,
        key="portfolio_market_inputs",
        column_config={
            "Market": st.column_config.TextColumn(required=True),
            "Currency": st.column_config.TextColumn(required=True),
            "Launch year": st.column_config.NumberColumn(min_value=1, max_value=horizon, step=1),
            "Covered lives": st.column_config.NumberColumn(min_value=0, step=10000),
            "Eligible rate": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.01, format="%.1%"),
            "Access rate": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.01, format="%.1%"),
            "Uptake Y1": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.01, format="%.1%"),
            "Uptake Y3": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.01, format="%.1%"),
            "Annual list price": st.column_config.NumberColumn(min_value=0.0, step=100),
            "Rebate rate": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.01, format="%.1%"),
            "Price growth": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.005, format="%.1%"),
            "Persistence": st.column_config.NumberColumn(min_value=0.0, max_value=1.0, step=0.01, format="%.1%"),
            "Admin cost / eligible": st.column_config.NumberColumn(min_value=0.0, step=1),
        },
    )
    scenarios = []
    try:
        for row in edited.to_dict("records"):
            scenarios.append(MarketScenario(
                market=str(row["Market"]), currency=str(row["Currency"]),
                launch_year=int(row["Launch year"]), covered_lives=int(row["Covered lives"]),
                eligible_rate=float(row["Eligible rate"]), access_rate=float(row["Access rate"]),
                uptake_year_1=float(row["Uptake Y1"]), uptake_year_3=float(row["Uptake Y3"]),
                annual_list_price=float(row["Annual list price"]), rebate_rate=float(row["Rebate rate"]),
                annual_price_growth=float(row["Price growth"]), annual_persistence=float(row["Persistence"]),
                admin_cost_per_eligible=float(row["Admin cost / eligible"]),
            ))
        result = evaluate_portfolio(scenarios, horizon, discount)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        st.error(f"Check the market assumptions: {exc}")
        return

    section_title("2", "Portfolio view", "NPV is calculated separately in each market's local currency.")
    summary = pd.DataFrame(result["market_summaries"])
    if not summary.empty:
        st.dataframe(
            summary.rename(columns={
                "launch_year": "Launch year", "eligible_patients": "Eligible patients",
                "accessible_patients": "Accessible patients", "treated_patients_final_year": "Treated patients (final year)",
                "nominal_payer_cost": "Nominal payer cost", "payer_cost_npv": "Payer cost NPV",
                "manufacturer_receipts_proxy": "Manufacturer receipts proxy",
                "manufacturer_receipts_npv": "Manufacturer receipts NPV",
            }),
            hide_index=True, use_container_width=True,
        )
        metrics = st.columns(3)
        metrics[0].markdown(tile_html("Markets modelled", str(result["markets"]), "local-currency outputs"), unsafe_allow_html=True)
        metrics[1].markdown(tile_html("Model horizon", f"{horizon} years", f"{discount:.1%} discount rate"), unsafe_allow_html=True)
        metrics[2].markdown(tile_html("Currencies", str(len(result["market_count_by_currency"])), "not aggregated across FX"), unsafe_allow_html=True)

    section_title("3", "Annual cash flows", "Filter by market; export the complete modelled cash-flow table.")
    cash = pd.DataFrame(result["annual_cash_flows"])
    if not cash.empty:
        chosen = st.multiselect("Markets to display", sorted(cash["market"].unique()), default=sorted(cash["market"].unique()), key="portfolio_filter")
        view = cash[cash["market"].isin(chosen)].copy()
        st.dataframe(view, hide_index=True, use_container_width=True)
        st.download_button(
            "Download annual cash flows (.csv)", cash.to_csv(index=False).encode("utf-8"),
            file_name="market-access-portfolio-cash-flows.csv", mime="text/csv",
        )
    st.info(result["interpretation"])
