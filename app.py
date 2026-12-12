import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from datetime import date
from pathlib import Path

# User progress is loaded from the signed-in account after the auth gate.

# ---------- Modeling language preference ----------
if "model_language" not in st.session_state:
    st.session_state["model_language"] = "R"


# ---------- Big Projects (real-world HEOR scenarios) ----------
BIG_PROJECTS = {
    "1. Replicate & Critique a Published Obesity CEA": {
        "brief": "templates/projects/01_obesity_cea_brief.md",
        "category": "HEOR",
        "duration": "2–3 weeks",
        "real_world": "NICE TA1026 (tirzepatide) or similar public obesity appraisal",
        "goal": "Independently reconstruct the decision problem, build a simple model, and identify at least three assumptions that materially affect the ICER.",
        "understanding_focus": [
            "Why did the agency choose this comparator and time horizon?",
            "Which structural choice (half-cycle, tunnel states, weight regain) most changes the result?",
            "What evidence was missing or weak, and how did the committee handle it?"
        ],
        "steps": [
            "Download the public committee papers or final guidance.",
            "Reconstruct the decision problem (perspective, comparators, horizon, discount rate) before looking at the model.",
            "Build a simplified decision tree or Markov in your chosen language using the template.",
            "Run DSA on the three parameters you believe are most uncertain.",
            "Write a 1-page critique: three assumptions that could flip the decision and why."
        ]
    },
    "2. Oncology Partitioned Survival from Public Trial Data": {
        "brief": "templates/projects/02_oncology_ps_brief.md",
        "category": "HEOR",
        "duration": "2–4 weeks",
        "real_world": "Any published oncology trial with OS/PFS curves (e.g. public NICE or CADTH oncology appraisal)",
        "goal": "Extract survival data, fit simple curves, and build a partitioned survival model that a reviewer could audit.",
        "understanding_focus": [
            "Why partitioned survival is preferred over Markov for many oncology indications.",
            "How curve choice (exponential vs Weibull vs spline) changes long-term extrapolation.",
            "What the committee questioned about immature data or crossover."
        ],
        "steps": [
            "Obtain digitized or published KM data for OS and PFS.",
            "Fit at least two parametric curves and justify your base-case choice.",
            "Build a simple partitioned survival model (OS, PFS, ToT).",
            "Test the impact of different extrapolation assumptions on the ICER.",
            "Prepare a short defense of your structural and extrapolation choices."
        ]
    },
    "3. Budget Impact + Affordability Memo for a High-Cost Therapy": {
        "brief": "templates/projects/03_bim_memo_brief.md",
        "category": "HEOR + Market Access",
        "duration": "1–2 weeks",
        "real_world": "Gene therapy or CAR-T style one-time high-cost intervention",
        "goal": "Show that a favorable ICER can still create an unaffordable year-1 budget impact, and propose a practical access solution.",
        "understanding_focus": [
            "Difference between value (ICER) and affordability (BIM/PMPM).",
            "How uptake uncertainty and eligible population size drive year-1 impact.",
            "Why payers often require MEAs or phased access even when cost-effectiveness is acceptable."
        ],
        "steps": [
            "Use or adapt the BIM simulator with a high net price and low initial uptake.",
            "Create base, optimistic, and worst-case uptake scenarios.",
            "Calculate Year-1 and Year-3 PMPM.",
            "Write a 1-page memo to a fictional payer explaining the affordability risk and proposing one MEA or restriction.",
            "Quantify how your proposal changes the Year-1 PMPM."
        ]
    },
    "4. Multi-Market Price Corridor & Launch Sequence": {
        "category": "Market Access",
        "duration": "1–2 weeks",
        "real_world": "External reference pricing cascades (France, Germany, Canada, Spain, etc.)",
        "goal": "Design a launch sequence and net-price corridor that remains viable after ERP effects.",
        "understanding_focus": [
            "Which countries are price setters vs price takers.",
            "How confidential discounts interact with list-price referencing.",
            "Why launching in a low-price market first can destroy value elsewhere."
        ],
        "steps": [
            "Choose 4–5 markets and note their ERP rules (or simplified teaching rules in the app).",
            "Propose an England net price that supports an acceptable ICER.",
            "Run the ERP cascade under two different launch sequences.",
            "Quantify the price erosion difference.",
            "Recommend a sequence and corridor with a short justification.",
            "Sub-task: Test sensitivity to one confidential discount assumption.",
            "Sub-task: Identify which market is the binding constraint on the corridor."
        ],
        "template": "templates/markov_skeleton",
        "brief": "templates/projects/04_price_corridor_brief.md"
    },
    "5. Model Audit of a Published Evaluation": {
        "category": "HEOR",
        "duration": "1–2 weeks",
        "real_world": "Any public Excel model or detailed methods section from a NICE/CADTH appraisal",
        "goal": "Conduct a structured audit, document discrepancies, and re-estimate the ICER after corrections.",
        "understanding_focus": [
            "Which types of errors (structural vs parameter vs coding) most often change decisions?",
            "How do you prioritize findings for a reviewer?",
            "What documentation makes a model auditable?"
        ],
        "steps": [
            "Obtain the model or reconstruct key calculations from the public report.",
            "Trace every major formula or calculation back to its source input.",
            "Test extreme values (probabilities of 0 and 1, very large costs).",
            "Document at least three discrepancies or unclear assumptions in an audit log.",
            "Propose corrections and show the impact on the ICER.",
            "Sub-task: Classify each finding as structural, parameter, or implementation.",
            "Sub-task: Write a short summary a non-modeler could understand."
        ],
        "template": "templates/markov_skeleton",
        "brief": "templates/projects/05_model_audit_brief.md"
    }
}

# ---------- Training catalog (aligned with craft-based modeling curriculum) ----------
TRAINING_CATALOG = {
    "training": {
        "title": "Track A: New Graduate (Modeling Foundations)",
        "category": "HEOR",
        "description": "Build, fail, and rebuild decision trees and Markov models from first principles and real data.",
        "stages": [
            ("1", "Anatomy of a Decision Model — reconstruct the decision problem", "HEOR"),
            ("2", "Excel Decision Trees from First Principles", "HEOR"),
            ("3", "Markov Modeling with Real Trial Data", "HEOR"),
            ("4", "Probabilistic Sensitivity Analysis & Uncertainty", "HEOR"),
            ("5", "Capstone — Complete Model with Defense", "HEOR"),
        ]
    },
    "entrylevel": {
        "title": "Track B: Entry-Level Professional",
        "category": "HEOR",
        "description": "Move from model builder to model architect: validation, advanced structures, R, BIM, equity, AI validation.",
        "stages": [
            ("1", "Model Validation and Audit", "HEOR"),
            ("2", "Advanced Modeling Structures (DES, ID)", "HEOR"),
            ("3", "R for HEOR — Reproducible Code", "HEOR"),
            ("4", "Budget Impact and Affordability", "HEOR"),
            ("5", "Specialized Methods — Equity / DCEA", "HEOR"),
            ("6", "AI-Assisted Modeling & Human-in-the-Loop", "HEOR"),
        ]
    }
}

# ---------- Page Config & Custom CSS ----------
st.set_page_config(
    page_title="HEMA Workbench",
    layout="wide",
    page_icon="💊",
    initial_sidebar_state="expanded"
)

# ---------- Design system (see ma/ui.py) ----------
from ma import policy_quality  # noqa: E402
from ma.pages import interview as interview_page, radar as radar_page  # noqa: E402
from ma.pages import forecast as forecast_page, pricing as pricing_page  # noqa: E402
from ma.pages import mea as mea_page, us_gtn as us_gtn_page, itc as itc_page  # noqa: E402
from ma.pages import cem as cem_page  # noqa: E402
from ma.pages.model_workspace_ui import (
    apply_pending_workspace, collect_workspace_inputs, render_workspace_manager,
)  # noqa: E402
from ma.pages import payer_game as payer_game_page, critique as critique_page  # noqa: E402
from ma.pages.common import get_progress  # noqa: E402
from ma.ui import (  # noqa: E402
    inject_css, page_header, section_title, pill_html, tile_html, style_status,
)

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


# ---------- NICE severity modifier (methods manual 2022; unchanged by the 2026 threshold change) ----------
SEVERITY_WEIGHTS = [1.0, 1.2, 1.7]


def qaly_shortfall(gen_pop_qalys, current_care_qalys):
    """Absolute and proportional QALY shortfall (both inputs discounted at 3.5%)."""
    absolute = gen_pop_qalys - current_care_qalys
    proportional = absolute / gen_pop_qalys if gen_pop_qalys > 0 else 0.0
    return absolute, proportional


def severity_weight(absolute, proportional):
    """NICE QALY weight: the higher of the weights implied by AS and PS.

    x1.7 if PS >= 0.95 or AS >= 18; x1.2 if PS >= 0.85 or AS >= 12; else x1.0.
    """
    if proportional >= 0.95 or absolute >= 18:
        return 1.7
    if proportional >= 0.85 or absolute >= 12:
        return 1.2
    return 1.0


# ---------- Price-to-threshold solver ----------
def max_price_fraction(threshold, d_qalys, weight, drug_cost_list, other_costs):
    """Largest net/list price ratio at which ICER <= threshold.

    Incremental cost = drug_cost_list * f + other_costs, with QALYs weighted by `weight`.
    Solves drug_cost_list * f + other_costs = threshold * d_qalys * weight for f.
    Returns None if drug_cost_list <= 0 (price does not drive the ICER).
    A result <= 0 means not cost-effective even at a zero price; >= 1 means no discount needed.
    """
    if drug_cost_list <= 0:
        return None
    return (threshold * d_qalys * weight - other_costs) / drug_cost_list


def describe_required_discount(fraction):
    if fraction is None:
        return "—"
    if fraction <= 0:
        return "Not cost-effective at any price"
    if fraction >= 1:
        return "None needed"
    return f"{(1 - fraction) * 100:.1f}%"


# ---------- EU JCA: PICO consolidation and evidence-gap mapping ----------
COMPARATOR_EVIDENCE = ["Head-to-head RCT", "Indirect comparison feasible", "No comparative evidence"]
POPULATION_EVIDENCE = ["Full trial population / pre-specified subgroup", "Post-hoc subgroup", "Not studied"]
PICO_STATUSES = [
    "Direct evidence",
    "Direct, post-hoc subgroup",
    "Indirect comparison needed",
    "Indirect + post-hoc subgroup",
    "Evidence gap",
]


def _norm(text):
    return " ".join(str(text).split()).casefold()


