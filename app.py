import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

st.set_page_config(page_title="Market Access HTA Workbench", layout="wide", page_icon="💊")

st.title("💊 Market Access & HTA Strategy Workbench")
st.caption("Learning prototype focused on **Tirzepatide (Mounjaro)** across US, UK, Germany, and Italy")

# Sidebar navigation
module = st.sidebar.radio(
    "Select Module",
    ["🏠 Home & Learning Path", "📊 BIM Simulator", "🌍 ERP Cascade Simulator", "📋 HTA Comparator", "🤖 Payer Objection Simulator"]
)

if module == "🏠 Home & Learning Path":
    st.header("Core Pillars of Market Access")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("1. HTA Frameworks")
        st.write("""
        - **NICE (UK)**: Cost-utility (QALY/ICER), severity modifier.
        - **G-BA/IQWiG (Germany)**: Added clinical benefit over appropriate comparator (AMNOG).
        - **HAS (France)**: SMR/ASMR clinical benefit.
        - **ICER (US)**: Cost-effectiveness + budget impact + equity.
        - **EU JCA**: Joint Clinical Assessment emerging.
        """)
        st.subheader("2. Pricing & Reimbursement")
        st.write("""
        - External Reference Pricing (ERP) cascades.
        - Internal reference pricing / tenders.
        - US: PBMs, formularies, rebates, Part D.
        - Confidential discounts (PAS in UK).
        """)
    with col2:
        st.subheader("3. Managed Entry Agreements")
        st.write("""
        - Financial: discounts, rebates, price-volume caps.
        - Outcomes-based: pay-for-performance, risk-sharing.
        - Coverage with evidence development.
        """)
        st.subheader("4. Value Communication & Evidence")
        st.write("""
        - Global Value Dossier (GVD), AMCP Dossier.
        - RWE, indirect comparisons (NMA).
        - Packaging models for payer audiences.
        """)

    st.success("**Practice task:** Pick one recent drug (this app uses tirzepatide), download real NICE/G-BA/ICER reports, and reverse-engineer the decisions using the modules below.")

elif module == "📊 BIM Simulator":
    st.header("Interactive Budget Impact Model (BIM) Simulator")
    st.info("Tirzepatide for obesity. Payers care about near-term affordability (PMPM), not just lifetime QALYs.")

    col1, col2 = st.columns(2)
    with col1:
        covered_lives = st.number_input("Total covered lives", value=1_000_000, step=100_000)
        prevalence = st.slider("Obesity prevalence (%)", 10.0, 40.0, 29.0)
        eligible_pct = st.slider("Eligible population % (e.g. BMI≥35 + comorbidity)", 5.0, 50.0, 15.0)
        diagnosis_rate = st.slider("Diagnosis / treated rate (%)", 10.0, 80.0, 30.0)
    with col2:
        annual_cost = st.number_input("Annual list price (£ or $)", value=2500, step=100)
        discount = st.slider("Confidential discount / rebate (%)", 0, 60, 30)
        year1_uptake = st.slider("Year 1 market share / uptake (%)", 1.0, 50.0, 10.0)
        year3_uptake = st.slider("Year 3 uptake (%)", 5.0, 80.0, 35.0)

    net_annual = annual_cost * (1 - discount / 100)
    eligible = covered_lives * (prevalence / 100) * (eligible_pct / 100) * (diagnosis_rate / 100)

    years = [1, 2, 3]
    uptakes = np.linspace(year1_uptake, year3_uptake, 3) / 100
    patients = eligible * uptakes
    total_cost = patients * net_annual
    pmpm = total_cost / covered_lives / 12

    df = pd.DataFrame({
        "Year": years,
        "Patients": patients.round(0),
        "Total Budget Impact": total_cost.round(0),
        "PMPM Impact": pmpm.round(4)
    })

    st.subheader("Results")
    st.dataframe(df.style.format({"Total Budget Impact": "£{:,.0f}", "PMPM Impact": "£{:.4f}"}))

    fig = px.bar(df, x="Year", y="PMPM Impact", title="Per-Member-Per-Month Budget Impact")
    st.plotly_chart(fig, use_container_width=True)

    st.caption("**Assumptions source:** UK obesity prevalence ~29% (NHS England). NICE TA1026 eligible population large; funding variation phased to ~220k patients initially due to budget impact. Net prices confidential.")

