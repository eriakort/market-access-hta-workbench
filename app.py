import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import date
from pathlib import Path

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

# Illustrative annual LIST prices, in each market's LOCAL currency (see CURRENCY).
# ERP references public list prices; confidential discounts are applied separately.
BASE_PRICES = {
    "US": 12000, "England (NICE)": 2500, "Scotland (SMC)": 2500,
    "Canada (CDA)": 4000, "France (HAS/CEPS)": 2800, "Germany (G-BA)": 2800,
    "Italy (AIFA)": 3000, "Spain (CIPM)": 2400, "Ireland (NCPE)": 2600
}

# ---------- Currencies ----------
CURRENCY = {
    "US": "USD", "England (NICE)": "GBP", "Scotland (SMC)": "GBP",
    "Canada (CDA)": "CAD", "France (HAS/CEPS)": "EUR", "Germany (G-BA)": "EUR",
    "Italy (AIFA)": "EUR", "Spain (CIPM)": "EUR", "Ireland (NCPE)": "EUR"
}
CURRENCIES = ["EUR", "GBP", "USD", "CAD"]
REF_CURRENCY = "EUR"

# Default FX: units of currency per 1 EUR. Banque de France daily parities, 4 Dec 2026.
# Editable in the sidebar — update before relying on any converted figure.
FX_DEFAULTS = {"EUR": 1.0, "USD": 1.0801, "GBP": 0.8341, "CAD": 1.5412}
FX_SOURCE = "Banque de France daily parities, 4 Dec 2026 (ECB-based)"


def fx_rates():
    """Current FX table (units per 1 EUR), taking sidebar edits into account."""
    return {c: st.session_state.get(f"fx_{c}", FX_DEFAULTS[c]) for c in CURRENCIES}


def convert(amount, from_cur, to_cur):
    """Convert an amount between currencies via EUR."""
    if amount is None:
        return None
    fx = fx_rates()
    return amount / fx[from_cur] * fx[to_cur]


def fmt_money(amount, cur, decimals=0):
    if amount is None:
        return "—"
    return f"{amount:,.{decimals}f} {cur}"


# ---------- ERP rules (simplified teaching defaults, NOT a statement of current law) ----------
SHORT = {
    "US": "US", "England (NICE)": "ENG", "Scotland (SMC)": "SCO", "Canada (CDA)": "CAN",
    "France (HAS/CEPS)": "FRA", "Germany (G-BA)": "DEU", "Italy (AIFA)": "ITA",
    "Spain (CIPM)": "ESP", "Ireland (NCPE)": "IRL"
}
ERP_RULES = ["None (no ERP)", "Lowest", "Average", "Average of lowest 3", "Median"]
ERP_DEFAULTS = {
    "US": {"rule": "None (no ERP)", "basket": [],
           "note": "No statutory ERP. 2025 MFN commitments link some prices to other developed markets — not modelled."},
    "England (NICE)": {"rule": "None (no ERP)", "basket": [],
                       "note": "No ERP; value-based (NICE) + VPAG rebate."},
    "Scotland (SMC)": {"rule": "None (no ERP)", "basket": [],
                       "note": "No ERP; UK-wide list price."},
    "Canada (CDA)": {"rule": "Median", "basket": ["England (NICE)", "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)", "Spain (CIPM)"],
                     "note": "PMPRB uses an 11-country basket; rule simplified to median. Verify current PMPRB guidelines."},
    "France (HAS/CEPS)": {"rule": "None (no ERP)", "basket": [],
                          "note": "CEPS negotiates. For high ASMR, EU prices act as a price FLOOR (not modelled). Verify."},
    "Germany (G-BA)": {"rule": "Average", "basket": ["England (NICE)", "France (HAS/CEPS)", "Italy (AIFA)", "Spain (CIPM)", "Ireland (NCPE)"],
                       "note": "European prices are one input to AMNOG negotiation alongside added benefit; simplified."},
    "Italy (AIFA)": {"rule": "Average", "basket": ["England (NICE)", "France (HAS/CEPS)", "Germany (G-BA)", "Spain (CIPM)"],
                     "note": "Foreign prices are one input to AIFA negotiation; simplified."},
    "Spain (CIPM)": {"rule": "Lowest", "basket": ["England (NICE)", "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)", "Ireland (NCPE)"],
                     "note": "EU prices considered in CIPM decisions; 'lowest' is a simplification."},
    "Ireland (NCPE)": {"rule": "Average", "basket": ["England (NICE)", "France (HAS/CEPS)", "Germany (G-BA)", "Italy (AIFA)", "Spain (CIPM)"],
                       "note": "Industry agreement uses an average of a wider EU basket; simplified. Verify."},
}