def consolidate_picos(requests):
    """Merge Member State requests into unique population x comparator PICOs.

    requests: DataFrame with columns 'Member state', 'Population', 'Comparator'.
    Matching ignores case and extra spaces; the first spelling is kept.
    Rows with a blank population or comparator are ignored.
    Returns one row per PICO, most-requested first.
    """
    cols = ["PICO", "Population", "Comparator", "Requested by", "No. of Member States"]
    df = requests.copy()
    for c in ("Member state", "Population", "Comparator"):
        df[c] = df[c].fillna("").astype(str).str.strip()
    df = df[(df["Population"] != "") & (df["Comparator"] != "")]
    if df.empty:
        return pd.DataFrame(columns=cols)
    df["_p"] = df["Population"].map(_norm)
    df["_c"] = df["Comparator"].map(_norm)
    rows = []
    for (_, _), g in df.groupby(["_p", "_c"], sort=False):
        states = sorted({s for s in g["Member state"] if s})
        rows.append({
            "Population": g["Population"].iloc[0],
            "Comparator": g["Comparator"].iloc[0],
            "Requested by": ", ".join(states),
            "No. of Member States": len(states),
        })
    out = pd.DataFrame(rows).sort_values(["No. of Member States", "Population", "Comparator"],
                                         ascending=[False, True, True], kind="stable").reset_index(drop=True)
    out.insert(0, "PICO", [f"PICO {i}" for i in range(1, len(out) + 1)])
    return out[cols]


def classify_pico(comparator_evidence, population_evidence):
    """Evidence status of one PICO from what the evidence package holds."""
    if comparator_evidence == "No comparative evidence" or population_evidence == "Not studied":
        return "Evidence gap"
    post_hoc = population_evidence == "Post-hoc subgroup"
    if comparator_evidence == "Head-to-head RCT":
        return "Direct, post-hoc subgroup" if post_hoc else "Direct evidence"
    if comparator_evidence == "Indirect comparison feasible":
        return "Indirect + post-hoc subgroup" if post_hoc else "Indirect comparison needed"
    raise ValueError(f"Unknown comparator evidence: {comparator_evidence}")


def evidence_matrix(picos, comparator_evidence, population_evidence):
    """Add an evidence status to each PICO. Unlisted comparators/populations count as no evidence."""
    out = picos.copy()
    out["Comparator evidence"] = [comparator_evidence.get(_norm(c), "No comparative evidence") for c in out["Comparator"]]
    out["Population evidence"] = [population_evidence.get(_norm(p), "Not studied") for p in out["Population"]]
    out["Status"] = [classify_pico(c, p) for c, p in zip(out["Comparator evidence"], out["Population evidence"])]
    return out


def status_counts(matrix):
    counts = matrix["Status"].value_counts() if len(matrix) else pd.Series(dtype=int)
    return {s: int(counts.get(s, 0)) for s in PICO_STATUSES}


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
    policy_quality.validate_policy_datasets(markets, thr)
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



@st.cache_data
def load_jca_facts(path_str, mtime_ns):
    """Sourced JCA facts shown in the EU JCA module (data/jca_facts.csv)."""
    df = pd.read_csv(path_str, dtype=str, keep_default_na=False)
    required = {"topic", "fact", "source_title", "source_url", "last_verified"}
    if not required <= set(df.columns):
        raise ValueError(f"jca_facts.csv: missing columns {sorted(required - set(df.columns))}")
    return df


_JCA_PATH = DATA_DIR / "jca_facts.csv"
JCA_FACTS = load_jca_facts(str(_JCA_PATH), _JCA_PATH.stat().st_mtime_ns)

# ---------- Practice missions (used by Home and Missions) ----------
MISSIONS = {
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
            "In the ICER Calculator (GBP), assume 4.5 discounted incremental QALYs, £300,000 incremental drug cost at list price and £40,000 other incremental costs.",
            "Calculate severity from QALY shortfall: general-population QALYs 12, QALYs on current care 1.0. Which weight applies, and was it absolute or proportional shortfall that triggered it?",
            "Read off the discount needed to reach £35k/QALY with and without the modifier. How much list price does the modifier 'buy'?",
            "If only some patients are severe, NICE would expect them modelled as a separate subgroup — explain how that changes your pricing strategy.",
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
    },
    "11. EU JCA: Anticipate the PICOs Before They Find You": {
        "type": "Simulated (EU HTA Regulation)",
        "goal": "Predict the PICO scope for a new oncology medicine and show which questions your evidence can answer — before the 100-day dossier clock starts.",
        "steps": [
            "Open EU JCA & PICO Scoping and read 'JCA in brief' — especially what happened in the first JCA.",
            "In the simulator, keep the default requests and note how 12 requests became fewer PICOs. Which requests merged, and which almost merged but didn't?",
            "Add two plausible requests of your own (e.g. a biomarker subgroup or a different comparator) and see how the scope grows.",
            "Set the evidence package honestly. How many PICOs have direct evidence, how many need an indirect comparison, how many are gaps?",
            "Write a one-page JCA evidence plan: indirect comparisons to start now, gaps you will acknowledge, and the Member States most exposed to each gap.",
            "Link back to Mission 8: how would the G-BA comparator challenge look once a JCA report exists?"
        ],
        "public_source": "Implementing Regulation (EU) 2024/1381; first JCA report (tovorafenib, 2026); published PICO simulations"
    }
}

# ---------- Sidebar ----------
# One radio drives navigation; ma.ui draws it as grouped nav items, with the
# group labels generated from MODULE_GROUPS (so adding a module needs no CSS edit).
from ma.pages import artefacts as artefacts_page
from ma.pages import dossier_workflow as dossier_workflow_page
from ma.pages import competency as competency_page
from ma.pages import professional_development as professional_development_page
from ma.pages import kpi as kpi_page
from ma.pages import coverage as coverage_page
from ma.pages import dashboard as dashboard_page
from ma.pages import gtn as gtn_page
from ma.pages import markov as markov_page
from ma.pages import audit as audit_page
from ma.pages import evidence as evidence_page
from ma.pages import rwe as rwe_page
from ma.pages import submission as submission_page
from ma.pages import negotiation as negotiation_page
from ma.pages import country_access as country_access_page
from ma.pages import psa as psa_page
from ma.pages import jca_planner as jca_planner_page
from ma.pages import evidence_synthesis as evidence_synthesis_page
from ma.pages import launch_readiness as launch_readiness_page
from ma.pages import portfolio_scenario as portfolio_scenario_page
from ma.pages import objection_tracker as objection_tracker_page
from ma.pages import academy as academy_page
from ma.pages import projects as projects_page
from ma.pages import partitioned_survival as partitioned_survival_page
from ma.pages import external_survival_validation as external_survival_validation_page
from ma.pages import competing_risks as competing_risks_page
from ma.pages import competing_risks_comparison as competing_risks_comparison_page
from ma.pages import adjusted_competing_risks as adjusted_competing_risks_page
from ma.pages import multistate as multistate_page
from ma.pages import survival_estimands as survival_estimands_page

MODULE_GROUPS = [
    ("Learn", ["home", "academy", "training", "entrylevel", "bigprojects", "progress", "missions", "interview", "radar"]),
    ("Analyse", ["hta", "icer", "cem", "psa", "markov", "partitioned_survival", "external_survival_validation", "competing_risks", "competing_risks_comparison", "adjusted_competing_risks", "multistate", "survival_estimands", "audit", "evidence", "rwe", "submission", "country_access", "bim",
                 "forecast", "erp", "launch", "portfolio_scenario"]),
    ("Access & pricing", ["coverage", "gtn", "usgtn", "pricing", "mea", "negotiation"]),
    ("Europe", ["jca", "jca_planner", "itc", "synthesis"]),
    ("Practise", ["artefacts", "objections", "payergame", "critique", "dashboard", "competency", "professional_development", "kpi", "dossier_workflow", "objection_tracker"]),
]
MODULE_LABELS = {
    "home": "Home & learning path",
    "academy": "HEOR Academy · modelling curriculum",
    "training": "Training path: modeling foundations",
    "entrylevel": "Entry-level track",
    "bigprojects": "Big projects",
    "progress": "My progress",
    "missions": "Missions",
    "interview": "Interview prep",
    "radar": "Policy radar",
    "hta": "HTA comparator",
    "icer": "Price & ICER",
    "cem": "Cost-effectiveness model",
    "psa": "Uncertainty (PSA)",
    "markov": "Markov cohort model",
    "partitioned_survival": "Oncology partitioned survival",
    "external_survival_validation": "External survival validation",
    "competing_risks": "Competing-risks analysis",
    "competing_risks_comparison": "Comparative competing risks",
    "adjusted_competing_risks": "Adjusted competing-risks regression",
    "multistate": "Multi-state economic model",
    "survival_estimands": "RMST & survival estimands",
    "audit": "Model audit",
    "evidence": "Evidence synthesis",
    "rwe": "Real-world evidence",
    "submission": "Submission writing",
    "country_access": "Country access pathways",
    "bim": "Budget impact",
    "forecast": "Market sizing & forecast",
    "pricing": "Pricing rules lab",
    "mea": "Agreement designer",
    "usgtn": "US gross-to-net (channels)",
    "itc": "Indirect comparison",
    "payergame": "Payer negotiation game",
    "critique": "Critique the submission",
    "erp": "Price referencing (ERP)",
    "launch": "Launch readiness & sequencing",
    "portfolio_scenario": "Integrated portfolio planner",
    "coverage": "US coverage & UTM",
    "gtn": "Gross-to-net",
    "negotiation": "Negotiation simulator",
    "jca": "EU JCA & PICO scoping",
    "jca_planner": "PICO evidence planner",
    "synthesis": "Evidence synthesis lab",
    "artefacts": "Dossier builder",
    "dossier_workflow": "Evidence-to-submission workflow",
    "objections": "Payer objections",
    "objection_tracker": "HTA committee response tracker",
    "dashboard": "Capability map",
    "competency": "Competency self-assessment",
    "professional_development": "Professional development",
    "kpi": "Access KPI dashboard",
}
MODULES = {key: MODULE_LABELS[key] for _, keys in MODULE_GROUPS for key in keys}
st.session_state["module_labels"] = MODULE_LABELS
inject_css(MODULE_GROUPS)

from ma.auth import require_authenticated_user
from ma.account_data import save_user_progress

# AppTest and pure-function imports run without a Streamlit server. The deployed
# app always has a runtime and therefore always enforces the account gate.
authenticated_user = require_authenticated_user() if st.runtime.exists() else None
if not st.runtime.exists():
    # Pure imports used by tests and documentation tooling have no authenticated
    # browser session; keep their in-memory defaults isolated from production.
    from ma.progress import empty_progress
    _import_progress = empty_progress()
    _import_progress.update({"training": set(), "entry": set(), "academy_completed": set()})
    st.session_state.setdefault("persistent_progress", _import_progress)
    st.session_state.setdefault("academy_completed", set())
    st.session_state.setdefault("heor_project_workspaces", {})