elif module == "🌍 ERP Cascade Simulator":
    st.header("External Reference Pricing (ERP) Cascade Simulator")
    st.write("Model how a low launch price in one country erodes revenue in referencing markets.")

    countries = ["US", "UK", "Germany", "France", "Italy", "Spain", "Canada", "Japan"]
    base_prices = {"US": 12000, "UK": 2500, "Germany": 2800, "France": 2400, "Italy": 2600, "Spain": 2200, "Canada": 4000, "Japan": 3500}

    launch_country = st.selectbox("Launch / price-setting country", countries, index=1)
    launch_price = st.number_input(f"Net price in {launch_country} (annual)", value=float(base_prices[launch_country]), step=100.0)

    basket = st.multiselect("Reference basket countries", countries, default=["UK", "Germany", "France", "Italy"])
    rule = st.selectbox("Pricing rule", ["Lowest in basket", "Average of all", "Average of lowest 3"])

    # Simple cascade: referencing countries take min/avg of available including launch
    results = []
    available_prices = {launch_country: launch_price}
    for c in basket:
        if c == launch_country:
            price = launch_price
        else:
            refs = [available_prices.get(r, base_prices.get(r, 2500)) for r in basket if r in available_prices or r != c]
            if not refs:
                price = base_prices.get(c, 2500)
            elif rule == "Lowest in basket":
                price = min(refs + [launch_price])
            elif rule == "Average of all":
                price = np.mean(refs + [launch_price])
            else:  # lowest 3
                sorted_p = sorted(refs + [launch_price])[:3]
                price = np.mean(sorted_p)
        results.append({"Country": c, "Resulting Price": round(price, 0), "Erosion vs Base": round(price - base_prices.get(c, 2500), 0)})
        available_prices[c] = price

    df_erp = pd.DataFrame(results)
    st.dataframe(df_erp)
    fig = px.bar(df_erp, x="Country", y="Resulting Price", title="ERP Cascade Prices")
    st.plotly_chart(fig, use_container_width=True)

    st.warning("Illustrative only. Real ERP rules vary (ex-factory vs public, exchange rates, revision frequency). Germany does not formally use ERP as main criterion.")

elif module == "📋 HTA Comparator":
    st.header("HTA Dossier & Payer Archetype Comparator")
    st.write("Same clinical package, different outcomes. Focus: Tirzepatide for obesity (SURMOUNT-1: ~15-20% weight loss).")

    data = {
        "Market": ["US (ICER / PBMs)", "UK (NICE TA1026)", "Germany (G-BA)", "Italy (AIFA)"],
        "Primary Metric": ["Cost-effectiveness + Budget Impact + Equity", "ICER / QALY + Severity", "Added clinical benefit (AMNOG)", "Innovation status + MEAs + Budget"],
        "Decision": ["Widely reimbursed (commercial)", "Recommended with funding variation (phased rollout)", "Not reimbursed for obesity (SHI exclusion)", "Class C – patient pays (obesity); reimbursed for T2D"],
        "Key Restrictions / Notes": [
            "Formulary tier, prior auth, high rebates",
            "BMI ≥35 + comorbidity; phased due to budget impact (~220k first years)",
            "Legal exclusion for weight-loss indications",
            "Nota AIFA 100 for diabetes only; obesity private ~€300-500/mo"
        ],
        "Typical MEA": ["Rebates, outcomes-based possible", "Confidential PAS discount", "Rare for this class", "Potential future risk-sharing"]
    }
    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)

    st.subheader("Clinical Endpoints Mapping (example)")
    st.write("""
    - **Primary:** % weight loss at 72 weeks (SURMOUNT-1).
    - **Secondary:** Cardiometabolic risk factors, QoL.
    - **NICE focus:** Cost/QALY vs lifestyle + comparators.
    - **G-BA focus:** Additional benefit vs appropriate comparator (often lifestyle or older GLP-1).
    - **US:** Real-world adherence, long-term outcomes, equity.
    """)

elif module == "🤖 Payer Objection Simulator":
    st.header("AI-style Payer Objection Simulator")
    st.write("Submit a value proposition. The simulator (rule-based prototype) generates common HTA committee objections.")

    value_prop = st.text_area(
        "Your value proposition / pricing justification",
        height=150,
        placeholder="e.g. Tirzepatide delivers superior 15-20% weight loss vs lifestyle, improving cardiometabolic outcomes and is cost-effective at £20-30k/QALY after discount..."
    )

    if st.button("Generate Payer Objections") and value_prop:
        objections = []
        vp_lower = value_prop.lower()

        if "qaly" in vp_lower or "cost-effective" in vp_lower:
            objections.append("**NICE-style:** Your ICER relies on immature long-term extrapolation. What happens if weight regain occurs after discontinuation? Sensitivity on utility gains from weight loss is high.")
        if "weight" in vp_lower or "loss" in vp_lower:
            objections.append("**G-BA-style:** Is the comparator appropriate? Additional benefit over semaglutide or intensive lifestyle is not clearly quantified in head-to-head. Single-arm or placebo data insufficient.")
        if "budget" in vp_lower or "afford" in vp_lower or "discount" in vp_lower:
            objections.append("**Payer affordability:** Even with 40% rebate, PMPM impact at projected uptake exceeds our annual budget cycle. Propose a price-volume cap or outcomes-based agreement with weight-loss stopping rule.")
        if "real-world" in vp_lower or "rwe" in vp_lower:
            objections.append("**Evidence gap:** Phase III trial populations exclude many real-world patients (comorbidities, adherence). Where is the RWE or planned coverage-with-evidence-development study?")
        if not objections:
            objections.append("**General:** Clinical evidence shows benefit but uncertainty remains on durability, long-term safety, and comparator relevance. Justify the price premium and propose a managed entry agreement.")

        st.subheader("Skeptical HTA Committee Feedback")
        for o in objections:
            st.warning(o)

        st.info("**Tip for interviews:** Always have a response ready for immature data, irrelevant comparator, and budget impact. Link back to transparent assumptions.")

st.sidebar.markdown("---")
st.sidebar.caption("Prototype for personal learning & interview demos. Data illustrative based on public HTA reports.")