def apply_erp_rule(rule, prices):
    """Aggregate a list of reference prices (same currency) under an ERP rule."""
    if not prices or rule == "None (no ERP)":
        return None
    prices = sorted(prices)
    if rule == "Lowest":
        return prices[0]
    if rule == "Average":
        return float(np.mean(prices))
    if rule == "Average of lowest 3":
        return float(np.mean(prices[:3]))
    if rule == "Median":
        return float(np.median(prices))
    raise ValueError(f"Unknown ERP rule: {rule}")


def run_erp_cascade(order, targets, rules, baskets, fx, revision_rounds=0):
    """Sequential ERP cascade.

    order    : launch sequence (list of countries). Countries not in it never launch.
    targets  : {country: target list price in LOCAL currency}
    rules    : {country: ERP rule}
    baskets  : {country: [referenced countries]}
    fx       : {currency: units per 1 EUR}
    Only already-launched countries can be referenced. ERP acts as a ceiling:
    price = min(target, reference price). Revision rounds re-reference all
    launched prices simultaneously and only ratchet prices down.
    Returns (rows, history) where history[k] = {country: local price} after round k.
    """
    def to_eur(p, c):
        return p / fx[CURRENCY[c]]

    def ref_price_local(c, current):
        refs = [r for r in baskets.get(c, []) if r != c and r in current]
        ref_eur = apply_erp_rule(rules.get(c, "None (no ERP)"), [to_eur(current[r], r) for r in refs])
        if ref_eur is None:
            return None, []
        return ref_eur * fx[CURRENCY[c]], refs

    current, launch_info = {}, {}
    for c in order:
        ref_local, refs = ref_price_local(c, current)
        price = targets[c] if ref_local is None else min(targets[c], ref_local)
        current[c] = price
        launch_info[c] = (price, refs, ref_local is not None and ref_local < targets[c])

    history = [dict(current)]
    for _ in range(revision_rounds):
        prev = dict(current)
        for c in order:
            ref_local, _ = ref_price_local(c, prev)
            if ref_local is not None:
                current[c] = min(prev[c], ref_local)
        history.append(dict(current))

    rows = []
    for i, c in enumerate(order, 1):
        launch_price, refs, bound = launch_info[c]
        final = current[c]
        rows.append({
            "Launch #": i,
            "Country": c,
            "Currency": CURRENCY[c],
            "Target list price (local)": round(targets[c], 0),
            "Price at launch (local)": round(launch_price, 0),
            "Final price (local)": round(final, 0),
            "Erosion vs target (%)": round((1 - final / targets[c]) * 100, 1) if targets[c] else 0.0,
            "Target (EUR)": round(to_eur(targets[c], c), 0),
            "Final (EUR)": round(to_eur(final, c), 0),
            "Referenced at launch": ", ".join(SHORT[r] for r in refs) or "—",
            "ERP binding at launch": "Yes" if bound else "No",
        })
    return rows, history

# ---------- Policy data (loaded from data/, with sources and verification dates) ----------
DATA_DIR = Path(__file__).parent / "data"
STALE_AFTER_DAYS = 180


