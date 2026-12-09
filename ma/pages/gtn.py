"""Gross-to-net: the waterfall from list price to the money a company keeps."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ma import data, model
from ma.ui import BORDER, INK, MUTED, TEAL, page_header, section_title, tile_html


def _waterfall_chart(result: model.GTNResult) -> go.Figure:
    labels = ["WAC"] + [s.label for s in result.steps] + ["Net price"]
    # Compute each bar from the running total so the chart cannot disagree
    # with the table even if a lever is floored at zero.
    ys, texts, prev = [result.wac], [f"£{result.wac:,.0f}"], result.wac
    for step in result.steps:
        delta = step.running - prev
        ys.append(delta)
        texts.append(f"−£{abs(delta):,.0f}")
        prev = step.running
    ys.append(result.net)
    texts.append(f"£{result.net:,.0f}")

    fig = go.Figure(go.Waterfall(
        orientation="v",
        measure=["absolute"] + ["relative"] * len(result.steps) + ["total"],
        x=labels,
        y=ys,
        text=texts,
        textposition="outside",
        connector={"line": {"color": BORDER}},
        increasing={"marker": {"color": TEAL}},
        decreasing={"marker": {"color": "#B42318"}},
        totals={"marker": {"color": INK}},
    ))
    fig.update_layout(
        height=380, margin=dict(l=10, r=10, t=20, b=10), showlegend=False,
        yaxis_title="£ per patient per year", plot_bgcolor="white",
        yaxis=dict(gridcolor=BORDER, zeroline=False),
    )
    return fig


def render():
    page_header(
        "Pricing · Gross-to-net", "What the payer pays is not what you keep",
        "Rebates, statutory discounts and fees all sit between list price and net revenue. Build the "
        "waterfall, then see how much of the price survives.", chip="Interactive model")

    section_title(1, "Start from list price",
                  "Annual WAC per treated patient. A year of tirzepatide at list is roughly £9,000–12,000 in the UK and far more in the US.")
    c1, c2 = st.columns(2)
    wac = c1.number_input("Annual WAC per patient (£)", min_value=100.0, max_value=500_000.0,
                          value=12_000.0, step=500.0, key="gtn_wac")
    patients = c2.number_input("Patients treated per year", min_value=1, max_value=2_000_000,
                               value=25_000, step=1_000, key="gtn_patients")

    section_title(2, "Choose the levers", "Tick the discounts that apply to your product and market, then adjust the rate.")
    lever_df = data.gtn_levers()
    editor = pd.DataFrame({
        "include": True,
        "lever": lever_df["lever"],
        "pct": lever_df["default_pct"].astype(float),
        "basis": lever_df["basis"],
        "note": lever_df["note"],
    })
    edited = st.data_editor(
        editor, hide_index=True, use_container_width=True, key="gtn_editor",
        disabled=["lever", "basis", "note"],
        column_config={
            "include": st.column_config.CheckboxColumn("Include", width="small"),
            "lever": st.column_config.TextColumn("Lever", width="medium"),
            "pct": st.column_config.NumberColumn("% of WAC", min_value=0.0, max_value=100.0,
                                                 step=0.5, format="%.1f"),
            "basis": st.column_config.TextColumn("Basis", width="small"),
            "note": st.column_config.TextColumn("What it is", width="large"),
        },
    )
    levers = [{"label": r["lever"], "kind": "pct", "value": float(r["pct"])}
              for _, r in edited.iterrows() if r["include"]]

    result = model.gtn_waterfall(wac, levers)

    section_title(3, "The waterfall", "Each bar is a deduction from WAC. The last bar is what reaches the company.")
    tiles = st.columns(4)
    tiles[0].markdown(tile_html("Gross revenue at WAC", f"£{wac * patients / 1e6:,.1f}m",
                                f"{patients:,} patients × £{wac:,.0f}"), unsafe_allow_html=True)
    tiles[1].markdown(tile_html("Total deductions", f"£{result.gtn_pct:,.1f}%",
                                f"£{wac - result.net:,.0f} per patient", tone="negative"),
                      unsafe_allow_html=True)
    tiles[2].markdown(tile_html("Net per patient", f"£{result.net:,.0f}",
                                f"{result.net_pct:,.1f}% of WAC", tone="positive"), unsafe_allow_html=True)
    tiles[3].markdown(tile_html("Net revenue", f"£{result.net * patients / 1e6:,.1f}m",
                                f"lost £{(wac - result.net) * patients / 1e6:,.1f}m to discounts"),
                      unsafe_allow_html=True)
    st.plotly_chart(_waterfall_chart(result), use_container_width=True)

    section_title(4, "Read it like a payer", "The rebate is invisible to the pharmacy benefit, which is exactly why it exists.")
    if result.steps:
        worst = max(result.steps, key=lambda s: s.amount)
        st.markdown(
            f"The single largest deduction is **{worst.label}** at £{worst.amount:,.0f} per patient "
            f"({worst.amount / wac * 100:,.1f}% of WAC). A payer sees the WAC number at the pharmacy "
            f"counter, so a company can protect its list price and still compete on the £{result.net:,.0f} "
            f"it actually receives. That gap is what a gross-to-net model is for.")
    st.markdown(
        f"At £{result.net:,.0f} net per patient, a 0.4 QALY gain implies "
        f"£{result.net / 0.4:,.0f} per QALY if the price is spread over one year of therapy — "
        "which is why net price, not list price, decides whether a product clears an HTA threshold.")

    section_title(5, "Sensitivity: how much does one rebate point cost?",
                  "Commercial rebate held as the only lever, from 0% to 45%.")
    rows = []
    for pct in range(0, 46, 5):
        net = model.gtn_waterfall(wac, [{"label": "Rebate", "kind": "pct", "value": pct}]).net
        rows.append({"Commercial rebate (%)": pct, "Net per patient (£)": round(net),
                     "Net revenue (£m)": round(net * patients / 1e6, 1)})
    sensitivity = pd.DataFrame(rows)
    chart = go.Figure(go.Scatter(
        x=sensitivity["Commercial rebate (%)"], y=sensitivity["Net per patient (£)"],
        mode="lines+markers", line=dict(color=TEAL, width=3), marker=dict(size=7),
    ))
    chart.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), plot_bgcolor="white",
                        xaxis_title="Commercial rebate (% of WAC)", yaxis_title="Net per patient (£)",
                        yaxis=dict(gridcolor=BORDER), xaxis=dict(gridcolor=BORDER))
    st.plotly_chart(chart, use_container_width=True)
    st.dataframe(sensitivity, hide_index=True, use_container_width=True)

    with st.expander("Why defend list price at all? The interview answer"):
        st.markdown(
            "Because list price is what gets referenced. Medicaid best price, 340B ceiling price, "
            "international reference pricing and Part D negotiated prices are all built from list or "
            "average manufacturer price, not from the confidential rebate. Cutting list price gives away "
            "money permanently across every market; a confidential rebate is reversible, segment-specific "
            "and invisible to reference pricing. This is the trade-off that makes gross-to-net a strategy "
            "tool rather than an accounting exercise.")
        st.caption("Rates above are teaching defaults: statutory ones are labelled *published*, the rest are "
                   "assumptions to argue with. See the lever table for sources.")
