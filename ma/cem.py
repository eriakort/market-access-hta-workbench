"""Cost-effectiveness model (CEM) engine: a three-state Markov cohort model.

States: progression-free (PF), progressed (P), dead (D). Annual cycles.
The treatment acts as a hazard ratio on PF -> P. Everything is vectorised so the
same code runs the deterministic model (scalars) and the probabilistic
sensitivity analysis (arrays of draws).

All default inputs are illustrative teaching values, not data for any real drug.
"""
import math

import numpy as np
import pandas as pd

STATES = ["Progression-free", "Progressed", "Dead"]

DEFAULTS = {
    "horizon": 20,          # years (= cycles)
    "p_prog": 0.20,         # annual P(PF -> P) on comparator
    "p_die_pf": 0.02,       # annual P(PF -> D)
    "p_die_prog": 0.15,     # annual P(P -> D)
    "hr": 0.65,             # treatment hazard ratio on PF -> P
    "hr_lo": 0.50,          # 95% CI of the HR (used in DSA and PSA)
    "hr_hi": 0.85,
    "waning": "None",       # "None" | "Stops at once" | "Fades linearly"
    "wane_start": 5,        # year the effect starts to wane
    "wane_end": 10,         # year the effect is fully gone (linear waning only)
    "max_tx_years": 0,      # stopping rule: max years on treatment (0 = treat until progression)
    "c_drug": 7000.0,       # annual drug cost, new treatment (list price)
    "c_comp": 2000.0,       # annual drug cost, comparator
    "c_pf": 3000.0,         # annual other costs in PF
    "c_prog": 12000.0,      # annual costs in P
    "u_pf": 0.80,           # utility in PF
    "u_prog": 0.60,         # utility in P
    "dr_cost": 0.035,       # annual discount rate, costs
    "dr_qaly": 0.035,       # annual discount rate, health effects
}
WANING = ["None", "Stops at once", "Fades linearly"]

LABELS = {
    "p_prog": "P(progression) per year, comparator",
    "p_die_pf": "P(death) per year, progression-free",
    "p_die_prog": "P(death) per year, progressed",
    "hr": "Hazard ratio (treatment effect)",
    "c_comp": "Comparator drug cost / year",
    "c_pf": "Other costs / year, progression-free",
    "c_prog": "Costs / year, progressed",
    "u_pf": "Utility, progression-free",
    "u_prog": "Utility, progressed",
    "dr_cost": "Discount rate, costs",
    "dr_qaly": "Discount rate, QALYs",
    "horizon": "Time horizon (years)",
}


# ---------- core model ----------
def effect_remaining(params):
    """Fraction of the log-HR still active in each cycle (length = horizon)."""
    T = int(params["horizon"])
    t = np.arange(T)
    mode = params.get("waning", "None")
    start = params.get("wane_start", T)
    if mode == "Stops at once":
        return np.where(t < start, 1.0, 0.0)
    if mode == "Fades linearly":
        end = max(params.get("wane_end", start + 1), start + 1)
        return np.clip((end - t) / (end - start), 0.0, 1.0)
    return np.ones(T)