def save_progress(progress):
    """Persist progress through the current user's JWT and database RLS."""
    try:
        save_user_progress(progress)
        return True
    except Exception as exc:
        st.error(f"Progress could not be saved to your account: {exc}")
        return False





def go_to(key, mission=None):
    """Button callback: switch module (and optionally pick a mission)."""
    st.session_state["nav"] = key
    if mission:
        st.session_state["mission_select"] = mission


with st.sidebar:
    st.markdown(
        '<div class="ma-brand"><span class="ma-brand-mark">'
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 17l5-5 4 4 8-8"></path>'
        '<path d="M15 8h5v5"></path></svg></span><span><div class="ma-brand-name">HEMA Workbench</div>'
        '<div class="ma-brand-sub">HEOR → Market Access</div></span></div>',
        unsafe_allow_html=True,
    )
    # Collapsible groups: one expander per MODULE_GROUPS entry, its pages as buttons.
    # The current page lives in st.session_state["nav"] (not a widget key), so
    # go_to() and other page links can set it from anywhere.
    # The page is mirrored in the URL (?page=<key>), so a browser refresh, a bookmark or a
    # shared link reopens the same page. A refresh starts a new session, so on the first
    # run the URL decides; after that the session decides and the URL follows it.
    if "nav" not in st.session_state and st.query_params.get("page") in MODULES:
        st.session_state["nav"] = st.query_params["page"]
    if st.session_state.get("nav") not in MODULES:
        st.session_state["nav"] = next(iter(MODULES))
    module = st.session_state["nav"]
    if st.query_params.get("page") != module:
        st.query_params["page"] = module
    with st.container(key="ma_nav"):  # the key adds the CSS class st-key-ma_nav used by ma/ui.py
        for group, keys in MODULE_GROUPS:
            with st.expander(group, expanded=module in keys):
                for key in keys:
                    st.button(MODULE_LABELS[key], key=f"nav_{key}", on_click=go_to, args=(key,),
                              type="primary" if key == module else "secondary", use_container_width=True)
    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    with st.expander("Exchange rates (per €1)"):
        for cur in CURRENCIES:
            if cur == REF_CURRENCY:
                continue
            st.number_input(cur, min_value=0.0001, value=FX_DEFAULTS[cur],
                            step=0.01, format="%.4f", key=f"fx_{cur}")
        st.caption(f"Defaults: {FX_SOURCE}. Edit to test FX sensitivity.")
    _fx = fx_rates()
    _last = date.fromisoformat(max(MARKETS_DF["last_verified"]))
    st.markdown(
        f'<div class="ma-side-note">GBP {_fx["GBP"]:.4f} · USD {_fx["USD"]:.4f} · CAD {_fx["CAD"]:.4f}<br>'
        f'Policy data last verified {_last.day} {_last.strftime("%b %Y")} · all inputs editable</div>',
        unsafe_allow_html=True,
    )

# ---------- Modules ----------
# Which modules this session has opened — the capability map scores exposure from this.
st.session_state.setdefault("visited", set()).add(module)

if module == "home":
    page_header(
        "HEMA Workbench", "Practise market access the way payers decide",
        "Tirzepatide across nine markets, plus an EU oncology JCA case. Every input is editable, and every "
        "policy fact carries its source and the date it was checked.", hero=True)
    b1, b2, _ = st.columns([1, 1.25, 3])
    b1.button("Start a mission", type="primary", on_click=go_to, args=("missions",), use_container_width=True)
    b2.button("Open HTA comparator", on_click=go_to, args=("hta",), use_container_width=True)

elif module == "academy":
    academy_page.render()