def _data_signature(data_dir=DATA_DIR):
    """Cache key: folder + file modification times, so edits to the CSVs are picked up."""
    files = ("hta_markets.csv", "thresholds.csv")
    return str(data_dir), tuple((data_dir / f).stat().st_mtime_ns for f in files)


@st.cache_data
def load_policy_data(data_dir_str, mtimes_key):
    """Load and validate data/hta_markets.csv and data/thresholds.csv.

    Each row carries a source URL, the date the status refers to (status_as_of),
    the date it was last checked (last_verified) and a verified flag (yes/partial/no).
    """
    data_dir = Path(data_dir_str)
    markets = pd.read_csv(data_dir / "hta_markets.csv", dtype=str, keep_default_na=False)
    thr = pd.read_csv(data_dir / "thresholds.csv", dtype=str, keep_default_na=False)
    for name, df in [("hta_markets.csv", markets), ("thresholds.csv", thr)]:
        missing = set(COUNTRIES) - set(df["market"])
        extra = set(df["market"]) - set(COUNTRIES)
        if missing or extra:
            raise ValueError(f"{name}: markets must match COUNTRIES (missing {sorted(missing)}, unknown {sorted(extra)})")
        bad = set(df["verified"]) - {"yes", "partial", "no"}
        if bad:
            raise ValueError(f"{name}: 'verified' must be yes/partial/no, got {sorted(bad)}")
    bad_cur = set(thr["currency"]) - set(CURRENCIES)
    if bad_cur:
        raise ValueError(f"thresholds.csv: unknown currencies {sorted(bad_cur)}")
    return markets, thr


def verification_label(verified, last_verified, today=None):
    """Human-readable verification status, flagging stale or unverified rows."""
    if verified == "no" or not last_verified:
        return "⚠️ Not verified"
    today = today or date.today()
    age = (today - date.fromisoformat(last_verified)).days
    prefix = "✅" if verified == "yes" else "🟡 Partly verified"
    if age > STALE_AFTER_DAYS:
        return f"⚠️ Stale ({age} days)"
    return f"{prefix} {last_verified}" if verified == "yes" else f"{prefix} ({last_verified})"


MARKETS_DF, THRESHOLDS_DF = load_policy_data(*_data_signature())


def _to_int(v):
    return int(v) if v not in ("", None) else None