def _arm(params, treated):
    """Run one arm. Returns dict of discounted cost, qaly, undiscounted life-years and the trace."""
    p = params
    T = int(p["horizon"])
    keys = ["p_prog", "p_die_pf", "p_die_prog", "hr", "c_drug", "c_comp", "c_pf", "c_prog", "u_pf", "u_prog"]
    shape = np.broadcast(*[np.asarray(p[k], dtype=float) for k in keys]).shape
    pf, pr = np.ones(shape), np.zeros(shape)
    trace = [(pf, pr, np.zeros(shape))]
    rate = -np.log(1.0 - np.asarray(p["p_prog"], dtype=float))
    remaining = effect_remaining(p)
    cost = np.zeros(shape)
    qaly = np.zeros(shape)
    ly = np.zeros(shape)
    max_tx = int(p.get("max_tx_years", 0) or 0)
    for t in range(T):
        if treated:
            hr_t = np.asarray(p["hr"], dtype=float) ** remaining[t]
            p_prog_t = 1.0 - np.exp(-rate * hr_t)
        else:
            p_prog_t = np.asarray(p["p_prog"], dtype=float)
        p_prog_t = np.minimum(p_prog_t, 1.0 - np.asarray(p["p_die_pf"], dtype=float))
        new_pf = pf * (1.0 - p["p_die_pf"] - p_prog_t)
        new_pr = pr * (1.0 - p["p_die_prog"]) + pf * p_prog_t
        # half-cycle correction: average occupancy at start and end of the cycle
        avg_pf, avg_pr = (pf + new_pf) / 2, (pr + new_pr) / 2
        if treated:
            on_drug = 1.0 if (max_tx == 0 or t < max_tx) else 0.0
            drug = p["c_drug"] * on_drug
        else:
            drug = p["c_comp"]
        dfc = 1.0 / (1.0 + p["dr_cost"]) ** (t + 0.5)
        dfq = 1.0 / (1.0 + p["dr_qaly"]) ** (t + 0.5)
        cost = cost + dfc * (avg_pf * (p["c_pf"] + drug) + avg_pr * p["c_prog"])
        qaly = qaly + dfq * (avg_pf * p["u_pf"] + avg_pr * p["u_prog"])
        ly = ly + avg_pf + avg_pr
        pf, pr = new_pf, new_pr
        trace.append((pf, pr, 1.0 - pf - pr))
    return {"cost": cost, "qaly": qaly, "ly": ly, "trace": trace}


def run(params):
    """Deterministic results for both arms (scalars)."""
    comp, trt = _arm(params, False), _arm(params, True)
    out = {
        "comp_cost": float(comp["cost"]), "comp_qaly": float(comp["qaly"]), "comp_ly": float(comp["ly"]),
        "trt_cost": float(trt["cost"]), "trt_qaly": float(trt["qaly"]), "trt_ly": float(trt["ly"]),
    }
    out["inc_cost"] = out["trt_cost"] - out["comp_cost"]
    out["inc_qaly"] = out["trt_qaly"] - out["comp_qaly"]
    out["inc_ly"] = out["trt_ly"] - out["comp_ly"]
    out["icer"] = icer(out["inc_cost"], out["inc_qaly"])
    return out


def icer(inc_cost, inc_qaly):
    """ICER, or +inf when the new treatment is dominated / gives no QALY gain."""
    if inc_qaly <= 0:
        return math.inf
    return inc_cost / inc_qaly


def describe_icer(inc_cost, inc_qaly):
    if inc_qaly <= 0 and inc_cost >= 0:
        return "Dominated (costs more, no QALY gain)"
    if inc_qaly >= 0 and inc_cost <= 0:
        return "Dominant (saves money, gains QALYs)"
    if inc_qaly < 0:
        return f"Fewer QALYs, saves {abs(inc_cost / inc_qaly):,.0f} per QALY lost"
    return f"{inc_cost / inc_qaly:,.0f} per QALY"


def trace_frame(params):
    """Long DataFrame of state occupancy by year, for both arms."""
    rows = []
    for arm, treated in (("Comparator", False), ("New treatment", True)):
        for year, (pf, pr, dd) in enumerate(_arm(params, treated)["trace"]):
            for state, val in zip(STATES, (pf, pr, dd)):
                rows.append({"Year": year, "Arm": arm, "State": state, "Proportion": float(val)})
    return pd.DataFrame(rows)


def threshold_price(params, threshold):
    """Annual drug cost at which the ICER equals the threshold (cost is linear in price).

    Returns None if the treatment gives no QALY gain (no price can make it cost-effective).
    """
    base = run({**params, "c_drug": 0.0})
    if base["inc_qaly"] <= 0:
        return None
    one = run({**params, "c_drug": 1.0})
    slope = one["inc_cost"] - base["inc_cost"]  # discounted cost per unit of annual price
    if slope <= 0:
        return None
    return (threshold * base["inc_qaly"] - base["inc_cost"]) / slope