elif module == "training":
    page_header("Learn · Training Path", "Modeling foundations",
                "Progressive practical training. Most stages build HEOR modeling skills; later stages add Market Access application.")
    st.info("🔵 Primarily **HEOR** modeling skills. Stages 4, 9 and 10 also cover **Market Access** application.")
    # Language preference
    lang = st.selectbox(
        "Preferred modeling language",
        ["R", "Python", "Excel / VBA"],
        index=["R", "Python", "Excel / VBA"].index(st.session_state.get("model_language", "R")),
        key="lang_selector"
    )
    st.session_state["model_language"] = lang
    st.caption(f"Exercises below will show examples and tasks for **{lang}**.")
    # ----- Downloadable starter templates -----
    st.markdown("---")
    st.subheader("Download starter template")
    lang = st.session_state.get("model_language", "R")
    template_map = {
        "R": ("templates/markov_skeleton.R", "markov_skeleton.R", "text/plain"),
        "Python": ("templates/markov_skeleton.py", "markov_skeleton.py", "text/plain"),
        "Excel / VBA": ("templates/markov_skeleton.xlsx", "markov_skeleton.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    }
    path, filename, mime = template_map.get(lang, template_map["R"])
    try:
        with open(path, "rb") as f:
            data = f.read()
        st.download_button(
            label=f"Download {lang} Markov skeleton",
            data=data,
            file_name=filename,
            mime=mime,
            key=f"dl_training_{lang}"
        )
        st.caption("Teaching template with comments. Replace the example numbers with your trial data.")
    except FileNotFoundError:
        st.warning("Template file not found. Make sure the templates/ folder is present.")

    # ----- Downloadable starter templates -----
    st.markdown("---")
    st.subheader("Download starter template")
    lang = st.session_state.get("model_language", "R")
    template_map = {
        "R": ("templates/markov_skeleton.R", "markov_skeleton.R", "text/plain"),
        "Python": ("templates/markov_skeleton.py", "markov_skeleton.py", "text/plain"),
        "Excel / VBA": ("templates/markov_skeleton.xlsx", "markov_skeleton.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    }
    path, filename, mime = template_map.get(lang, template_map["R"])
    try:
        with open(path, "rb") as f:
            data = f.read()
        st.download_button(
            label=f"Download {lang} Markov skeleton",
            data=data,
            file_name=filename,
            mime=mime,
            key=f"dl_entry_{lang}"
        )
        st.caption("Teaching template with comments. Replace the example numbers with your trial data.")
    except FileNotFoundError:
        st.warning("Template file not found. Make sure the templates/ folder is present.")



    # Progress tracking (persistent)
    progress = st.session_state["persistent_progress"]
    completed = progress["training"]
    total_stages = 10
    st.progress(len(completed) / total_stages)
    st.caption(f"Progress: {len(completed)} / {total_stages} stages completed (saved)")

    stage = st.selectbox("Select module", [
        "1. Anatomy of a Decision Model",
        "2. Excel Decision Trees from First Principles",
        "3. Markov Modeling with Real Trial Data",
        "4. Probabilistic Sensitivity Analysis & Uncertainty",
        "5. Capstone — Complete Model with Defense"
    ])
    if stage.startswith("1"):
        st.subheader("Module 1: Anatomy of a Decision Model")
        st.write("""**Philosophy:** Articulate *why* the model exists before touching a spreadsheet.
**Exercise:** Reconstruct the decision problem from a published HTA (e.g. NICE TA).
Define: perspective, comparators, time horizon, discount rate, and health states *without* looking at the model structure.
Then compare to the actual submission.""")
        st.checkbox("I defined the perspective and comparators", key="a1")
        st.checkbox("I specified time horizon and discount rate", key="a2")
        st.checkbox("I listed health states and justified them", key="a3")
        st.text_area("Where did your reconstruction differ from the published approach?", height=100, key="a_notes")
        st.info("Modeling is a communicative act, not just math. Structural choices must be defensible before parameters are entered.")
    elif stage.startswith("2"):
        st.subheader("Module 2: Excel Decision Trees from First Principles")
        st.write("""**Exercise:** Build a decision tree from a one-page clinical vignette with raw probabilities and costs.
Constraint: every formula must be visible and auditable on a separate audit sheet.
Trainer introduces deliberate errors; you find and fix them.""")
        st.checkbox("Built tree from scratch (no template)", key="a2a")
        st.checkbox("Created visible audit sheet", key="a2b")
        st.checkbox("Found and fixed planted errors", key="a2c")
        st.text_area("What errors did you catch and how?", height=80, key="a2_notes")
        st.info("Fluency in auditable Excel is non-negotiable before moving to R.")
    elif stage.startswith("3"):
        st.subheader("Module 3: Markov Modeling with Real Trial Data")
        st.write("""**Exercise:** From a published trial (survival curves + HRQoL):
(a) Extract transition probabilities,
(b) Justify health state structure,
(c) Build cohort Markov in Excel,
(d) Run DSA on the three most uncertain parameters.
Present structure to a “clinical reviewer” *before* building.""")
        st.checkbox("Extracted transitions from trial data", key="a3a")
        st.checkbox("Defended health states before building", key="a3b")
        st.checkbox("Completed DSA on top 3 parameters", key="a3c")
        st.text_area("Key structural choices and why", height=80, key="a3_notes")
        st.info("Most model rejections happen at the structural level, not parameters.")
    elif stage.startswith("4"):
        st.subheader("Module 4: Probabilistic Sensitivity Analysis & Uncertainty")
        st.write("""**Exercise:** Implement PSA (Monte Carlo) on your Markov model.
Specify distributions with written justification.
Produce CEAC and write a one-page interpretation for a non-technical decision-maker.""")
        st.checkbox("Specified and justified distributions", key="a4a")
        st.checkbox("Generated CEAC", key="a4b")
        st.checkbox("Wrote non-technical interpretation", key="a4c")
        st.text_area("Distribution choices and rationale", height=80, key="a4_notes")
        st.info("Interpreting PSA correctly matters more than just running it.")
    elif stage.startswith("5"):
        st.subheader("Module 5: Capstone — Complete Model with Defense")
        st.write("""**Exercise:** Replicate a published economic evaluation, then critique it.
Identify ≥3 methodological weaknesses.
Deliverables: working Excel model, technical report (ISPOR style), 20-min presentation + Q&A as payer reviewer.""")
        st.checkbox("Replicated a published model", key="a5a")
        st.checkbox("Wrote critique with ≥3 weaknesses", key="a5b")
        st.checkbox("Prepared defense presentation", key="a5c")
        st.text_area("Capstone notes / key judgment calls", height=100, key="a5_notes")
        st.info("This simulates the real work product of an entry-level HEOR analyst.")
    # ----- Interactive widgets -----
    if stage.startswith("2"):
        st.subheader("Interactive Decision Tree Builder")
        col1, col2 = st.columns(2)
        with col1:
            p_test = st.slider("Probability of positive test", 0.0, 1.0, 0.3, 0.05)
            cost_test = st.number_input("Cost of test", 0, 500, 50)
            p_disease = st.slider("Prevalence of disease", 0.0, 1.0, 0.1, 0.01)
        with col2:
            cost_treat = st.number_input("Cost of treatment if positive", 0, 2000, 200)
            benefit = st.number_input("QALY gain if treated correctly", 0.0, 1.0, 0.05, 0.01)
        # Simple expected value
        expected_cost = p_test * cost_test + p_disease * p_test * cost_treat
        expected_qaly = p_disease * p_test * benefit
        st.metric("Expected cost", f"{expected_cost:.1f}")
        st.metric("Expected QALY gain", f"{expected_qaly:.3f}")
        if expected_qaly > 0:
            st.metric("Simple ICER", f"{expected_cost/expected_qaly:,.0f}")
        st.caption("Build the full tree in Excel; use this to check your expected-value logic.")

    if stage.startswith("3"):
        st.subheader("Interactive Markov Sketch")
        st.write("Simple 3-state cohort (Healthy → Sick → Dead)")
        t1 = st.slider("Healthy → Sick (per cycle)", 0.0, 0.5, 0.1, 0.01)
        t2 = st.slider("Sick → Dead (per cycle)", 0.0, 0.5, 0.15, 0.01)
        util_h = st.slider("Utility Healthy", 0.5, 1.0, 0.9, 0.05)
        util_s = st.slider("Utility Sick", 0.0, 1.0, 0.6, 0.05)
        cycles = st.slider("Cycles", 5, 30, 10)
        # Very simple cohort simulation
        h, s, d = 1.0, 0.0, 0.0
        total_qaly = 0.0
        for _ in range(cycles):
            total_qaly += h * util_h + s * util_s
            new_s = h * t1
            new_d = s * t2
            h = h * (1 - t1)
            s = s * (1 - t2) + new_s
            d = d + new_d
        st.metric("Total QALYs (undiscounted)", f"{total_qaly:.2f}")
        st.caption("This is a teaching sketch only. Build the full matrix model in Excel or R.")

    if stage.startswith("4"):
        st.subheader("PSA Distribution Chooser")
        param = st.selectbox("Parameter type", ["Probability", "Cost", "Utility", "Relative risk"])
        if param == "Probability":
            st.info("Recommended: Beta distribution (bounded 0–1)")
            a = st.number_input("Alpha", 1.0, 100.0, 20.0)
            b = st.number_input("Beta", 1.0, 100.0, 80.0)
            st.write(f"Mean ≈ {a/(a+b):.3f}")
        elif param == "Cost":
            st.info("Recommended: Gamma distribution (positive, right-skewed)")
            mean = st.number_input("Mean cost", 100, 10000, 1500)
            st.write("Use shape/scale so mean matches your estimate.")
        else:
            st.info("Utility often Beta; relative risks often log-normal.")
        st.caption("Always justify the distribution choice in writing for the reviewer.")
    # ----- Advanced interactive widgets (training path) -----
    if stage.startswith("3"):
        st.subheader("Full Matrix Markov (3-state)")
        st.write("Transition matrix (rows sum to 1)")
        c1, c2, c3 = st.columns(3)
        with c1:
            h_h = st.slider("Healthy→Healthy", 0.0, 1.0, 0.85, 0.01, key="mh_h")
            h_s = st.slider("Healthy→Sick", 0.0, 1.0, 0.10, 0.01, key="mh_s")
            h_d = max(0.0, 1.0 - h_h - h_s)
            st.caption(f"Healthy→Dead: {h_d:.2f}")
        with c2:
            s_h = st.slider("Sick→Healthy", 0.0, 1.0, 0.05, 0.01, key="ms_h")
            s_s = st.slider("Sick→Sick", 0.0, 1.0, 0.70, 0.01, key="ms_s")
            s_d = max(0.0, 1.0 - s_h - s_s)
            st.caption(f"Sick→Dead: {s_d:.2f}")
        with c3:
            st.write("Dead is absorbing")
            st.caption("Dead→Dead: 1.00")
        cycles = st.slider("Cycles", 5, 40, 15, key="m_cycles")
        # Simple cohort
        state = np.array([1.0, 0.0, 0.0])
        trans = np.array([
            [h_h, h_s, h_d],
            [s_h, s_s, s_d],
            [0.0, 0.0, 1.0]
        ])
        util = np.array([0.9, 0.6, 0.0])
        total_q = 0.0
        for _ in range(cycles):
            total_q += state @ util
            state = state @ trans
        st.metric("Total QALYs (undiscounted)", f"{total_q:.2f}")
        st.caption("Full matrix version. Compare to your Excel implementation.")

    if stage.startswith("4"):
        st.subheader("Simple CEAC Sketch")
        st.write("Illustrative cost-effectiveness acceptability curve")
        threshold = st.slider("Willingness-to-pay threshold", 10000, 100000, 30000, 5000, key="ceac_thr")
        # Fake PSA results for teaching
        np.random.seed(42)
        n = 500
        incr_cost = np.random.normal(15000, 4000, n)
        incr_qaly = np.random.normal(0.6, 0.15, n)
        incr_qaly = np.clip(incr_qaly, 0.05, None)
        icers = incr_cost / incr_qaly
        prob = np.mean(icers <= threshold)
        st.metric(f"Probability cost-effective at {threshold:,}", f"{prob:.1%}")
        # Simple plot data
        thresholds = np.linspace(10000, 80000, 20)
        probs = [np.mean(icers <= t) for t in thresholds]
        fig = px.line(x=thresholds, y=probs, labels={"x": "Threshold", "y": "Probability CE"},
                      title="Illustrative CEAC")
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Teaching sketch only — replace with your real PSA output.")





    elif stage.startswith("2"):
        st.subheader("Stage 2: Budget impact basics")
        st.write("**Task:** Open **Budget impact**. Use ~1M lives, prevalence ~28%, eligible 10%, net price ~2,200, 30% discount, uptake 5%→25%, 8% offset. Record Year-1 and Year-3 PMPM. Then raise eligible % to 20%.")
        st.info("Near-term PMPM often drives access more than lifetime ICER.")
    elif stage.startswith("3"):
        st.subheader("Stage 3: Linking CEA and affordability")
        st.write("**Task:** Take a borderline NICE ICER from Stage 1. In BIM apply higher discount + tighter eligibility. Aim for Year-1 PMPM < £0.12 while preserving an acceptable ICER. Write 3 bullets on the trade-off.")
        st.info("Access = value + affordability.")
    elif stage.startswith("4"):
        st.subheader("Stage 4: Multi-market mapping")
        st.write("**Task:** Review **HTA comparator**. Note eligibility differences (England, Canada, France, Germany). Test the same ICER in those markets. Propose one restriction or MEA element that improves the chance in at least two markets.")
        st.info("Eligibility and decision rules vary more than the clinical data.")
    elif stage.startswith("6"):
        st.subheader("Stage 6: Core modeling — structure & drivers")
        st.write("""**Task:** Open the **Cost-effectiveness model** or **Markov cohort model** (if available).
1. Identify the health states or partition structure.
2. Note the key drivers of incremental cost and QALYs.
3. Change one transition probability or utility by ±20% and record the impact on the ICER.
4. Write which structural choice most affects the result.""")
        st.info("Model structure and a few key parameters usually drive the ICER more than minor inputs.")
    elif stage.startswith("7"):
        st.subheader("Stage 7: Uncertainty & sensitivity practice")
        st.write("""**Task:** Use the **Uncertainty (PSA)** module or run one-way sensitivity in the cost-effectiveness model.
1. Identify the top 3 parameters that move the ICER most.
2. Note whether the probability of being cost-effective at the relevant threshold is high, moderate, or low.
3. Propose one additional scenario analysis that a payer would request.""")
        st.info("Payers focus on the parameters that can flip the decision, not every input.")
    elif stage.startswith("8"):
        st.subheader("Stage 8: Critique a simple model")
        st.write("""**Task:** Review any model output you have produced or the default cost-effectiveness model.
1. List 3 assumptions that are optimistic for the new intervention.
2. List 2 assumptions that are conservative.
3. Identify one missing piece of evidence or structural limitation.
4. Suggest how you would document these points for a HTA reviewer.""")
        st.info("Being able to critique your own (or others’) model is a core HEOR skill.")
    elif stage.startswith("9"):
        st.subheader("Stage 9: Communication — 3-minute value story")
        st.write("""**Task:** Prepare a short narrative that links the work from earlier stages.
1. Clinical claim (what the intervention does).
2. Economic claim (ICER vs threshold after reasonable discount).
3. Budget claim (PMPM under a realistic restriction).
4. Proposed access condition or MEA.
5. Practise saying it in under 3 minutes and note the version that feels clearest.""")
        st.info("Hiring managers and payers both value the ability to translate model outputs into a concise story.")
    else:
        st.subheader("Stage 10: Capstone sketch")
        st.write("""**Task:** Combine the previous stages into a one-page sketch for tirzepatide (or another drug).
Include:
- Base ICER and key drivers
- BIM result under a restricted population
- Multi-market implications (at least England + one other)
- One MEA or restriction idea
- Top 3 assumptions and their sources
Save your notes — this becomes a portfolio piece.""")
        st.info("The goal is a coherent, auditable mini-package rather than a perfect model.")
    st.markdown("---")
    col_a, col_b = st.columns([3, 1])
    with col_a:
        notes = st.text_area("Your notes for this stage", height=140, key=f"notes_{stage.split('.', 1)[0]}")
    with col_b:
        st.write("")
        st.write("")
        if st.button("Mark complete", key=f"complete_{stage.split('.', 1)[0]}"):
            stage_id = stage.split(".", 1)[0]
            progress["training"].add(stage_id)
            if save_progress(progress):
                st.success("Stage marked complete and saved to your account.")
                st.rerun()
            progress["training"].discard(stage_id)
        if stage.split(".", 1)[0] in completed:
            st.success("✓ Completed")

    # Simple interactive element depending on stage
    if stage.startswith("1"):
        st.subheader("Quick ICER check")
        q = st.number_input("QALY gain", 0.1, 2.0, 0.7, 0.1, key="q1")
        c = st.number_input("Incremental cost", 1000, 50000, 18000, 1000, key="c1")
        if q > 0:
            st.metric("ICER", f"{c/q:,.0f}")
    elif stage.startswith("2"):
        st.subheader("Quick PMPM estimate")
        lives = st.number_input("Covered lives", 100000, 5000000, 1000000, 100000, key="lives2")
        impact = st.number_input("Total annual budget impact", 10000, 5000000, 800000, 50000, key="impact2")
        if lives > 0:
            st.metric("Approx. PMPM", f"{impact/lives/12:.4f}")


    n1, n2, n3, n4 = st.columns(4)
    n1.button("Quantify uncertainty", on_click=go_to, args=("psa",), use_container_width=True)
    n2.button("US coverage & UTM", on_click=go_to, args=("coverage",), use_container_width=True)
    n3.button("Negotiate with a payer", on_click=go_to, args=("negotiation",), use_container_width=True)
    n4.button("Build a dossier", on_click=go_to, args=("artefacts",), use_container_width=True)

    labels = {r.market: verification_label(r.verified, r.last_verified) for r in MARKETS_DF.itertuples()}
    needs_check = [m for m, lbl in labels.items() if not lbl.startswith("✅")]
    last = date.fromisoformat(max(MARKETS_DF["last_verified"]))
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    t1, t2, t3, t4 = st.columns(4)
    t1.markdown(tile_html("Markets compared", len(COUNTRIES), "US, England, Scotland, Canada, 5 EU markets"),
                unsafe_allow_html=True)
    t2.markdown(tile_html("Practice missions", len(MISSIONS), "Obesity, oncology, gene therapy, JCA"),
                unsafe_allow_html=True)
    t3.markdown(tile_html("Policy data checked", f"{last.day} {last.strftime('%b %Y')}",
                          "Every row links to its source"), unsafe_allow_html=True)
    if needs_check:
        t4.markdown(tile_html("Needs a check", f"{len(needs_check)} row{'s' if len(needs_check) > 1 else ''}",
                              ", ".join(m.split(" (")[0] for m in needs_check), tone="caution"),
                    unsafe_allow_html=True)
    else:
        t4.markdown(tile_html("Needs a check", "None", "All rows verified", tone="positive"), unsafe_allow_html=True)

    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
    st.subheader("Five core pillars")
    pillars = [
        ("1", "Thresholds & decision rules",
         "Where QALY thresholds exist (NICE, CDA, ICER) and where they don't (G-BA, HAS, AIFA).", "Price & ICER", "icer"),
        ("2", "Same evidence, different access", "One clinical package mapped onto nine payer systems.",
         "HTA comparator", "hta"),
        ("3", "Near-term affordability", "Budget impact often matters more to payers than the lifetime ICER.",
         "Budget impact", "bim"),
        ("4", "Global interdependence", "Price referencing and launch order can erase value overnight.",
         "ERP cascade", "erp"),
        ("5", "EU Joint Clinical Assessment",
         "One EU clinical scope, many Member State PICOs. Anticipate them early.", "JCA & PICO", "jca"),
    ]
    for row in (pillars[:3], pillars[3:]):
        cols = st.columns(3)
        for col, (n, title, body, cta, key) in zip(cols, row):
            with col.container(border=True):
                st.markdown(f'<div class="ma-card-num">{n}</div><div class="ma-card-title">{title}</div>'
                            f'<div class="ma-card-body">{body}</div>', unsafe_allow_html=True)
                st.button(f"{cta} →", key=f"pillar_{key}", on_click=go_to, args=(key,))

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    st.subheader("Suggested first mission")
    first = next(iter(MISSIONS))
    with st.container(border=True):
        left, right = st.columns([2, 1], gap="large")
        with left:
            st.markdown(pill_html(MISSIONS[first]["type"], "info"), unsafe_allow_html=True)
            st.markdown(f"**{first}**")
            st.markdown(MISSIONS[first]["goal"])
        with right:
            st.caption("USES")
            st.markdown("HTA comparator → Price & ICER → ERP cascade")
            st.caption("OUTPUT")
            st.markdown(MISSIONS[first]["steps"][-1])
            st.button("Open mission →", key="open_first_mission", on_click=go_to, args=("missions", first))

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    st.subheader("Practise for interviews")
    practice = [
        ("Interview prep", "8 timed cases, a scoring rubric and a question bank.", "interview"),
        ("Payer negotiation game", "Five rounds against a payer with hidden limits.", "payergame"),
        ("Critique the submission", "Find the flaws an HTA committee would find.", "critique"),
    ]
    pcols = st.columns(3)
    for col, (title, body, key) in zip(pcols, practice):
        with col.container(border=True):
            st.markdown(f'<div class="ma-card-title">{title}</div><div class="ma-card-body">{body}</div>',
                        unsafe_allow_html=True)
            st.button("Open →", key=f"practice_{key}", on_click=go_to, args=(key,))


elif module == "entrylevel":
    page_header("Learn · Entry-Level Track", "Sharpen day-to-day skills",
                "Mix of HEOR modeling practice and Market Access application skills.")
    st.info("🔵 HEOR stages: 1, 2, 6   ·   🟠 Market Access stages: 3, 4, 5")
    # Language preference
    lang = st.selectbox(
        "Preferred modeling language",
        ["R", "Python", "Excel / VBA"],
        index=["R", "Python", "Excel / VBA"].index(st.session_state.get("model_language", "R")),
        key="lang_selector"
    )
    st.session_state["model_language"] = lang
    st.caption(f"Exercises below will show examples and tasks for **{lang}**.")


    progress = st.session_state["persistent_progress"]
    completed = progress["entry"]
    total = 6
    st.progress(len(completed) / total)
    st.caption(f"Progress: {len(completed)} / {total} modules completed (saved)")

    topic = st.selectbox("Select module", [
        "1. Model Validation and Audit",
        "2. Advanced Modeling Structures",
        "3. R for HEOR — Reproducible Code",
        "4. Budget Impact and Affordability",
        "5. Specialized Methods — Equity / DCEA",
        "6. AI-Assisted Modeling & Validation"
    ])

    if topic.startswith("1"):
        st.subheader("Module 1: Model Validation and Audit")
        st.write("""**Exercise:** Receive an anonymized model with planted errors.
Conduct a full audit: formula tracing, logic checks, extreme value testing.
Document every discrepancy in an audit log and propose corrections.""")
        st.checkbox("Completed formula tracing", key="e1a")
        st.checkbox("Ran extreme value tests", key="e1b")
        st.text_area("Audit log (discrepancies found and proposed fixes)", height=120, key="e1_notes")
        st.info("The ability to find and document errors separates a reliable analyst from a risky one.")
    elif topic.startswith("2"):
        st.subheader("Module 2: Advanced Modeling Structures")
        st.write("""**Exercise:** Build a simplified DES and compare results to a cohort Markov of the same disease.
Explain why results diverge and when each structure is preferred.
Optionally adapt a simple SIR model for a vaccination scenario.""")
        st.checkbox("Compared DES vs Markov", key="e2a")
        st.checkbox("Explained divergence", key="e2b")
        st.text_area("When would you choose DES over Markov?", height=80, key="e2_notes")
    elif topic.startswith("3"):
        st.subheader("Module 3: R for HEOR — Reproducible Code")
        st.write("""**Exercise:** Convert your Markov model to R (heemod or hesim).
Produce a fully reproducible script that runs base case, PSA, and generates plots.
Review focuses on clarity and reproducibility, not just correctness.""")
        st.checkbox("Converted model to R", key="e3a")
        st.checkbox("Script runs base case + PSA", key="e3b")
        st.text_area("Reproducibility notes", height=80, key="e3_notes")
    elif topic.startswith("4"):
        st.subheader("Module 4: Budget Impact and Affordability")
        st.write("""**Exercise:** Build a BIM (1- and 3-year) from the payer perspective.
Handle uptake uncertainty and present a worst-case scenario.
Write a memo explaining why a favorable ICER can still be unaffordable in year 1.""")
        st.checkbox("Built 1- and 3-year BIM", key="e4a")
        st.checkbox("Wrote unaffordability memo", key="e4b")
        st.text_area("Key uptake assumptions", height=80, key="e4_notes")
    elif topic.startswith("5"):
        st.subheader("Module 5: Specialized Methods — Equity / DCEA")
        st.write("""**Exercise:** Conduct a simple DCEA disaggregating health effects by socioeconomic group.
Calculate inequality measures and present the trade-off between total health gain and inequality reduction.""")
        st.checkbox("Disaggregated by group", key="e5a")
        st.checkbox("Presented inequality trade-off", key="e5b")
        st.text_area("Equity findings", height=80, key="e5_notes")
    elif topic.startswith("6"):
        st.subheader("Module 6: AI-Assisted Modeling & Human-in-the-Loop")
        st.write("""**Exercise:** Prompt an LLM to generate R code for a model component (e.g. PSA loop).
Rigorously test against a known-correct implementation.
Document where the AI succeeded, failed, and what validation caught the failures.""")
        st.checkbox("Generated and tested AI code", key="e6a")
        st.checkbox("Documented validation steps", key="e6b")
        st.text_area("AI successes / failures", height=80, key="e6_notes")
        st.info("The skill is validation of AI outputs, not prompt engineering.")
    # ----- Language-specific exercises -----
    lang = st.session_state.get("model_language", "R")
    if topic.startswith("3"):
        st.subheader(f"Language-specific task ({lang})")
        if lang == "R":
            st.write("""**R exercise (heemod / hesim):**
- Convert your Markov model to R.
- Use `heemod` or `hesim` to run base case + PSA.
- Generate a CEAC with `ggplot2` or `plotly`.
- Ensure the script is fully reproducible (`set.seed`, relative paths).""")
            st.code("""
# Example heemod skeleton
library(heemod)
# ... define states, transitions, strategy ...
res <- run_model(strat, parameters, cycles = 10)
summary(res)
""", language="r")
        elif lang == "Python":
            st.write("""**Python exercise:**
- Rebuild the Markov model using `numpy` / `pandas` or `hesim`-style logic.
- Run a simple PSA with `numpy.random`.
- Plot the CEAC with `plotly` or `matplotlib`.
- Package it as a clean script or notebook with clear functions.""")
            st.code("""
import numpy as np
import pandas as pd
# Simple cohort Markov
# ... transition matrix, utilities ...
""", language="python")
        else:  # Excel / VBA
            st.write("""**Excel / VBA exercise:**
- Build the Markov model entirely in Excel with named ranges.
- Use VBA only for the PSA loop (or Data Tables for DSA).
- Keep an audit sheet that documents every formula.
- Export results to a clean summary tab.""")
            st.code("""
' Simple VBA PSA loop skeleton
Sub RunPSA()
    For i = 1 To 1000
        ' sample parameters, calculate ICER, store result
    Next i
End Sub
""", language="vb")
        st.text_area(f"Your {lang} notes / script outline", height=100, key=f"lang_notes_{lang}")

    # ----- Interactive widgets -----
    if topic.startswith("1"):
        st.subheader("Audit Checklist Generator")
        checks = {
            "Formulas trace to source cells": st.checkbox("Formulas trace correctly", key="audit1"),
            "No circular references": st.checkbox("No circular refs", key="audit2"),
            "Extreme values tested (0, 1, very large)": st.checkbox("Extreme values OK", key="audit3"),
            "Results match published base case": st.checkbox("Matches published", key="audit4"),
        }
        if st.button("Generate audit summary"):
            failed = [k for k, v in checks.items() if not v]
            if failed:
                st.warning("Issues found:\n" + "\n".join(f"- {f}" for f in failed))
            else:
                st.success("All checks passed.")

    if topic.startswith("4"):
        st.subheader("Quick BIM Calculator")
        lives = st.number_input("Covered lives", 100_000, 5_000_000, 1_000_000, 100_000, key="bim_lives")
        uptake = st.slider("Year-1 uptake (%)", 1.0, 30.0, 5.0, key="bim_up")
        net_price = st.number_input("Annual net price", 500, 10000, 2500, key="bim_price")
        patients = lives * (uptake / 100) * 0.15  # rough eligible fraction
        impact = patients * net_price
        pmpm = impact / lives / 12
        st.metric("Year-1 patients (est.)", f"{patients:,.0f}")
        st.metric("Year-1 budget impact", f"{impact:,.0f}")
        st.metric("PMPM", f"{pmpm:.4f}")
        st.caption("Use this to sense-check your full BIM before writing the memo.")
    # ----- Advanced interactive widgets (entry-level) -----
    if topic.startswith("2"):
        st.subheader("Full Matrix Markov (3-state)")
        st.write("Transition matrix (rows sum to 1)")
        c1, c2, c3 = st.columns(3)
        with c1:
            h_h = st.slider("Healthy→Healthy", 0.0, 1.0, 0.85, 0.01, key="emh_h")
            h_s = st.slider("Healthy→Sick", 0.0, 1.0, 0.10, 0.01, key="emh_s")
            h_d = max(0.0, 1.0 - h_h - h_s)
            st.caption(f"Healthy→Dead: {h_d:.2f}")
        with c2:
            s_h = st.slider("Sick→Healthy", 0.0, 1.0, 0.05, 0.01, key="ems_h")
            s_s = st.slider("Sick→Sick", 0.0, 1.0, 0.70, 0.01, key="ems_s")
            s_d = max(0.0, 1.0 - s_h - s_s)
            st.caption(f"Sick→Dead: {s_d:.2f}")
        with c3:
            st.write("Dead is absorbing")
            st.caption("Dead→Dead: 1.00")
        cycles = st.slider("Cycles", 5, 40, 15, key="em_cycles")
        state = np.array([1.0, 0.0, 0.0])
        trans = np.array([
            [h_h, h_s, h_d],
            [s_h, s_s, s_d],
            [0.0, 0.0, 1.0]
        ])
        util = np.array([0.9, 0.6, 0.0])
        total_q = 0.0
        for _ in range(cycles):
            total_q += state @ util
            state = state @ trans
        st.metric("Total QALYs (undiscounted)", f"{total_q:.2f}")
        st.caption("Full matrix version. Compare to your Excel implementation.")

        st.subheader("Simple DES Sketch")
        st.write("Individual-level simulation vs cohort average")
        n_patients = st.slider("Number of patients", 100, 2000, 500, 100, key="edes_n")
        mean_time = st.slider("Mean time to event (cycles)", 2.0, 15.0, 6.0, 0.5, key="edes_mean")
        times = np.random.exponential(mean_time, n_patients)
        avg_time = np.mean(times)
        st.metric("Average time to event (DES)", f"{avg_time:.2f}")
        st.metric("Cohort Markov equivalent (approx)", f"{mean_time:.2f}")
        st.caption("DES captures individual variation; cohort Markov uses the mean. Results diverge when variance is high or when events interact.")

    if topic.startswith("3"):
        st.subheader("Simple CEAC Sketch")
        st.write("Illustrative cost-effectiveness acceptability curve")
        threshold = st.slider("Willingness-to-pay threshold", 10000, 100000, 30000, 5000, key="eceac_thr")
        np.random.seed(42)
        n = 500
        incr_cost = np.random.normal(15000, 4000, n)
        incr_qaly = np.random.normal(0.6, 0.15, n)
        incr_qaly = np.clip(incr_qaly, 0.05, None)
        icers = incr_cost / incr_qaly
        prob = np.mean(icers <= threshold)
        st.metric(f"Probability cost-effective at {threshold:,}", f"{prob:.1%}")
        thresholds = np.linspace(10000, 80000, 20)
        probs = [np.mean(icers <= t) for t in thresholds]
        fig = px.line(x=thresholds, y=probs, labels={"x": "Threshold", "y": "Probability CE"},
                      title="Illustrative CEAC")
        fig.update_layout(height=300)
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Teaching sketch only — replace with your real PSA output.")



    elif topic.startswith("2"):
        st.subheader("2. Defend key assumptions")
        st.write("**Task:** Pick 3 assumptions from any model. For each, write one sentence a payer might challenge and your short response.")
        st.info("Being able to defend assumptions quickly is a daily skill.")
    elif topic.startswith("3"):
        st.subheader("3. Multi-market price corridor")
        st.write("**Task:** Use the ERP Cascade and Launch Sequencing tools. Propose a net price in England and show the resulting prices in France and Germany under different rules.")
        st.info("Global pricing interdependence appears early in real roles.")
    elif topic.startswith("4"):
        st.subheader("4. Quick MEA sketch")
        st.write("**Task:** Design a simple outcomes-based stopping rule or price-volume cap that would improve the chance of a positive recommendation for a borderline ICER.")
        st.info("MEAs are a common tool for entry-level support of access strategies.")
    elif topic.startswith("5"):
        st.subheader("5. Stakeholder communication")
        st.write("**Task:** Turn one model result into a 5-bullet email or slide that a non-technical market access colleague could use.")
        st.info("Clear communication multiplies the value of technical work.")
    else:
        st.subheader("6. Real-case mini review")
        st.write("**Task:** Choose a public HTA report (NICE, SMC, or CDA). Extract the 5 most important modelling assumptions and note how each affected the decision.")
        st.info("Reading real decisions is one of the fastest ways to build judgment.")

    st.markdown("---")
    notes = st.text_area("Your notes", height=140, key=f"entry_notes_{topic[:1]}")
    if st.button("Mark complete", key=f"entry_complete_{topic[:1]}"):
        topic_id = topic[:1]
        progress["entry"].add(topic_id)
        if save_progress(progress):
            st.success("Module marked complete and saved to your account.")
            st.rerun()
        progress["entry"].discard(topic_id)
    if topic[:1] in completed:
        st.success("✓ Completed")



    # ----- Expanded language-specific exercises -----
    lang = st.session_state.get("model_language", "R")
    st.markdown("---")
    st.subheader(f"Language-specific exercise ({lang})")

    current = ""
    if "stage" in dir():
        current = stage
    elif "topic" in dir():
        current = topic

    if current.startswith("2"):
        if lang == "R":
            st.write("**R decision tree:** Use expected-value logic.")
            st.code("ev <- p * value", language="r")
        elif lang == "Python":
            st.write("**Python decision tree:** Simple functions.")
            st.code("ev = p * value", language="python")
        else:
            st.write("**Excel decision tree:** Named ranges + formulas.")
            st.code("=p*value", language="excel")
    elif current.startswith("3"):
        if lang == "R":
            st.write("**R Markov:** heemod or matrix multiplication.")
            st.code("library(heemod)", language="r")
        elif lang == "Python":
            st.write("**Python Markov:** NumPy.")
            st.code("state = state @ trans", language="python")
        else:
            st.write("**Excel Markov:** MMULT.")
            st.code("=MMULT(state,trans)", language="excel")
    elif current.startswith("4"):
        if lang == "R":
            st.write("**R PSA:** heemod or replicate.")
            st.code("run_psa(model, N=1000)", language="r")
        elif lang == "Python":
            st.write("**Python PSA:** NumPy sampling.")
            st.code("np.random.gamma(shape, scale, 1000)", language="python")
        else:
            st.write("**Excel/VBA PSA:** VBA loop.")
            st.code("' Sample parameters", language="vb")
    elif current.startswith("1"):
        st.write(f"**{lang} audit:** Trace calculations and flag hard-coded values.")
    else:
        st.write(f"Open a modeling module for a {lang}-specific exercise.")

    st.text_area(f"Your {lang} notes", height=80, key="lang_ex_notes")


elif module == "bigprojects":
    projects_page.render(BIG_PROJECTS)

elif module == "progress":
    page_header("Learn · My Progress & Catalog", "HEOR vs Market Access skills",
                "Filter by skill area. Progress is saved to your signed-in account.")
    progress = st.session_state["persistent_progress"]

    # Filter
    skill_filter = st.radio("Show", ["All", "HEOR only", "Market Access only"], horizontal=True)

    def show_track(track_key, progress_key):
        track = TRAINING_CATALOG[track_key]
        stages = track["stages"]
        if skill_filter == "HEOR only":
            stages = [s for s in stages if s[2] == "HEOR"]
        elif skill_filter == "Market Access only":
            stages = [s for s in stages if s[2] == "Market Access"]
        done = progress.get(progress_key, set())
        st.subheader(track["title"])
        st.caption(track["description"])
        for sid, name, cat in stages:
            status = "✓" if sid in done else "○"
            badge = "🔵 HEOR" if cat == "HEOR" else "🟠 Market Access"
            st.write(f"{status} **{sid}.** {name}  ·  {badge}")

    show_track("training", "training")
    st.markdown("---")
    show_track("entrylevel", "entry")

    st.markdown("---")
    if st.button("Reset training-track progress"):
        previous = st.session_state["persistent_progress"]
        reset = dict(previous)
        reset["training"] = set()
        reset["entry"] = set()
        st.session_state["persistent_progress"] = reset
        if save_progress(reset):
            st.success("Training-track progress reset. Academy and other account records were preserved.")
            st.rerun()
        st.session_state["persistent_progress"] = previous

elif module == "missions":
    page_header("Learn · Missions", "Practice missions",
                "Pick a mission and work through it with the analysis modules. Each one is grounded in public "
                "HTA practice.", chip=f"{len(MISSIONS)} missions")

    selected_mission = st.selectbox("Choose a mission", list(MISSIONS.keys()), key="mission_select")
    m = MISSIONS[selected_mission]

    with st.container(border=True):
        st.markdown(pill_html(m["type"], "info"), unsafe_allow_html=True)
        st.subheader(selected_mission)
        st.markdown(f"**Goal:** {m['goal']}")
        st.markdown("**Steps**")
        st.markdown("\n".join(f"{i}. {step}" for i, step in enumerate(m["steps"], 1)))
        st.caption(f"Public grounding: {m['public_source']}")

    st.info("Complete the mission using the other modules, then capture your conclusions below.")
    _progress = get_progress()
    _saved = _progress["mission_notes"].get(selected_mission, "")
    notes = st.text_area("Your working notes / conclusions", value=_saved, height=140,
                         key=f"mission_notes_{selected_mission}")
    if st.button("Save notes"):
        _progress["mission_notes"][selected_mission] = notes
        st.success("Saved to your progress. Download it from Interview prep → My progress to keep it between visits.")

elif module == "interview":
    interview_page.render(go_to, MODULES)

elif module == "radar":
    radar_page.render()

elif module == "forecast":
    forecast_page.render(CURRENCIES)

elif module == "pricing":
    pricing_page.render(convert, fmt_money)

elif module == "mea":
    mea_page.render()

elif module == "usgtn":
    us_gtn_page.render()

elif module == "cem":
    cem_page.render()

elif module == "itc":
    itc_page.render()

elif module == "jca_planner":
    jca_planner_page.render()

elif module == "synthesis":
    evidence_synthesis_page.render()

elif module == "payergame":
    payer_game_page.render()

elif module == "critique":
    critique_page.render()

elif module == "hta":
    page_header("Analyse · HTA comparator", "Same evidence, nine different access outcomes",
                "Tirzepatide for obesity, market by market. Each row shows the date its status refers to and "
                "when it was last checked against the source.")
    df = MARKETS_DF.copy()
    df["Verification"] = [verification_label(v, d) for v, d in zip(df["verified"], df["last_verified"])]
    n_flag = sum(not lbl.startswith("✅") for lbl in df["Verification"])
    if n_flag:
        st.warning(f"{n_flag} row(s) are partly verified, unverified or older than {STALE_AFTER_DAYS} days — check before relying on them.")
    c_left, c_right = st.columns([3, 1])
    c_left.caption(f"{len(df)} markets · {len(df) - n_flag} verified · {n_flag} need a check")
    with c_right:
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
        view, hide_index=True, use_container_width=True,
        column_config={"Link": st.column_config.LinkColumn("Link", display_text="open")},
    )
    st.caption(
        "Data lives in data/hta_markets.csv and data/thresholds.csv. Update a row and its last_verified date "
        "together. Market access status changes quickly — treat every row as a starting point for your own check."
    )

elif module == "icer":
    page_header("Analyse · Price & ICER", "Price threshold & ICER calculator",
                "Compare an ICER with each market's benchmark, apply NICE's severity modifier, and solve for the "
                "discount that reaches each threshold.", chip="Used in Missions 1, 5 and 7")

    col_in, col_out = st.columns([1.15, 2], gap="large")
    with col_in:
        with st.container(border=True):
            section_title(1, "Inputs", "per patient, discounted, lifetime")
            input_cur = st.selectbox("Currency of costs", CURRENCIES, index=CURRENCIES.index("GBP"))
            qaly_gain = st.number_input("Incremental QALYs (discounted)", value=0.8, min_value=0.01, step=0.1)
            annual_list = st.number_input(f"Annual list price of the drug ({input_cur}) — optional, for the price view",
                                          value=2500.0, min_value=0.0, step=100.0)
            drug_cost_list = st.number_input(
                f"Incremental drug acquisition cost at LIST price ({input_cur})", value=30000.0, step=1000.0,
                help="Discounted lifetime drug cost of the new treatment minus the comparator's drug cost, at list price. "
                     "This is the part of the incremental cost that the price controls.")
            other_costs = st.number_input(
                f"Other incremental costs ({input_cur})", value=-2500.0, step=500.0,
                help="Administration, monitoring, adverse events, minus offsets from avoided events. Can be negative.")
            discount = st.slider("Current confidential discount off list (%)", 0, 100, 25)

            st.divider()
            section_title(2, "NICE severity modifier", "England only")
            sev_mode = st.radio("Severity weight", ["None (×1.0)", "Choose a weight", "Calculate from QALY shortfall"],
                                horizontal=True)
            weight = 1.0
            if sev_mode == "Choose a weight":
                weight = st.select_slider("QALY weight", options=SEVERITY_WEIGHTS, value=1.2)
            elif sev_mode == "Calculate from QALY shortfall":
                s1, s2 = st.columns(2)
                gen_q = s1.number_input("General-population QALYs remaining (discounted)", value=15.0, min_value=0.1, step=0.5,
                                        help="Expected remaining QALYs for people of the same age and sex without the condition.")
                cur_q = s2.number_input("QALYs with the condition on current care (discounted)", value=5.0, min_value=0.0, step=0.5)
                a_short, p_short = qaly_shortfall(gen_q, cur_q)
                weight = severity_weight(a_short, p_short)
                st.metric("Severity weight", f"×{weight}", help=f"Absolute shortfall {a_short:.2f}; proportional shortfall {p_short:.3f}")
                st.caption(f"Absolute shortfall = {a_short:.2f} QALYs · proportional shortfall = {p_short:.3f}. "
                           "×1.2 if PS ≥ 0.85 or AS ≥ 12; ×1.7 if PS ≥ 0.95 or AS ≥ 18; the higher weight applies. "
                           "NICE uses a 3.5% discount rate for these calculations.")
            st.caption("The weight multiplies incremental QALYs and is applied to England (NICE) only. NICE applies it to the "
                       "population being appraised — if only some patients are severe, model them as a separate subgroup. "
                       "SMC and other bodies use different approaches.")

            st.divider()
            selected = st.multiselect("Compare against", COUNTRIES,
                                      default=["England (NICE)", "Canada (CDA)", "US", "Ireland (NCPE)"])

    net_fraction = 1 - discount / 100
    incr_cost = drug_cost_list * net_fraction + other_costs
    icer = incr_cost / qaly_gain

    def weight_for(country):
        return weight if country == "England (NICE)" else 1.0

    with col_out:
        section_title(3, "Results")
        mcols = st.columns(3 if weight != 1.0 else 2)
        mcols[0].metric("Incremental cost at current discount", fmt_money(incr_cost, input_cur))
        mcols[1].metric("ICER (unweighted)", f"{icer:,.0f} {input_cur} / QALY")
        if weight != 1.0:
            mcols[2].metric(f"ICER with ×{weight} QALY weight (NICE)", f"{incr_cost / (qaly_gain * weight):,.0f} {input_cur} / QALY")

        results = []
        for c in selected:
            t = THRESHOLDS[c]
            local_cur = t["currency"]
            w = weight_for(c)
            icer_local = convert(icer / w, input_cur, local_cur)
            row = {"Country": c, "QALY weight": f"×{w}",
                   "ICER (local)": fmt_money(icer_local, local_cur)}
            if t["low"] is None:
                row.update({"Threshold range (local)": "—", "ICER status": "Negotiation / no fixed threshold",
                            "Discount needed (lower threshold)": "—", "Discount needed (upper threshold)": "—",
                            "Max net annual price at upper (local)": "—"})
            else:
                if icer_local <= t["low"]:
                    status = "Likely cost-effective"
                elif icer_local <= t["high"]:
                    status = "Borderline / other factors matter"
                else:
                    status = "Likely above threshold"
                f_low = max_price_fraction(convert(t["low"], local_cur, input_cur), qaly_gain, w, drug_cost_list, other_costs)
                f_high = max_price_fraction(convert(t["high"], local_cur, input_cur), qaly_gain, w, drug_cost_list, other_costs)
                max_annual = None
                if f_high is not None and f_high > 0 and annual_list > 0:
                    max_annual = convert(annual_list * f_high, input_cur, local_cur)
                row.update({
                    "Threshold range (local)": f"{t['low']:,} – {t['high']:,} {local_cur}",
                    "ICER status": status,
                    "Discount needed (lower threshold)": describe_required_discount(f_low),
                    "Discount needed (upper threshold)": describe_required_discount(f_high),
                    "Max net annual price at upper (local)": fmt_money(max_annual, local_cur),
                })
            row.update({"Note": t["note"], "Threshold verified": t["verified"]})
            results.append(row)
        if results:
            st.dataframe(style_status(pd.DataFrame(results), "ICER status"), hide_index=True, use_container_width=True)
        st.caption(
            "Discounts are off list price and assume the drug cost scales with price while other costs stay fixed. "
            "A max price above the list price shows pricing headroom at that threshold. "
            "'Not cost-effective at any price' means the other incremental costs alone exceed the threshold value of "
            "the QALY gain. Costs are converted at sidebar exchange rates; real submissions use local unit costs."
        )

        section_title(4, "ICER vs discount")
        chart_markets = [c for c in selected if THRESHOLDS[c]["low"] is not None]
        if chart_markets:
            cm = st.selectbox("Market", chart_markets, index=0)
            t = THRESHOLDS[cm]
            w = weight_for(cm)
            grid = np.linspace(0, 100, 101)
            icers = [convert((drug_cost_list * (1 - d / 100) + other_costs) / (qaly_gain * w), input_cur, t["currency"])
                     for d in grid]
            curve = pd.DataFrame({"Discount (%)": grid, f"ICER ({t['currency']}/QALY)": icers})
            fig = px.line(curve, x="Discount (%)", y=f"ICER ({t['currency']}/QALY)",
                          title=f"{cm}: ICER by confidential discount" + (f" (QALYs ×{w})" if w != 1.0 else ""),
                          color_discrete_sequence=["#1E3A8A"])
            fig.add_hrect(y0=t["low"], y1=t["high"], fillcolor="#0F766E", opacity=0.12, line_width=0,
                          annotation_text="threshold range", annotation_position="top left")
            fig.add_vline(x=discount, line_dash="dash", line_color="#64748b",
                          annotation_text="current discount", annotation_position="top right")
            fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Select at least one market with an explicit threshold to see the chart.")

elif module == "bim":
    apply_pending_workspace("bim")
    page_header("Analyse · Budget impact", "Interactive budget impact model",
                "Near-term affordability: patients treated, total spend and cost per member per month over three "
                "years. All inputs are editable.", chip="Used in Mission 2")

    country = st.selectbox("Market context", ["England (NICE)", "US", "Canada (CDA)", "France (HAS/CEPS)", "Other"], key="bim_country")
    cur = CURRENCY.get(country, REF_CURRENCY)
    c1, c2, c3 = st.columns(3)
    with c1:
        covered_lives = st.number_input("Covered lives", value=1_000_000, step=100_000, key="bim_lives")
        prevalence = st.slider("Obesity prevalence (%)", 10.0, 40.0, 29.0, key="bim_prevalence")
    with c2:
        eligible_pct = st.slider("Eligible % of obese", 5.0, 40.0, 12.0, key="bim_eligible_pct")
        diagnosis_rate = st.slider("Treated rate (%)", 10.0, 70.0, 25.0, key="bim_diagnosis_rate")
    with c3:
        list_price = st.number_input(f"Annual list price ({cur})", value=float(BASE_PRICES.get(country, 2500)),
                                     step=100.0, key=f"bim_list_{country}")
        discount = st.slider("Confidential discount off list (%)", 0, 60, 25, key="bim_discount")

    y1_uptake = st.slider("Year 1 uptake (%)", 1.0, 40.0, 8.0, key="bim_y1_uptake")
    y3_uptake = st.slider("Year 3 uptake (%)", 5.0, 60.0, 30.0, key="bim_y3_uptake")
    cost_offset_pct = st.slider("Cost offset from avoided complications (% of net drug cost)", 0, 40, 10, key="bim_cost_offset")
    bim_workspace_keys = [
        "bim_country", "bim_lives", "bim_prevalence", "bim_eligible_pct",
        "bim_diagnosis_rate", f"bim_list_{country}", "bim_discount",
        "bim_y1_uptake", "bim_y3_uptake", "bim_cost_offset",
    ]
    render_workspace_manager(
        "budget_impact", collect_workspace_inputs(bim_workspace_keys), "bim",
        title="Saved budget impact workspaces",
    )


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
    fig = px.bar(df, x="Year", y=pmpm_col, title=f"PMPM Budget Impact ({cur})", color_discrete_sequence=["#0F766E"])
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

elif module == "erp":
    page_header("Analyse · Price referencing", "External reference pricing cascade",
                "Each country has its own reference basket and rule. Countries launch in the order you set and can "
                "only reference markets where the product has already launched. ERP caps the target list price, "
                "and periodic revisions can only push prices down.", chip="Used in Missions 1, 3 and 9")
    st.warning(
        "Default rules and baskets are simplified teaching assumptions, not a statement of current law. "
        "Edit them to match your own research. Prices are public **list** prices — confidential discounts "
        "do not propagate through ERP, which is why they exist."
    )

    section_title(1, "Country rules & target list prices")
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

    section_title(2, "Launch sequence")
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

        section_title(3, "Results")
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
                     color_discrete_sequence=["#94A3B8", "#1E3A8A"])
        fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)
        st.caption(f"Converted at sidebar exchange rates (default: {FX_SOURCE}). "
                   "Exchange-rate moves alone can change reference prices — try editing them.")

elif module == "launch":
    launch_readiness_page.render()

elif module == "portfolio_scenario":
    portfolio_scenario_page.render()

elif module == "jca":
    page_header("Europe · EU Joint Clinical Assessment", "Anticipate the PICOs before they find you",
                "Under the EU HTA Regulation, one EU-level clinical assessment replaces national clinical reviews for "
                "medicines in scope. Its questions are PICOs requested by Member States — and they multiply fast.",
                chip="Used in Mission 11")
    tab_brief, tab_sim = st.tabs(["JCA in brief", "PICO scoping simulator"])

    with tab_brief:
        st.caption("Each fact links to its source. Tirzepatide for obesity is outside JCA scope — it was authorised "
                   "before 2025 and is neither oncology nor an ATMP — so this module uses a hypothetical oncology case.")
        for topic in ["Scope", "Process", "Timeline", "Experience"]:
            st.markdown(f"**{topic}**")
            sub = JCA_FACTS[JCA_FACTS["topic"] == topic]
            st.dataframe(
                sub[["fact", "source_title", "source_url", "last_verified"]].rename(columns={
                    "fact": "What to know", "source_title": "Source", "source_url": "Link",
                    "last_verified": "Last verified"}),
                hide_index=True, use_container_width=True,
                column_config={"Link": st.column_config.LinkColumn("Link", display_text="open")},
            )

    with tab_sim:
        st.write(
            "Work through a hypothetical case: list what each Member State is likely to ask for, see how the "
            "requests consolidate into PICOs, then map your evidence package against them."
        )
        st.warning("Default requests are invented for teaching. Member States are anonymised and do not represent "
                   "any real country's standard of care.")

        section_title(1, "Product")
        p1, p2 = st.columns(2)
        intervention = p1.text_input("Intervention", "Drug X (hypothetical PD-1 inhibitor)")
        indication = p2.text_input("Indication", "Metastatic NSCLC, second line after platinum-based chemotherapy")

        section_title(2, "Member State PICO requests")
        st.caption("One row per population × comparator a Member State would ask for. Add, edit or delete rows.")
        default_requests = pd.DataFrame([
            ("MS01", "All second-line patients", "Docetaxel"),
            ("MS02", "All second-line patients", "Docetaxel"),
            ("MS03", "All second-line patients", "Docetaxel"),
            ("MS04", "Non-squamous histology", "Docetaxel + nintedanib"),
            ("MS05", "Non-squamous histology", "Docetaxel + nintedanib"),
            ("MS06", "All second-line patients", "Docetaxel + ramucirumab"),
            ("MS07", "Non-squamous histology", "Pemetrexed"),
            ("MS08", "Squamous histology", "Docetaxel"),
            ("MS09", "PD-L1 ≥50%", "Docetaxel"),
            ("MS10", "Prior immunotherapy", "Docetaxel"),
            ("MS11", "Prior immunotherapy", "Best supportive care"),
            ("MS12", "All second-line patients", "docetaxel"),
        ], columns=["Member state", "Population", "Comparator"])
        requests = st.data_editor(default_requests, num_rows="dynamic", hide_index=True,
                                  use_container_width=True, key="jca_requests")

        picos = consolidate_picos(requests)
        n_requests = int(((requests["Population"].fillna("").astype(str).str.strip() != "")
                          & (requests["Comparator"].fillna("").astype(str).str.strip() != "")).sum())
        n_states = requests["Member state"].fillna("").astype(str).str.strip().replace("", np.nan).nunique()

        section_title(3, "Consolidated scope")
        k1, k2, k3 = st.columns(3)
        k1.metric("Requests", n_requests)
        k2.metric("Member States", n_states)
        k3.metric("Consolidated PICOs", len(picos))
        st.dataframe(picos, hide_index=True, use_container_width=True)
        st.caption("Requests merge only when both population and comparator match (case and spacing ignored). "
                   "Outcomes are assumed common to all PICOs here; in a real scope, extra outcome requests can "
                   "add further questions.")

        if len(picos):
            section_title(4, "Your evidence package")
            st.caption(f"What does the evidence for {intervention} contain?")
            e1, e2 = st.columns(2)
            comp_defaults = {"docetaxel": "Head-to-head RCT",
                             "docetaxel + nintedanib": "Indirect comparison feasible",
                             "docetaxel + ramucirumab": "Indirect comparison feasible"}
            pop_defaults = {"all second-line patients": POPULATION_EVIDENCE[0],
                            "non-squamous histology": POPULATION_EVIDENCE[0],
                            "squamous histology": POPULATION_EVIDENCE[0],
                            "pd-l1 ≥50%": POPULATION_EVIDENCE[0],
                            "prior immunotherapy": "Post-hoc subgroup"}
            comps = list(dict.fromkeys(picos["Comparator"]))
            pops = list(dict.fromkeys(picos["Population"]))
            comp_df = pd.DataFrame({"Comparator": comps,
                                    "Evidence": [comp_defaults.get(_norm(c), "No comparative evidence") for c in comps]})
            pop_df = pd.DataFrame({"Population": pops,
                                   "Evidence": [pop_defaults.get(_norm(p), "Not studied") for p in pops]})
            with e1:
                comp_ed = st.data_editor(
                    comp_df, hide_index=True, use_container_width=True, disabled=["Comparator"],
                    key="jca_comp_" + "|".join(comps),
                    column_config={"Evidence": st.column_config.SelectboxColumn(
                        "Comparative evidence", options=COMPARATOR_EVIDENCE, required=True)})
            with e2:
                pop_ed = st.data_editor(
                    pop_df, hide_index=True, use_container_width=True, disabled=["Population"],
                    key="jca_pop_" + "|".join(pops),
                    column_config={"Evidence": st.column_config.SelectboxColumn(
                        "Population evidence", options=POPULATION_EVIDENCE, required=True)})

            matrix = evidence_matrix(
                picos,
                {_norm(c): e for c, e in zip(comp_ed["Comparator"], comp_ed["Evidence"])},
                {_norm(p): e for p, e in zip(pop_ed["Population"], pop_ed["Evidence"])},
            )
            counts = status_counts(matrix)

            section_title(5, "Evidence-gap map")
            g1, g2, g3 = st.columns(3)
            g1.metric("Direct evidence", counts["Direct evidence"] + counts["Direct, post-hoc subgroup"])
            g2.metric("Need an indirect comparison", counts["Indirect comparison needed"] + counts["Indirect + post-hoc subgroup"])
            g3.metric("Evidence gaps", counts["Evidence gap"])
            st.dataframe(style_status(matrix[["PICO", "Population", "Comparator", "No. of Member States",
                                              "Comparator evidence", "Population evidence", "Status"]], "Status"),
                         hide_index=True, use_container_width=True)
            chart = pd.DataFrame({"Status": list(counts), "PICOs": list(counts.values())})
            fig = px.bar(chart, x="PICOs", y="Status", orientation="h", title=f"{indication}: PICOs by evidence status",
                         color_discrete_sequence=["#0F766E"])
            fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", yaxis={"categoryorder": "array",
                              "categoryarray": list(reversed(PICO_STATUSES))})
            st.plotly_chart(fig, use_container_width=True)

            with st.expander("Questions to work through"):
                st.markdown(
                    "- Which gaps could you still close before the dossier is due — and which can't be closed in "
                    "100 days at all?\n"
                    "- For each indirect comparison: is there a connected network, and are the trial populations "
                    "similar enough? What would an assessor criticise?\n"
                    "- A PICO requested by one Member State still has to be answered. Which Member States does each "
                    "gap affect, and what does that mean for national pricing there?\n"
                    "- Post-hoc subgroups are answerable but low certainty. How would you present them honestly?\n"
                    "- If you could have changed the pivotal trial three years ago, what single change would close "
                    "the most PICOs?"
                )

