"""US gross-to-net page."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma import gtn
from ma.ui import page_header, section_title, tile_html


def render():
    page_header("Pricing & contracts · US gross-to-net", "From list price to what the company keeps",
                "List price (WAC) is not the price. Rebates, statutory discounts and fees differ by channel, so the "
                "channel mix drives the net price.", chip="US pharma & consultancy")
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        with st.container(border=True):
            section_title(1, "Price and channel mix", "illustrative defaults")
            wac = st.number_input("List price (WAC) per unit ($)", min_value=0.01, value=1000.0, step=50.0, key="usgtn_wac")
            defaults = {"Commercial": 50, "Medicare Part D": 25, "Medicaid": 12, "340B": 8, "Cash / other": 5}
            mix = {ch: st.number_input(f"{ch} (% of units)", 0, 100, v, key=f"usgtn_mix_{ch}") / 100
                   for ch, v in defaults.items()}
            st.divider()
            section_title(2, "Deductions (% of WAC)")
            comm = st.slider("Commercial PBM rebates", 0, 80, 35, key="usgtn_comm") / 100
            copay = st.slider("Copay support (commercial)", 0, 20, 4, key="usgtn_copay") / 100
            partd = st.slider("Part D negotiated rebates", 0, 80, 30, key="usgtn_pd") / 100
            cat = st.slider("Share of Part D spend in catastrophic coverage", 0, 100, 40, key="usgtn_cat") / 100
            bp = st.slider("Best-price discount (lowest commercial price vs AMP)", 0, 80, 30, key="usgtn_bp") / 100
            infl = st.slider("Medicaid inflation rebate", 0, 60, 5, key="usgtn_infl") / 100
            fees = st.slider("Distribution and service fees", 0, 10, 3, key="usgtn_fees") / 100
    total_mix = sum(mix.values())
    with right:
        if abs(total_mix - 1) > 1e-6:
            st.error(f"The channel mix adds up to {total_mix:.0%}. Make it 100% to see the result.")
            return
        per, net, wf = gtn.channel_net(wac, mix, comm, copay, partd, cat, bp, infl, fees)
        a, b, c = st.columns(3)
        a.markdown(tile_html("Average net price", f"${net:,.0f}", "per unit, mix-weighted"), unsafe_allow_html=True)
        b.markdown(tile_html("Gross-to-net", f"{1 - net / wac:.0%}", "of list price given away", tone="caution"),
                   unsafe_allow_html=True)
        c.markdown(tile_html("Medicaid rebate", f"{gtn.medicaid_rebate(bp, infl):.0%}",
                             "greater of 23.1% or best price, + inflation"), unsafe_allow_html=True)
        items = [(k, -v) for k, v in sorted(wf.items(), key=lambda kv: -kv[1]) if v > 0]
        fig = go.Figure(go.Waterfall(
            x=["List price"] + [k for k, _ in items] + ["Net price"],
            measure=["absolute"] + ["relative"] * len(items) + ["total"],
            y=[wac] + [v for _, v in items] + [0],
            decreasing={"marker": {"color": "#B45309"}}, totals={"marker": {"color": "#0F766E"}},
            increasing={"marker": {"color": "#0F766E"}}, connector={"line": {"color": "#CBD5E1"}}))
        fig.update_layout(title="Gross-to-net waterfall (mix-weighted, $ per unit)", plot_bgcolor="white",
                          paper_bgcolor="white", height=380, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(pd.DataFrame({"Channel": list(per), "Share of units": [f"{mix[c]:.0%}" for c in per],
                                   "Net price per unit ($)": [round(v) for v in per.values()]}),
                     hide_index=True, use_container_width=True)
        st.caption("Simplified: AMP treated as equal to WAC; the 340B discount approximated by the Medicaid unit rebate; "
                   "Part D manufacturer discount 10% before and 20% in catastrophic coverage (from 2025). Negative "
                   "channel prices can happen in practice (since 2024 Medicaid rebates are no longer capped at AMP).")