# ---------- deterministic sensitivity analysis ----------
def dsa_ranges(params):
    """Low/high values for one-way sensitivity analysis."""
    p = params
    return {
        "hr": (p["hr_lo"], p["hr_hi"]),
        "p_prog": (p["p_prog"] * 0.75, min(p["p_prog"] * 1.25, 0.95)),
        "p_die_pf": (p["p_die_pf"] * 0.75, p["p_die_pf"] * 1.25),
        "p_die_prog": (p["p_die_prog"] * 0.75, min(p["p_die_prog"] * 1.25, 0.99)),
        "c_comp": (p["c_comp"] * 0.75, p["c_comp"] * 1.25),
        "c_pf": (p["c_pf"] * 0.75, p["c_pf"] * 1.25),
        "c_prog": (p["c_prog"] * 0.75, p["c_prog"] * 1.25),
        "u_pf": (max(p["u_pf"] - 0.05, 0.0), min(p["u_pf"] + 0.05, 1.0)),
        "u_prog": (max(p["u_prog"] - 0.05, 0.0), min(p["u_prog"] + 0.05, 1.0)),
        "dr_cost": (0.0, 0.06),
        "dr_qaly": (0.0, 0.06),
        "horizon": (max(int(p["horizon"]) // 2, 1), min(int(p["horizon"]) * 2, 50)),
    }


def tornado(params, threshold):
    """One-way DSA on ICER and net monetary benefit, sorted by NMB swing (largest first)."""
    base = run(params)
    rows = []
    for key, (lo, hi) in dsa_ranges(params).items():
        r_lo, r_hi = run({**params, key: lo}), run({**params, key: hi})
        nmb_lo = r_lo["inc_qaly"] * threshold - r_lo["inc_cost"]
        nmb_hi = r_hi["inc_qaly"] * threshold - r_hi["inc_cost"]
        rows.append({
            "key": key, "Parameter": LABELS[key], "Low value": lo, "High value": hi,
            "ICER at low": r_lo["icer"], "ICER at high": r_hi["icer"],
            "NMB at low": nmb_lo, "NMB at high": nmb_hi, "Swing": abs(nmb_hi - nmb_lo),
            "Changes decision": (nmb_lo >= 0) != (nmb_hi >= 0),
        })
    df = pd.DataFrame(rows).sort_values("Swing", ascending=False).reset_index(drop=True)
    df.attrs["base_icer"] = base["icer"]
    df.attrs["base_nmb"] = base["inc_qaly"] * threshold - base["inc_cost"]
    return df


# ---------- probabilistic sensitivity analysis ----------
def beta_params(mean, se):
    """Method-of-moments beta parameters."""
    var = se ** 2
    if not 0 < mean < 1 or var >= mean * (1 - mean):
        raise ValueError("Beta needs 0 < mean < 1 and se^2 < mean(1 - mean).")
    k = mean * (1 - mean) / var - 1
    return mean * k, (1 - mean) * k


def gamma_params(mean, se):
    """Method-of-moments gamma (shape, scale)."""
    if mean <= 0 or se <= 0:
        raise ValueError("Gamma needs positive mean and se.")
    shape = (mean / se) ** 2
    return shape, mean / shape


PSA_DISTRIBUTIONS = [
    ("p_prog", "Beta", "SE = 10% of mean"),
    ("p_die_pf", "Beta", "SE = 10% of mean"),
    ("p_die_prog", "Beta", "SE = 10% of mean"),
    ("u_pf", "Beta", "SE = 10% of mean"),
    ("u_prog", "Beta", "SE = 10% of mean"),
    ("c_comp", "Gamma", "SE = 20% of mean"),
    ("c_pf", "Gamma", "SE = 20% of mean"),
    ("c_prog", "Gamma", "SE = 20% of mean"),
    ("hr", "Log-normal", "from the 95% CI"),
]


def draw(params, n, seed=0, se_prob=0.10, se_cost=0.20):
    """Draw n parameter sets. Drug prices, discount rates and horizon stay fixed."""
    rng = np.random.default_rng(seed)
    out = dict(params)
    for key, dist, _ in PSA_DISTRIBUTIONS:
        m = params[key]
        if dist == "Beta":
            a, b = beta_params(m, se_prob * min(m, 1 - m))
            out[key] = rng.beta(a, b, n)
        elif dist == "Gamma":
            k, s = gamma_params(m, se_cost * m)
            out[key] = rng.gamma(k, s, n)
        else:
            sd = (math.log(params["hr_hi"]) - math.log(params["hr_lo"])) / (2 * 1.959964)
            out[key] = np.exp(rng.normal(math.log(m), sd, n))
    return out


def psa(params, n=1000, seed=0):
    """Probabilistic sensitivity analysis: one row per simulation."""
    drawn = draw(params, n, seed)
    comp, trt = _arm(drawn, False), _arm(drawn, True)
    df = pd.DataFrame({
        "comp_cost": comp["cost"], "comp_qaly": comp["qaly"],
        "trt_cost": trt["cost"], "trt_qaly": trt["qaly"],
    })
    df["inc_cost"] = df["trt_cost"] - df["comp_cost"]
    df["inc_qaly"] = df["trt_qaly"] - df["comp_qaly"]
    return df


def prob_cost_effective(sims, threshold):
    return float(((sims["inc_qaly"] * threshold - sims["inc_cost"]) > 0).mean())


def ceac(sims, thresholds):
    return pd.DataFrame({"Threshold": thresholds,
                         "P(cost-effective)": [prob_cost_effective(sims, t) for t in thresholds]})


def evpi(sims, threshold):
    """Per-patient expected value of perfect information at the threshold."""
    nmb_c = sims["comp_qaly"] * threshold - sims["comp_cost"]
    nmb_t = sims["trt_qaly"] * threshold - sims["trt_cost"]
    return float(np.maximum(nmb_c, nmb_t).mean() - max(nmb_c.mean(), nmb_t.mean()))


# ---------- localisation ----------
# Reference-case settings, checked on 9 Dec 2026 against the agencies' own guidance.
COUNTRY_CASES = {
    "England (NICE)": {
        "dr_cost": 0.035, "dr_qaly": 0.035,
        "perspective": "NHS and personal social services costs; all health effects on patients (and carers when relevant).",
        "note": "NICE has said it intends to move to 1.5% once wider issues are resolved; 3.5% still applies.",
        "source": "NICE health technology evaluations: the manual (PMG36), section 4",
        "url": "https://www.nice.org.uk/process/pmg36/chapter/economic-evaluation-2/",
    },
    "Canada (CDA-AMC)": {
        "dr_cost": 0.015, "dr_qaly": 0.015,
        "perspective": "Publicly funded health care payer.",
        "note": "Guidelines are the 4th edition (2017), published when the agency was called CADTH.",
        "source": "Guidelines for the Economic Evaluation of Health Technologies: Canada, 4th ed.",
        "url": "https://cda-amc.ca/sites/default/files/pdf/"
               "guidelines_for_the_economic_evaluation_of_health_technologies_canada_4th_ed.pdf",
    },
    "Netherlands (Zorginstituut)": {
        "dr_cost": 0.03, "dr_qaly": 0.015,
        "perspective": "Societal (includes costs outside health care, e.g. productivity and informal care).",
        "note": "Differential discounting: costs 3%, effects 1.5% (2024 guideline).",
        "source": "Zorginstituut Nederland, Guideline for economic evaluations in healthcare (2024)",
        "url": "https://english.zorginstituutnederland.nl/binaries/zinl-eng/documenten/reports/2024/01/16/"
               "guideline-for-economic-evaluations-in-healthcare/Guideline+for+economic+evaluations+in+healthcare.pdf",
    },
    "France (HAS)": {
        "dr_cost": 0.025, "dr_qaly": 0.025,
        "perspective": "Collective perspective; a health-system perspective only if justified.",
        "note": "2.5% for horizons under 30 years; beyond 30 years the rate falls gradually to a 1.5% floor. "
                "This app applies 2.5% throughout and does not model the decline.",
        "source": "HAS, Choices in methods for economic evaluation (2020)",
        "url": "https://has-sante.fr/upload/docs/application/pdf/2020-11/"
               "methodological_guidance_2020_-choices_in_methods_for_economic_evaluation.pdf",
    },
}

# What usually changes when a global model is adapted for a country. General practice, not a rule.
LOCALISE_ITEMS = [
    ("Comparator (standard of care)", True,
     "Current practice differs by country; the comparator is usually set by the national scope or PICO."),
    ("Unit costs and resource use", True, "Costs must use national tariffs and local care pathways."),
    ("Discount rates", True, "Each agency sets its own reference-case rates (see the table above)."),
    ("Perspective (which costs count)", True,
     "Payer perspective in England and Canada; societal in the Netherlands; collective in France."),
    ("Utility value set", True, "Agencies usually prefer their national EQ-5D value set where one exists."),
    ("Background mortality (life tables)", True, "General-population mortality comes from national life tables."),
    ("Relative treatment effect (hazard ratio)", False,
     "Relative effects from trials are usually assumed to transfer; baseline risk is what gets localised."),
    ("Model structure (health states)", False,
     "Usually kept, unless the local clinical pathway is genuinely different."),
]


def score_localisation(answers):
    """answers: dict item -> bool (user thinks it must change). Returns (correct, total, wrong items)."""
    wrong = [item for item, must, _ in LOCALISE_ITEMS if answers.get(item, False) != must]
    return len(LOCALISE_ITEMS) - len(wrong), len(LOCALISE_ITEMS), wrong


# ---------- payer objections ----------
# Each objection maps to a scenario (parameter overrides) so the user can see its effect.
OBJECTIONS = [
    {
        "id": "waning",
        "objection": "The treatment effect won't last beyond the trial follow-up.",
        "scenario": {"waning": "Fades linearly", "wane_start": 3, "wane_end": 8},
        "scenario_label": "Effect fades from year 3, gone by year 8",
        "answer": [
            "Show the observed hazards over follow-up: is there any sign the HR is drifting towards 1?",
            "Present waning scenarios yourself before the committee asks; pick a base case you can defend.",
            "If the ICER only holds with a lifelong effect, consider a stopping rule or managed access to collect data.",
        ],
    },
    {
        "id": "horizon",
        "objection": "Most of your QALY gain comes from extrapolation, not observed data.",
        "scenario": {"horizon": 5},
        "scenario_label": "Horizon cut to 5 years",
        "answer": [
            "Report the share of incremental QALYs gained within vs beyond trial follow-up.",
            "Justify the extrapolation with external data (registries, longer-term trials) and clinical opinion.",
            "Keep a lifetime horizon in the base case if the agency requires it, but show the truncated scenario.",
        ],
    },
    {
        "id": "utility",
        "objection": "Your progression-free utility is higher than published values for this population.",
        "scenario": {"u_pf": 0.72},
        "scenario_label": "Progression-free utility 0.72",
        "answer": [
            "Explain the source (trial EQ-5D, value set, timing of questionnaires) and why it suits this population.",
            "Check whether utilities exceed general-population norms for the same age; cap them if so.",
            "Show the ICER with the literature value; if the decision holds, say so plainly.",
        ],
    },
    {
        "id": "comparator",
        "objection": "Your comparator went generic last year; its price in your model is out of date.",
        "scenario": {"c_comp": 500.0},
        "scenario_label": "Comparator drug cost falls to 500 / year",
        "answer": [
            "Use the current national price (tariff or list) and say when it was checked.",
            "Anticipate generic or biosimilar entry within the horizon and show it as a scenario.",
            "A cheaper comparator raises your incremental cost one-for-one; know the threshold price after the change.",
        ],
    },
    {
        "id": "progcost",
        "objection": "Your progressed-state costs look inflated, which flatters your drug.",
        "scenario": {"c_prog": 8000.0},
        "scenario_label": "Progressed-state costs cut by a third",
        "answer": [
            "Trace each cost item to a national tariff and a resource-use source.",
            "Separate drug costs of later lines (often the biggest driver) from care costs.",
            "Show the tornado: if this parameter barely moves the ICER, the objection matters less.",
        ],
    },
    {
        "id": "uncertainty",
        "objection": "The ICER is below the threshold, but the uncertainty is too large to recommend routine use.",
        "scenario": None,
        "scenario_label": "See the PSA tab: probability cost-effective and EVPI",
        "answer": [
            "Report the probability of being cost-effective at the threshold and the CEAC, not just the point ICER.",
            "Use EVPI to show whether more research is worth it and which parameters drive the uncertainty.",
            "Offer a managed access agreement or an outcomes-based deal to resolve the key uncertainty.",
        ],
    },
    {
        "id": "price",
        "objection": "At list price this is not cost-effective. What are you prepared to do?",
        "scenario": None,
        "scenario_label": "See the threshold price on the Build tab",
        "answer": [
            "Know your threshold price before the meeting and the discount it implies.",
            "Decide in advance whether a simple discount, a cap or an outcomes-based deal fits the uncertainty.",
            "Check the discount against international reference pricing before offering it.",
        ],
    },
]