elif module == "objections":
    page_header("Practise · Payer objections", "Payer objection simulator",
                "Paste a value proposition and see the challenges an HTA committee or payer is likely to raise.")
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

elif module == "psa":
    psa_page.render()

elif module == "markov":
    markov_page.render()

elif module == "partitioned_survival":
    partitioned_survival_page.render()

elif module == "external_survival_validation":
    external_survival_validation_page.render()

elif module == "competing_risks":
    competing_risks_page.render()

elif module == "competing_risks_comparison":
    competing_risks_comparison_page.render()

elif module == "adjusted_competing_risks":
    adjusted_competing_risks_page.render()

elif module == "multistate":
    multistate_page.render()

elif module == "survival_estimands":
    survival_estimands_page.render()

elif module == "audit":
    audit_page.render()

elif module == "evidence":
    evidence_page.render()

elif module == "rwe":
    rwe_page.render()

elif module == "submission":
    submission_page.render()

elif module == "country_access":
    country_access_page.render()

elif module == "coverage":
    coverage_page.render()

elif module == "gtn":
    gtn_page.render()

elif module == "negotiation":
    negotiation_page.render()

elif module == "artefacts":
    artefacts_page.render()

elif module == "dossier_workflow":
    dossier_workflow_page.render()

elif module == "objection_tracker":
    objection_tracker_page.render()

elif module == "dashboard":
    dashboard_page.render()

elif module == "competency":
    competency_page.render(go_to)

elif module == "professional_development":
    professional_development_page.render()

elif module == "kpi":
    kpi_page.render(go_to)

st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
st.caption("All calculations transparent and fully editable · Update with your own data")
