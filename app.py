import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ---------- Page Config & Custom CSS ----------
st.set_page_config(
    page_title="Market Access HTA Workbench",
    layout="wide",
    page_icon="💊",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    /* Modern clean theme */
    .stApp {
        background: linear-gradient(180deg, #f8fafc 0%, #eef2f7 100%);
    }
    .main-header {
        background: linear-gradient(90deg, #0f172a 0%, #1e3a8a 50%, #0e7490 100%);
        padding: 1.8rem 2rem;
        border-radius: 16px;
        color: white;
        margin-bottom: 1.5rem;
        box-shadow: 0 10px 25px -5px rgba(0,0,0,0.15);
    }
    .main-header h1 {
        margin: 0;
        font-size: 2.1rem;
        font-weight: 700;
    }
    .main-header p {
        margin: 0.4rem 0 0 0;
        opacity: 0.9;
        font-size: 1.05rem;
    }
    .card {
        background: white;
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        margin-bottom: 1rem;
        box-shadow: 0 4px 6px -1px rgba(0,0,0,0.07), 0 2px 4px -1px rgba(0,0,0,0.04);
        border: 1px solid #e2e8f0;
    }
    .mission-card {
        background: white;
        border-left: 5px solid #0e7490;
        border-radius: 10px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.8rem;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }
    .stSidebar {
        background-color: #0f172a;
    }
    .stSidebar .stRadio label {
        color: #e2e8f0 !important;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.6rem;
        color: #0e7490;
    }
    .stButton>button {
        border-radius: 8px;
        background: linear-gradient(90deg, #0e7490, #0891b2);
        color: white;
        border: none;
        font-weight: 600;
    }
    .stButton>button:hover {
        background: linear-gradient(90deg, #0f766e, #0e7490);
    }
    h2, h3 {
        color: #0f172a;
    }
    .stDataFrame {
        border-radius: 10px;
        overflow: hidden;
    }
</style>
""", unsafe_allow_html=True)

# ---------- Header ----------
st.markdown("""
<div class="main-header">
    <h1>💊 Market Access & HTA Strategy Workbench</h1>
    <p>Professional learning tool for HEOR & Market Access — Tirzepatide case across 9 markets</p>
</div>
""", unsafe_allow_html=True)

# ---------- Data (unchanged) ----------
COUNTRIES = [
    "US", "England (NICE)", "Scotland (SMC)", "Canada (CDA)",
    "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)",
    "Spain (CIPM)", "Ireland (NCPE)"
]

BASE_PRICES = {
    "US": 12000, "England (NICE)": 2500, "Scotland (SMC)": 2500,
    "Canada (CDA)": 4000, "France (HAS/CEPS)": 2800, "Germany (G-BA)": 2800,
    "Italy (AIFA)": 3000, "Spain (CIPM)": 2400, "Ireland (NCPE)": 2600
}

THRESHOLDS = {
    "US": {"low": 100000, "high": 150000, "currency": "USD", "note": "ICER value benchmark (not mandatory)"},
    "England (NICE)": {"low": 25000, "high": 35000, "currency": "GBP", "note": "From April 2026 (was 20-30k)"},
    "Scotland (SMC)": {"low": 25000, "high": 35000, "currency": "GBP", "note": "Aligned with NICE"},
    "Canada (CDA)": {"low": 50000, "high": 100000, "currency": "CAD", "note": "Implicit ~50k; higher for some"},
    "France (HAS/CEPS)": {"low": None, "high": None, "currency": "EUR", "note": "No fixed QALY threshold; negotiation"},
    "Germany (G-BA)": {"low": None, "high": None, "currency": "EUR", "note": "Added benefit + free pricing then negotiation"},
    "Italy (AIFA)": {"low": None, "high": None, "currency": "EUR", "note": "Negotiation + innovation status"},
    "Spain (CIPM)": {"low": None, "high": None, "currency": "EUR", "note": "No formal threshold; budget + value"},
    "Ireland (NCPE)": {"low": 20000, "high": 45000, "currency": "EUR", "note": "Historical range; decision multi-criteria"}
}

HTA_DATA = {
    "Market": COUNTRIES,
    "Obesity Reimbursement Status": [
        "Widely available commercially (high rebates)",
        "Recommended with funding variation / phased rollout",
        "Accepted with restriction (BMI ≥30 + comorbidity); phased implementation",
        "Reimburse with conditions (BMI ≥27 + prediabetes; cost reduction required)",
        "Reimbursed for severe obesity (BMI 40+ or 35+ comorbidity) from June 2026 — first EU country",
        "Not reimbursed (SHI exclusion for weight-loss indications)",
        "Class C — patient pays (obesity); reimbursed for T2D",
        "Not for pure obesity; recently funded for T2D + BMI ≥35",
        "NCPE: recommend if cost-effectiveness improved; under HSE review"
    ],
    "Primary Decision Metric": [
        "Cost-effectiveness + Budget Impact + Equity",
        "ICER/QALY + severity modifier",
        "ICER/QALY (aligned with NICE)",
        "Clinical value + ICER + budget impact",
        "ASMR / clinical benefit + price negotiation",
        "Added clinical benefit (AMNOG) over appropriate comparator",
        "Innovation status + MEAs + budget",
        "Clinical value + budget impact",
        "Cost-effectiveness + budget impact + therapeutic benefit"
    ],
    "Approx. Threshold / Benchmark": [
        "$100–150k / QALY (ICER)",
        "£25–35k / QALY (2026)",
        "£25–35k / QALY",
        "~CAD 50k / QALY (implicit)",
        "No fixed QALY threshold",
        "No QALY threshold",
        "No fixed threshold",
        "No fixed threshold",
        "~€20–45k historical"
    ],
    "Key Eligibility / Restrictions": [
        "Formulary tier, prior auth, high rebates",
        "BMI ≥35 + comorbidity; phased (~220k initially)",
        "BMI ≥30 + weight-related condition; phased",
        "BMI ≥27 + prediabetes; 5% weight loss for continuation",
        "BMI ≥40 or ≥35 + comorbidity; specialist Rx; time-limited initially",
        "Legal exclusion for obesity indication",
        "Patient-paid for obesity",
        "T2D + BMI ≥35 only (recent CIPM decision)",
        "Under review; strict criteria expected if approved"
    ]
}

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### 🧭 Navigation")
    module = st.radio(
        "Select Module",
        [
            "🏠 Home & Learning Path",
            "🎯 Missions / Practice Projects",
            "📋 HTA Comparator (9 Markets)",
            "💰 Price Threshold & ICER Calculator",
            "📊 BIM Simulator",
            "🌍 ERP Cascade Simulator",
            "🚀 Launch Sequencing Sketch",
            "🤖 Payer Objection Simulator"
        ],
        label_visibility="collapsed"
    )
    st.markdown("---")
    st.caption("Modern HEOR learning prototype\nAll inputs are editable.")

# ---------- Modules ----------
if module == "🏠 Home & Learning Path":
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.header("Core Pillars for Experienced HEOR")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("""
        **1. Thresholds & Decision Rules**  
        Know where QALY thresholds exist (NICE, CDA, ICER) and where they don’t (G-BA, HAS, AIFA).

        **2. Same Evidence → Different Access**  
        Map one clinical package onto 9 different payer systems.
        """)
    with col2:
        st.markdown("""
        **3. Near-term Affordability**  
        BIM / PMPM matters more than lifetime ICER for many payers.

        **4. Global Interdependence**  
        ERP cascades and launch sequencing can destroy value overnight.
        """)
    st.markdown('</div>', unsafe_allow_html=True)
    st.success("Start with the **Missions** module — each exercise uses the tools on the left.")

elif module == "🎯 Missions / Practice Projects":
    st.header("🎯 Practice Missions")
    st.write("Select a mission and work through it using the other modules.")

    missions = {
        "1. Defend a Global Price Corridor (Tirzepatide)": {
            "type": "Real + Simulated",
            "goal": "Propose a net price for England that still looks acceptable in Canada, France, and Germany after ERP effects.",
            "steps": [
                "Use the HTA Comparator to note eligibility differences.",
                "Use the ICER Calculator with an assumed 0.6–1.0 QALY gain.",
                "Run the ERP Cascade starting from your English price.",
                "Write a 5-bullet justification for the corridor."
            ],
            "public_source": "NICE TA1026, SMC2653, CDA Zepbound recommendation, French reimbursement orders (2026)"
        },
        "2. Build a 3-Year BIM for a Restricted Population": {
            "type": "Realistic Hypothetical",
            "goal": "Show that a BMI ≥35 + comorbidity restriction keeps Year-1 PMPM under £0.15 in a 1-million-life plan.",
            "steps": [
                "Open BIM Simulator.",
                "Set covered lives = 1,000,000, prevalence ~30%, eligible % = 8–12%.",
                "Apply 30–40% discount and 10% cost offset.",
                "Screenshot the PMPM chart and note the sensitivity to uptake."
            ],
            "public_source": "Typical English obesity prevalence and NICE funding variation numbers"
        },
        "3. Compare Two Launch Sequences": {
            "type": "Simulated",
            "goal": "Show why launching in France before Germany can be risky (or advantageous) under ERP.",
            "steps": [
                "Use Launch Sequencing Sketch.",
                "Run ERP twice: once France-first, once Germany-first.",
                "Quantify the price erosion difference."
            ],
            "public_source": "France is referenced by ~19 countries; Germany often among lowest in MFN baskets"
        },
        "4. Extract Assumptions from a Real HTA Report": {
            "type": "Real Public Document",
            "goal": "Read one public report and list the 5 most important modelling assumptions that drove the decision.",
            "steps": [
                "Download NICE TA1026 or SMC Detailed Advice Document or CDA Zepbound final recommendation.",
                "Identify: comparator, utility values, weight-regain assumption, discount rate, time horizon.",
                "Note how each affected the ICER or recommendation."
            ],
            "public_source": "nice.org.uk, scottishmedicines.org.uk, cda-amc.ca"
        },
        "5. Design a Simple Outcomes-Based MEA": {
            "type": "Made-up but Realistic",
            "goal": "Propose a stopping rule + price-volume cap that would make a borderline ICER acceptable to NICE/SMC.",
            "steps": [
                "Assume base ICER = £38k/QALY.",
                "Propose: discontinue if <5% weight loss at 6 months (reduces average cost).",
                "Add a volume cap after 50,000 patients.",
                "Recalculate approximate effective net price."
            ],
            "public_source": "Common in GLP-1 and oncology MEAs (e.g., NICE and SMC practice)"
        },
        "6. One-Page Payer Value Brief": {
            "type": "Portfolio Piece",
            "goal": "Produce a single-page brief that a non-technical payer director could read in 3 minutes.",
            "steps": [
                "Clinical claim (weight loss + comorbidities).",
                "Economic claim (ICER vs threshold after discount).",
                "Budget claim (PMPM under restriction).",
                "Proposed access conditions / MEA.",
                "Export or copy into a clean 1-pager."
            ],
            "public_source": "Standard industry deliverable for launch teams"
        },
        "7. Oncology: Defend CAR-T Pricing under Severity Modifier": {
            "type": "Realistic Hypothetical (Oncology)",
            "goal": "Show how NICE’s severity modifier (1.2x or 1.7x QALY weight) can bring a high list-price CAR-T below the £35k threshold after discount.",
            "steps": [
                "Assume 4.5 undiscounted QALYs gained, 70% of patients meet severity criteria.",
                "Use ICER Calculator with weighted QALYs.",
                "Test 40–60% confidential discount.",
                "Note residual budget-impact risk and propose a payment-by-results scheme."
            ],
            "public_source": "NICE severity modifier guidance; public CAR-T appraisals (e.g., Kymriah, Yescarta style cases)"
        },
        "8. Oncology: Comparator Choice & Indirect Comparison Challenge": {
            "type": "Realistic Hypothetical (Oncology)",
            "goal": "Anticipate a G-BA or HAS challenge on comparator appropriateness for a new PD-1 inhibitor.",
            "steps": [
                "Define the appropriate comparator in Germany (best supportive care vs active chemo).",
                "Draft the key objection a G-BA committee would raise.",
                "Propose the evidence package (ITC, RWE) you would prepare in advance."
            ],
            "public_source": "G-BA AMNOG practice; multiple public oncology appraisals"
        },
        "9. Gene Therapy ERP Cascade – High-Price One-Time Treatment": {
            "type": "Realistic Hypothetical (Gene Therapy)",
            "goal": "Model the price erosion risk when a $2.1M gene therapy launches first in the US, then Germany, then countries that reference Germany.",
            "steps": [
                "Set launch price in US at $2.1M (one-time).",
                "Run ERP Cascade with Germany, France, Italy, Spain, Canada in the basket.",
                "Test 'Lowest' vs 'Average of lowest 3' rules.",
                "Recommend a launch sequence and confidential net-price corridor."
            ],
            "public_source": "Public list prices of Zolgensma, Luxturna, and similar one-time gene therapies; ERP practice in Europe"
        },
        "10. Gene Therapy: Outcomes-Based Annuity vs Upfront Payment": {
            "type": "Made-up but Realistic (Gene Therapy)",
            "goal": "Design a 5-year outcomes-based annuity that keeps the effective annual cost acceptable while protecting manufacturer revenue.",
            "steps": [
                "Assume $2.0M list price, 80% 5-year response rate.",
                "Propose payments of $400k/year contingent on continued response.",
                "Calculate payer Year-1 cash outlay vs manufacturer expected revenue.",
                "Note residual risk if response rates are lower in real world."
            ],
            "public_source": "Real MEAs used for Zolgensma and other gene therapies in several European markets"
        }
    }

    selected_mission = st.selectbox("Choose a mission", list(missions.keys()))
    m = missions[selected_mission]

    st.markdown('<div class="mission-card">', unsafe_allow_html=True)
    st.subheader(selected_mission)
    st.write(f"**Type:** {m['type']}")
    st.write(f"**Goal:** {m['goal']}")
    st.write("**Steps:**")
    for i, step in enumerate(m["steps"], 1):
        st.write(f"{i}. {step}")
    st.caption(f"Public grounding: {m['public_source']}")
    st.markdown('</div>', unsafe_allow_html=True)

    st.info("Complete the mission using the other modules, then capture your conclusions below.")
    notes = st.text_area("Your working notes / conclusions", height=140)
    if st.button("Save notes (this session)"):
        st.success("Notes saved in this session. Copy them if you want to keep them.")

elif module == "📋 HTA Comparator (9 Markets)":
    st.header("HTA & Payer Archetype Comparator")
    st.write("Same clinical package → very different access outcomes.")
    df = pd.DataFrame(HTA_DATA)
    st.dataframe(df, use_container_width=True, height=480)
    st.caption("Sources: Public NICE TA1026, SMC, CDA-AMC, HAS/CEPS, G-BA practice, AIFA, CIPM, NCPE (2024–2026). Status is approximate.")

elif module == "💰 Price Threshold & ICER Calculator":
    st.header("Price Threshold & ICER Calculator")
    st.info("Compare a calculated ICER against country-specific benchmarks.")

    col1, col2 = st.columns(2)
    with col1:
        qaly_gain = st.number_input("Incremental QALYs (lifetime)", value=0.8, min_value=0.1, step=0.1)
        incr_cost = st.number_input("Incremental cost", value=20000, step=1000)
    with col2:
        selected = st.multiselect("Compare against", COUNTRIES, default=["England (NICE)", "Canada (CDA)", "US", "Ireland (NCPE)"])

    if qaly_gain > 0:
        icer = incr_cost / qaly_gain
        st.metric("Resulting ICER", f"{icer:,.0f}")

        results = []
        for c in selected:
            t = THRESHOLDS[c]
            if t["low"] is None:
                status = "Negotiation / no fixed threshold"
            elif icer <= t["low"]:
                status = "Likely cost-effective"
            elif icer <= t["high"]:
                status = "Borderline / other factors matter"
            else:
                status = "Likely above threshold"
            results.append({
                "Country": c,
                "Threshold range": f"{t['low'] or '—'} – {t['high'] or '—'} {t['currency']}",
                "ICER status": status,
                "Note": t["note"]
            })
        st.dataframe(pd.DataFrame(results), use_container_width=True)

elif module == "📊 BIM Simulator":
    st.header("Interactive Budget Impact Model")
    st.info("Near-term affordability focus. All inputs are editable.")

    country = st.selectbox("Market context", ["England (NICE)", "US", "Canada (CDA)", "France (HAS/CEPS)", "Other"])
    c1, c2, c3 = st.columns(3)
    with c1:
        covered_lives = st.number_input("Covered lives", value=1_000_000, step=100_000)
        prevalence = st.slider("Obesity prevalence (%)", 10.0, 40.0, 29.0)
    with c2:
        eligible_pct = st.slider("Eligible % of obese", 5.0, 40.0, 12.0)
        diagnosis_rate = st.slider("Treated rate (%)", 10.0, 70.0, 25.0)
    with c3:
        annual_cost = st.number_input("Annual net price", value=float(BASE_PRICES.get(country, 2500)), step=100.0)
        discount = st.slider("Confidential discount (%)", 0, 60, 25)

    y1_uptake = st.slider("Year 1 uptake (%)", 1.0, 40.0, 8.0)
    y3_uptake = st.slider("Year 3 uptake (%)", 5.0, 60.0, 30.0)
    cost_offset_pct = st.slider("Cost offset from avoided complications (%)", 0, 40, 10)

    net = annual_cost * (1 - discount / 100) * (1 - cost_offset_pct / 100)
    eligible = covered_lives * (prevalence / 100) * (eligible_pct / 100) * (diagnosis_rate / 100)

    years = [1, 2, 3]
    uptakes = np.linspace(y1_uptake, y3_uptake, 3) / 100
    patients = eligible * uptakes
    total = patients * net
    pmpm = total / covered_lives / 12

    df = pd.DataFrame({
        "Year": years,
        "Patients": patients.round(0),
        "Total Budget Impact": total.round(0),
        "PMPM": pmpm.round(4)
    })
    st.dataframe(df.style.format({"Total Budget Impact": "{:,.0f}", "PMPM": "{:.4f}"}))
    fig = px.bar(df, x="Year", y="PMPM", title="PMPM Budget Impact", color_discrete_sequence=["#0e7490"])
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

elif module == "🌍 ERP Cascade Simulator":
    st.header("External Reference Pricing Cascade")
    st.write("Illustrative only — real rules differ by country.")

    launch = st.selectbox("Price-setting country", COUNTRIES, index=1)
    launch_price = st.number_input("Net annual price in launch country", value=float(BASE_PRICES[launch]), step=100.0)
    basket = st.multiselect("Reference basket", COUNTRIES, default=["England (NICE)", "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)", "Spain (CIPM)"])
    rule = st.selectbox("Rule", ["Lowest", "Average of all", "Average of lowest 3"])

    available = {launch: launch_price}
    rows = []
    for c in basket:
        if c == launch:
            p = launch_price
        else:
            refs = [available.get(r, BASE_PRICES.get(r, 2500)) for r in basket]
            pool = refs + [launch_price]
            if rule == "Lowest":
                p = min(pool)
            elif rule == "Average of all":
                p = np.mean(pool)
            else:
                p = np.mean(sorted(pool)[:3])
        rows.append({"Country": c, "Resulting Price": round(p, 0), "vs Base": round(p - BASE_PRICES.get(c, 2500), 0)})
        available[c] = p

    df = pd.DataFrame(rows)
    st.dataframe(df)
    fig = px.bar(df, x="Country", y="Resulting Price", color_discrete_sequence=["#1e3a8a"])
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

elif module == "🚀 Launch Sequencing Sketch":
    st.header("Launch Sequencing Sketch")
    st.write("Heuristic ranking by willingness-to-pay proxy.")
    order = st.multiselect("Proposed launch order", COUNTRIES,
                           default=["US", "England (NICE)", "Canada (CDA)", "France (HAS/CEPS)", "Germany (G-BA)"])
    if order:
        rank = {c: (THRESHOLDS[c]["high"] or 50000) / 1000 for c in order}
        ranked = sorted(rank.items(), key=lambda x: x[1], reverse=True)
        st.dataframe(pd.DataFrame(ranked, columns=["Country", "WTP Proxy (k)"]))
        st.info("In real work also weigh reference-basket exposure, volume, competitive timing, and confidential net-price corridors.")

elif module == "🤖 Payer Objection Simulator":
    st.header("Payer Objection Simulator")
    value_prop = st.text_area("Paste value proposition / pricing justification", height=140,
                              placeholder="Tirzepatide delivers superior weight loss... cost-effective at £28k/QALY after discount...")
    if st.button("Generate objections") and value_prop:
        vp = value_prop.lower()
        objs = []
        if any(k in vp for k in ["qaly", "icer", "cost-effective"]):
            objs.append("**NICE/SMC-style:** Long-term extrapolation and weight-regain assumptions drive the ICER. Show one-way and PSA on utility gain and discontinuation.")
        if any(k in vp for k in ["weight", "loss", "surmount"]):
            objs.append("**G-BA / HAS-style:** Comparator appropriateness. Additional benefit vs semaglutide or intensive lifestyle not proven in head-to-head for the full population.")
        if any(k in vp for k in ["budget", "pmpm", "afford", "discount"]):
            objs.append("**Affordability:** Even with rebate, projected uptake exceeds annual budget cycle. Propose price-volume cap or outcomes-based stopping rule.")
        if not objs:
            objs.append("**General:** Uncertainty on durability, real-world adherence, and comparator relevance. Justify premium and propose MEA.")
        for o in objs:
            st.warning(o)

st.markdown("---")
st.caption("Modern interface · All calculations transparent and fully editable · Update with your own data")