THRESHOLDS = {
    r["market"]: {
        "low": _to_int(r["low"]), "high": _to_int(r["high"]), "currency": r["currency"],
        "note": r["note"], "verified": verification_label(r["verified"], r["last_verified"]),
    }
    for _, r in THRESHOLDS_DF.iterrows()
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
    with st.expander("💱 Exchange rates (per 1 EUR)"):
        for cur in CURRENCIES:
            if cur == REF_CURRENCY:
                continue
            st.number_input(cur, min_value=0.0001, value=FX_DEFAULTS[cur],
                            step=0.01, format="%.4f", key=f"fx_{cur}")
        st.caption(f"Defaults: {FX_SOURCE}. Edit to test FX sensitivity.")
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
    df = MARKETS_DF.copy()
    df["Verification"] = [verification_label(v, d) for v, d in zip(df["verified"], df["last_verified"])]
    show_sources = st.toggle("Show sources and dates", value=True)
    cols = {
        "market": "Market",
        "obesity_reimbursement_status": "Obesity Reimbursement Status",
        "primary_decision_metric": "Primary Decision Metric",
        "threshold_benchmark": "Threshold / Benchmark",
        "eligibility_restrictions": "Key Eligibility / Restrictions",
    }
    if show_sources:
        cols.update({"status_as_of": "Status as of", "Verification": "Verification",
                     "source_title": "Source", "source_url": "Link"})
    view = df[list(cols)].rename(columns=cols)
    st.dataframe(
        view, hide_index=True, use_container_width=True, height=480,
        column_config={"Link": st.column_config.LinkColumn("Link", display_text="open")},
    )
    n_flag = sum(not lbl.startswith("✅") for lbl in df["Verification"])
    if n_flag:
        st.warning(f"{n_flag} row(s) are partly verified, unverified or older than {STALE_AFTER_DAYS} days — check before relying on them.")
    st.caption(
        "Data lives in data/hta_markets.csv and data/thresholds.csv. Update a row and its last_verified date "
        "together. Market access status changes quickly — treat every row as a starting point for your own check."
    )

elif module == "💰 Price Threshold & ICER Calculator":
    st.header("Price Threshold & ICER Calculator")
    st.info("Compare a calculated ICER against country-specific benchmarks.")

    col1, col2 = st.columns(2)
    with col1:
        qaly_gain = st.number_input("Incremental QALYs (lifetime)", value=0.8, min_value=0.1, step=0.1)
        input_cur = st.selectbox("Currency of incremental cost", CURRENCIES, index=CURRENCIES.index("GBP"))
        incr_cost = st.number_input(f"Incremental cost ({input_cur})", value=20000, step=1000)
    with col2:
        selected = st.multiselect("Compare against", COUNTRIES, default=["England (NICE)", "Canada (CDA)", "US", "Ireland (NCPE)"])

    if qaly_gain > 0:
        icer = incr_cost / qaly_gain
        st.metric("Resulting ICER", f"{icer:,.0f} {input_cur} / QALY")

        results = []
        for c in selected:
            t = THRESHOLDS[c]
            local_cur = t["currency"]
            icer_local = convert(icer, input_cur, local_cur)
            if t["low"] is None:
                status = "Negotiation / no fixed threshold"
            elif icer_local <= t["low"]:
                status = "Likely cost-effective"
            elif icer_local <= t["high"]:
                status = "Borderline / other factors matter"
            else:
                status = "Likely above threshold"
            if t["low"] is None:
                thr = "—"
            else:
                thr = f"{t['low']:,} – {t['high']:,} {local_cur}"
            results.append({
                "Country": c,
                "ICER in local currency": fmt_money(icer_local, local_cur),
                "Threshold range (local)": thr,
                "ICER status": status,
                "Note": t["note"],
                "Threshold verified": t["verified"],
            })
        st.dataframe(pd.DataFrame(results), use_container_width=True)
        st.caption(
            "ICER converted at market exchange rates (sidebar). HTA bodies judge costs in "
            "local currency and local unit costs, so in a real submission the incremental cost "
            "itself would differ by country — conversion only shows where one number lands."
        )

elif module == "📊 BIM Simulator":
    st.header("Interactive Budget Impact Model")
    st.info("Near-term affordability focus. All inputs are editable.")

    country = st.selectbox("Market context", ["England (NICE)", "US", "Canada (CDA)", "France (HAS/CEPS)", "Other"])
    cur = CURRENCY.get(country, REF_CURRENCY)
    c1, c2, c3 = st.columns(3)
    with c1:
        covered_lives = st.number_input("Covered lives", value=1_000_000, step=100_000)
        prevalence = st.slider("Obesity prevalence (%)", 10.0, 40.0, 29.0)
    with c2:
        eligible_pct = st.slider("Eligible % of obese", 5.0, 40.0, 12.0)
        diagnosis_rate = st.slider("Treated rate (%)", 10.0, 70.0, 25.0)
    with c3:
        list_price = st.number_input(f"Annual list price ({cur})", value=float(BASE_PRICES.get(country, 2500)),
                                     step=100.0, key=f"bim_list_{country}")
        discount = st.slider("Confidential discount off list (%)", 0, 60, 25)

    y1_uptake = st.slider("Year 1 uptake (%)", 1.0, 40.0, 8.0)
    y3_uptake = st.slider("Year 3 uptake (%)", 5.0, 60.0, 30.0)
    cost_offset_pct = st.slider("Cost offset from avoided complications (% of net drug cost)", 0, 40, 10)

    # Discount applied once, to the list price. Cost offset is a simplification
    # (no time lag, proportional to drug cost) — to be replaced in a later step.
    net_price = list_price * (1 - discount / 100)
    net = net_price * (1 - cost_offset_pct / 100)
    m1, m2 = st.columns(2)
    m1.metric("Net price per patient-year", fmt_money(net_price, cur))
    m2.metric("Net cost after offsets per patient-year", fmt_money(net, cur))
    eligible = covered_lives * (prevalence / 100) * (eligible_pct / 100) * (diagnosis_rate / 100)

    years = [1, 2, 3]
    uptakes = np.linspace(y1_uptake, y3_uptake, 3) / 100
    patients = eligible * uptakes
    total = patients * net
    pmpm = total / covered_lives / 12

    bi_col = f"Total Budget Impact ({cur})"
    pmpm_col = f"PMPM ({cur})"
    df = pd.DataFrame({
        "Year": years,
        "Patients": patients.round(0),
        bi_col: total.round(0),
        pmpm_col: pmpm.round(4)
    })
    st.dataframe(df.style.format({bi_col: "{:,.0f}", pmpm_col: "{:.4f}"}))
    fig = px.bar(df, x="Year", y=pmpm_col, title=f"PMPM Budget Impact ({cur})", color_discrete_sequence=["#0e7490"])
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

elif module == "🌍 ERP Cascade Simulator":
    st.header("External Reference Pricing Cascade")
    st.write(
        "Each country has its **own** reference basket and rule. Countries launch in the order you set; "
        "a country can only reference markets where the product has already launched. "
        "ERP acts as a ceiling on the target list price, and periodic revisions can only push prices down."
    )
    st.warning(
        "Default rules and baskets are simplified teaching assumptions, not a statement of current law. "
        "Edit them to match your own research. Prices are public **list** prices — confidential discounts "
        "do not propagate through ERP, which is why they exist."
    )

    st.subheader("1. Country rules & target list prices")
    rules_df = pd.DataFrame([
        {
            "Country": c,
            "Currency": CURRENCY[c],
            "Target list price": float(BASE_PRICES[c]),
            "ERP rule": ERP_DEFAULTS[c]["rule"],
            **{SHORT[r]: (r in ERP_DEFAULTS[c]["basket"]) for r in COUNTRIES},
            "Note": ERP_DEFAULTS[c]["note"],
        }
        for c in COUNTRIES
    ])
    edited = st.data_editor(
        rules_df,
        key="erp_rules",
        hide_index=True,
        use_container_width=True,
        disabled=["Country", "Currency", "Note"],
        column_config={
            "Target list price": st.column_config.NumberColumn("Target list price (local)", min_value=0.0, step=100.0, format="%.0f"),
            "ERP rule": st.column_config.SelectboxColumn("ERP rule", options=ERP_RULES, required=True),
            **{SHORT[r]: st.column_config.CheckboxColumn(SHORT[r], help=f"References {r}") for r in COUNTRIES},
        },
    )
    st.caption("Tick a column to add that market to the row country's basket. Self-references are ignored.")

    targets = dict(zip(edited["Country"], edited["Target list price"].astype(float)))
    rules = dict(zip(edited["Country"], edited["ERP rule"]))
    baskets = {
        row["Country"]: [r for r in COUNTRIES if bool(row[SHORT[r]]) and r != row["Country"]]
        for _, row in edited.iterrows()
    }

    st.subheader("2. Launch sequence")
    default_order = ["US", "England (NICE)", "Germany (G-BA)", "France (HAS/CEPS)", "Italy (AIFA)",
                     "Spain (CIPM)", "Canada (CDA)", "Ireland (NCPE)", "Scotland (SMC)"]
    order = st.multiselect("Launch order (selection order = launch order; remove and re-add to reorder)",
                           COUNTRIES, default=default_order, key="erp_order_a")
    rounds = st.slider("Price revision rounds after all launches", 0, 5, 1,
                       help="Each round, every ERP country re-references current prices in its basket (downward only).")
    compare = st.checkbox("Compare with an alternative launch order")
    order_b = []
    if compare:
        order_b = st.multiselect("Alternative launch order", COUNTRIES,
                                 default=["US", "Spain (CIPM)", "England (NICE)", "Germany (G-BA)", "France (HAS/CEPS)",
                                          "Italy (AIFA)", "Canada (CDA)", "Ireland (NCPE)", "Scotland (SMC)"],
                                 key="erp_order_b")

    fx = fx_rates()
    if order:
        rows_a, _ = run_erp_cascade(order, targets, rules, baskets, fx, rounds)
        df_a = pd.DataFrame(rows_a)

        st.subheader("3. Results")
        if compare and order_b:
            rows_b, _ = run_erp_cascade(order_b, targets, rules, baskets, fx, rounds)
            df_b = pd.DataFrame(rows_b)
            k1, k2, k3 = st.columns(3)
            k1.metric("Sequence A: mean erosion", f"{df_a['Erosion vs target (%)'].mean():.1f}%")
            k2.metric("Sequence B: mean erosion", f"{df_b['Erosion vs target (%)'].mean():.1f}%")
            k3.metric("Sum of final prices, B − A (EUR)",
                      f"{df_b['Final (EUR)'].sum() - df_a['Final (EUR)'].sum():,.0f}")
            st.caption("Unweighted by volume — a real comparison would weight each market by expected patients and launch timing.")
            tab_a, tab_b = st.tabs(["Sequence A", "Sequence B"])
            with tab_a:
                st.dataframe(df_a, hide_index=True, use_container_width=True)
            with tab_b:
                st.dataframe(df_b, hide_index=True, use_container_width=True)
        else:
            st.dataframe(df_a, hide_index=True, use_container_width=True)

        chart_df = df_a.melt(id_vars="Country", value_vars=["Target (EUR)", "Final (EUR)"],
                             var_name="Price", value_name="EUR")
        fig = px.bar(chart_df, x="Country", y="EUR", color="Price", barmode="group",
                     title="Target vs final list price, converted to EUR (sequence A)",
                     color_discrete_sequence=["#94a3b8", "#1e3a8a"])
        fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)
        st.caption(f"Converted at sidebar exchange rates (default: {FX_SOURCE}). "
                   "Exchange-rate moves alone can change reference prices — try editing them.")

elif module == "🚀 Launch Sequencing Sketch":
    st.header("Launch Sequencing Sketch")
    st.write("Heuristic ranking by willingness-to-pay proxy (upper threshold, converted to EUR).")
    st.caption("To test how launch order changes prices under ERP, use the ERP Cascade Simulator's sequence comparison.")
    order = st.multiselect("Proposed launch order", COUNTRIES,
                           default=["US", "England (NICE)", "Canada (CDA)", "France (HAS/CEPS)", "Germany (G-BA)"])
    if order:
        rows = []
        for c in order:
            t = THRESHOLDS[c]
            high_eur = convert(t["high"], t["currency"], "EUR") if t["high"] else None
            rows.append({
                "Country": c,
                "Upper threshold (local)": fmt_money(t["high"], t["currency"]),
                "WTP proxy (k EUR/QALY)": round(high_eur / 1000, 1) if high_eur else None,
            })
        ranked = pd.DataFrame(rows).sort_values("WTP proxy (k EUR/QALY)", ascending=False, na_position="last")
        st.dataframe(ranked, hide_index=True, use_container_width=True)
        st.caption("Markets with no explicit threshold are listed last, not ranked — their willingness to pay is set by negotiation.")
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
