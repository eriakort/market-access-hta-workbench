"""Market sizing & launch forecast page."""
import plotly.express as px
import streamlit as st

from ma import forecast as fc
from ma.ui import page_header, section_title, tile_html

DRIVER_LABELS = {"population": "Population", "prevalence": "Prevalence", "diagnosed": "Diagnosed",
                 "treated": "Drug-treated", "eligible": "Eligible (label)", "peak_share": "Peak share",
                 "persistence": "Persistence", "net_price": "Net price"}


def render(currencies):
    page_header("Analyse · Forecast", "Market sizing & launch forecast",
                "The patient-based funnel behind every consultancy sizing case and brand plan: who has the condition, "
                "who is treated, how fast you win share, and what each patient is worth.",
                chip="Used in the EU5 sizing case")
    left, right = st.columns([1.1, 2], gap="large")
    with left:
        with st.container(border=True):
            section_title(1, "Patient funnel", "illustrative defaults: obesity, one large EU market")
            cur = st.selectbox("Currency", currencies, index=0, key="fc_cur")
            population = st.number_input("Adult population", value=50_000_000, step=1_000_000, key="fc_pop")
            prevalence = st.slider("Prevalence (%)", 0.1, 50.0, 20.0, key="fc_prev") / 100
            diagnosed = st.slider("Diagnosed and engaged (%)", 1.0, 100.0, 30.0, key="fc_dx") / 100
            treated = st.slider("Drug-treated (%)", 1.0, 100.0, 10.0, key="fc_tx") / 100
            eligible = st.slider("Eligible under label / reimbursement (%)", 1.0, 100.0, 60.0, key="fc_el") / 100
            st.divider()
            section_title(2, "Uptake & price")
            peak_share = st.slider("Peak share of treated patients (%)", 1.0, 100.0, 25.0, key="fc_share") / 100
            years_to_peak = st.slider("Years to peak", 1, 10, 5, key="fc_ytp")
            shape = st.radio("Uptake shape", list(fc.UPTAKE_SHAPES), index=1, key="fc_shape")
            net_price = st.number_input(f"Net price per patient-year ({cur})", value=2000.0, step=100.0, key="fc_price")
            price_change = st.slider("Annual net price change (%)", -10.0, 5.0, -2.0, key="fc_pchg") / 100
            persistence = st.slider("Persistence: share of the year on therapy (%)", 10.0, 100.0, 60.0,
                                    key="fc_persist") / 100
            loe = st.slider("Loss of exclusivity after year", 3, 15, 10, key="fc_loe")
            erosion = st.slider("Share lost per year after LOE (%)", 0.0, 90.0, 60.0, key="fc_eros") / 100

    df = fc.forecast(population, prevalence, diagnosed, treated, eligible, peak_share, years_to_peak,
                     fc.UPTAKE_SHAPES[shape], net_price, price_change, persistence, horizon=12,
                     loe_year=loe, loe_erosion=erosion)
    base = {"population": population, "prevalence": prevalence, "diagnosed": diagnosed, "treated": treated,
            "eligible": eligible, "peak_share": peak_share, "persistence": persistence, "net_price": net_price}
    peak_row = df.loc[df["Revenue"].idxmax()]
    with right:
        section_title(3, "Results")
        t1, t2, t3 = st.columns(3)
        t1.markdown(tile_html("Peak revenue", f"{peak_row['Revenue'] / 1e6:,.0f}m {cur}",
                              f"in year {int(peak_row['Year'])}"), unsafe_allow_html=True)
        t2.markdown(tile_html("Patients at peak", f"{peak_row['Patients treated']:,.0f}",
                              f"of {peak_row['Addressable patients']:,.0f} addressable"), unsafe_allow_html=True)
        t3.markdown(tile_html("Mental-maths check", f"{fc.quick_peak(**base) / 1e6:,.0f}m {cur}",
                              "funnel × share × persistence × price"), unsafe_allow_html=True)
        gap = fc.quick_peak(**base) - peak_row["Revenue"]
        if abs(gap) > 0.005 * max(peak_row["Revenue"], 1):
            st.caption("The forecast peak differs from the mental-maths check because the check ignores the uptake "
                       "curve, the annual price change and loss of exclusivity: explain that gap if asked.")
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        chart = df.assign(**{"Revenue (m)": df["Revenue"] / 1e6})
        fig = px.bar(chart, x="Year", y="Revenue (m)", title=f"Net revenue by launch year ({cur} m)",
                     color_discrete_sequence=["#0F766E"])
        fig.add_vline(x=loe + 0.5, line_dash="dash", line_color="#64748B", annotation_text="loss of exclusivity")
        fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)

        section_title(4, "What moves the answer", "each driver ±20%, peak revenue change")
        tor = fc.tornado(base)
        tor["Driver"] = tor["Driver"].map(DRIVER_LABELS)
        long = tor.melt(id_vars="Driver", value_vars=["Low", "High"], var_name="Case", value_name="Change")
        long["Change (m)"] = long["Change"] / 1e6
        fig2 = px.bar(long, y="Driver", x="Change (m)", color="Case", orientation="h", barmode="overlay",
                      color_discrete_map={"Low": "#B45309", "High": "#0F766E"},
                      category_orders={"Driver": list(tor["Driver"])})
        fig2.update_layout(plot_bgcolor="white", paper_bgcolor="white", height=340)
        st.plotly_chart(fig2, use_container_width=True)
        st.caption("Rates capped at 100%, so drivers already near 100% swing less upwards. In an interview, name the "
                   "two drivers at the top and say how you would check them.")
        with st.expander("Year-by-year table"):
            st.dataframe(df.style.format({"Addressable patients": "{:,.0f}", "Share": "{:.1%}",
                                          "Patients treated": "{:,.0f}", "Net price": "{:,.0f}",
                                          "Revenue": "{:,.0f}"}), hide_index=True, use_container_width=True)
