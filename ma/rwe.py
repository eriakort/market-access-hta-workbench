"""Real-world evidence: emulating a target trial, and the biases that break it.

A deterministic claims-shaped cohort with a known reference estimate. The
learner assembles a design; this module reports what that design estimates,
which of the classic biases it triggers and which way it pushes the answer,
and a STaRT-RWE-style checklist of what a reviewer would still ask for.

The cohort is generated from a fixed seed, so every number on the page is
reproducible and the tests can assert exact behaviour. Nothing here touches
Streamlit: pure functions over plain dataclasses.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

YEAR = 365.0
ADMIN_END = 730.0

# --------------------------------------------------------------------- cohort


@dataclass(frozen=True)
class Patient:
    """One patient in a claims-shaped table.

    ``rx_day`` is the first GLP-1 prescription (None if never treated),
    ``alt_day`` the first metformin prescription (None if lifestyle only).
    ``gap`` is a period of disenrolment during which events are not captured.
    ``frailty`` is the unmeasured severity that drives both treatment and the
    outcome: it is the confounder no claims analysis can see directly.
    """

    pid: int
    dx_day: int
    rx_day: int | None
    alt_day: int | None
    event_day: int | None
    end_day: int
    gap: tuple[int, int] | None
    age: int
    female: bool
    hba1c: float
    prior_cvd: bool
    prior_event: bool
    visits: int
    frailty: float
    competing_event_day: int | None = None


def _draw_event(rng: random.Random, entry: int, rx: int | None, hazard: float,
                hr_after: float) -> int | None:
    """Time to MACE under a piecewise hazard: ``hazard``, then ``hr_after`` on drug."""
    t = rng.expovariate(hazard / YEAR)
    if rx is not None and entry + t > rx:
        t = (rx - entry) + rng.expovariate(hazard * hr_after / YEAR)
    day = entry + t
    return int(round(day)) if day <= ADMIN_END else None


def make_cohort(n: int = 2400, seed: int = 20261209) -> list[Patient]:
    """A deterministic cohort in which the sickest patients are the treated ones."""
    rng = random.Random(seed)
    out: list[Patient] = []
    for pid in range(n):
        frailty = rng.random()
        age = min(90, max(32, int(48 + 30 * frailty + rng.gauss(0, 8))))
        visits = max(0, int(2 + 16 * frailty + rng.gauss(0, 2)))
        hba1c = round(7.0 + 3.0 * frailty + rng.gauss(0, 0.7), 1)
        prior_cvd = rng.random() < 0.05 + 0.30 * frailty
        prior_event = rng.random() < 0.02 + 0.12 * frailty
        dx_day = rng.randint(0, 180)
        lifestyle = rng.random() < 0.25
        alt_day = None if lifestyle else dx_day + rng.randint(0, 30)
        hazard = (0.015 + 0.16 * frailty + (0.05 if age >= 70 else 0.0)
                  + (0.09 if prior_cvd else 0.0) + max(0.0, hba1c - 8.0) * 0.015
                  + (0.25 if prior_event else 0.0))
        rx = dx_day + rng.randint(20, 260) if rng.random() < 0.10 + 0.50 * frailty else None
        event_day = _draw_event(rng, dx_day, rx, hazard, 0.70)
        # Simulate non-MACE death as a competing event. If death occurs first,
        # the later MACE cannot occur; retain the death date for CIF analyses.
        death_hazard = (0.008 + 0.025 * frailty + (0.035 if age >= 70 else 0.0)
                        + (0.04 if prior_cvd else 0.0))
        death_time = dx_day + rng.expovariate(death_hazard / YEAR)
        competing_event_day = int(round(death_time)) if death_time <= ADMIN_END else None
        if (competing_event_day is not None and event_day is not None
                and competing_event_day < event_day):
            event_day = None
        # A patient who has an event before their first prescription never
        # becomes a user: only survivors of the wait reach treatment.
        if rx is not None and (
            (event_day is not None and event_day <= rx)
            or (competing_event_day is not None and competing_event_day <= rx)
        ):
            rx = None
        gap = None
        if rng.random() < 0.10 + 0.25 * frailty:
            start = dx_day + rng.randint(120, 500)
            gap = (start, start + rng.randint(30, 90))
        end_day = float(ADMIN_END)
        if rng.random() < 0.08:
            end_day = min(end_day, dx_day + rng.randint(200, 700))
        out.append(Patient(
            pid=pid, dx_day=dx_day, rx_day=rx, alt_day=alt_day, event_day=event_day,
            end_day=int(end_day), gap=gap, age=age, female=rng.random() < 0.5, hba1c=hba1c,
            prior_cvd=prior_cvd, prior_event=prior_event, visits=visits, frailty=frailty,
            competing_event_day=competing_event_day,
        ))
    return out


# --------------------------------------------------------------------- design

INDEX_RULES = {
    "rx": "First prescription (new-user)",
    "dx": "First diagnosis code",
    "random": "A random day in follow-up",
}
COMPARATORS = {
    "active": "Active comparator (metformin initiators)",
    "nonuser": "Non-users of GLP-1",
}
ADJUSTERS = {
    "age": "Age band",
    "sex": "Sex",
    "hba1c": "Baseline HbA1c",
    "prior_cvd": "Prior cardiovascular disease",
    "visits": "Pre-index visit frequency",
}


@dataclass(frozen=True)
class Design:
    """The learner's emulated trial. Every field maps to a named pitfall."""

    index_rule: str = "rx"
    comparator: str = "active"
    adjust: tuple[str, ...] = ("age", "prior_cvd", "visits")
    censor_gaps: bool = True
    exclude_prior_event: bool = True

    def label(self) -> str:
        return f"{INDEX_RULES[self.index_rule]} · {COMPARATORS[self.comparator]}"


def reference_design() -> Design:
    """The design a good protocol would pre-specify."""
    return Design(index_rule="rx", comparator="active",
                  adjust=("age", "sex", "prior_cvd", "visits", "hba1c"),
                  censor_gaps=True, exclude_prior_event=True)


def _index(design: Design, p: Patient) -> int | None:
    if design.index_rule == "dx":
        return p.dx_day
    if design.index_rule == "random":
        return p.dx_day + (p.pid * 37) % 300
    if p.rx_day is not None:
        return p.rx_day
    if p.alt_day is not None:
        return p.alt_day
    # Untreated patients still need an index date comparable in the pathway.
    return p.dx_day + (p.pid * 13) % 120


def _arm(design: Design, p: Patient) -> str | None:
    if design.index_rule == "dx":
        return "exposed" if p.rx_day is not None else "comparator"
    if design.index_rule == "random":
        index = _index(design, p)
        if p.rx_day is not None and index is not None and p.rx_day <= index:
            return "exposed"
        return "comparator"
    if p.rx_day is not None:
        return "exposed"
    if design.comparator == "active":
        return "comparator" if p.alt_day is not None else None
    return "comparator" if p.alt_day is None else None


def _strata(p: Patient, adjust: tuple[str, ...]) -> tuple[str, ...]:
    key: list[str] = []
    if "age" in adjust:
        key.append("A" if p.age >= 70 else ("B" if p.age >= 55 else "C"))
    if "prior_cvd" in adjust:
        key.append("cvd" if p.prior_cvd else "free")
    if "visits" in adjust:
        key.append(f"v{min(2, p.visits // 8)}")
    if "sex" in adjust:
        key.append("F" if p.female else "M")
    if "hba1c" in adjust:
        key.append("hi" if p.hba1c >= 8.5 else "lo")
    return tuple(key) or ("all",)


@dataclass
class Analysis:
    """What one design estimates, plus the structural evidence of its flaws."""

    n_exposed: int = 0
    n_comparator: int = 0
    events_exposed: int = 0
    events_comparator: int = 0
    risk_exposed: float = 0.0        # per cent
    risk_comparator: float = 0.0     # per cent
    rd: float = 0.0                  # percentage points, exposed minus comparator
    strata_used: int = 0
    immortal_days: int = 0           # exposed person-days before treatment
    prevalent: int = 0               # exposed already treated at index
    events_in_gap: int = 0           # events a gap-ignoring design cannot see
    followup_days: int = 0


def _window(design: Design, p: Patient, index: int) -> tuple[int, int, bool]:
    """(start, stop, event_visible) for one patient under one design."""
    start = int(index)
    stop = int(min(p.end_day, index + YEAR))
    visible = True
    if p.gap:
        g0, g1 = p.gap
        if design.censor_gaps:
            if g1 > start:
                stop = min(stop, max(start, g0))
        elif g0 <= (p.event_day or -1) < g1:
            # The event happens while disenrolled: the claims are silent.
            visible = False
            stop = min(stop, g0)
    return start, stop, visible


def analyse(cohort: list[Patient], design: Design) -> Analysis:
    """Estimate the risk difference, standardised over the chosen adjusters."""
    cells: dict[tuple, dict[str, list[int]]] = {}
    result = Analysis()
    for p in cohort:
        if design.exclude_prior_event and p.prior_event:
            continue
        index = _index(design, p)
        arm = _arm(design, p)
        if index is None or arm is None:
            continue
        start, stop, visible = _window(design, p, index)
        if stop <= start:
            continue
        event = p.event_day
        observed = bool(event is not None and start <= event <= stop and visible)
        if (not design.censor_gaps and p.gap and event is not None
                and p.gap[0] <= event < p.gap[1]):
            result.events_in_gap += 1
        if arm == "exposed":
            result.n_exposed += 1
            result.events_exposed += int(observed)
            if p.rx_day is not None and design.index_rule in ("dx", "random"):
                result.immortal_days += max(0, min(p.rx_day, stop) - start)
            if p.rx_day is not None and p.rx_day < start:
                result.prevalent += 1
        else:
            result.n_comparator += 1
            result.events_comparator += int(observed)
        result.followup_days += stop - start
        cell = cells.setdefault(_strata(p, design.adjust), {"e": [0, 0], "c": [0, 0]})
        if arm == "exposed":
            cell["e"][0] += 1
            cell["e"][1] += int(observed)
        else:
            cell["c"][0] += 1
            cell["c"][1] += int(observed)

    total = result.n_exposed + result.n_comparator
    if not total:
        return result
    num_e = num_c = 0.0
    weight = 0.0
    for cell in cells.values():
        ne, ec = cell["e"]
        nc, cc = cell["c"]
        if ne == 0 or nc == 0:
            continue
        w = (ne + nc) / total
        num_e += w * ec / ne
        num_c += w * cc / nc
        weight += w
        result.strata_used += 1
    if weight:
        result.risk_exposed = 100.0 * num_e / weight
        result.risk_comparator = 100.0 * num_c / weight
        result.rd = result.risk_exposed - result.risk_comparator
    return result


# ------------------------------------------------------------------- findings


@dataclass(frozen=True)
class Finding:
    """One bias the design triggers, with the direction it pushes the answer."""

    code: str
    title: str
    severity: str
    mechanism: str
    message: str
    fix: str


def findings(design: Design, a: Analysis) -> list[Finding]:
    """Every classic pitfall the design walks into, in plain language."""
    out: list[Finding] = []
    if design.index_rule == "dx" and a.immortal_days > 0:
        out.append(Finding(
            code="IMMORTAL_TIME", title="Immortal time bias", severity="negative",
            mechanism="Adds guaranteed event-free person-time to the exposed arm.",
            message=(f"Follow-up starts at the diagnosis code, but the prescription comes later: "
                     f"{a.immortal_days / YEAR:.0f} exposed person-years were guaranteed event-free "
                     f"before treatment began. Those days sit in the denominator with no possible event."),
            fix="Start follow-up at treatment initiation (or at the first eligible date for the "
                "comparator), never at the diagnosis code.",
        ))
    if design.index_rule == "random" and a.prevalent > 0:
        out.append(Finding(
            code="PREVALENT_USER", title="Prevalent-user bias", severity="negative",
            mechanism="Selects long-term survivors into the exposed arm.",
            message=(f"{a.prevalent} of {a.n_exposed} exposed patients were already on treatment at "
                     f"index. Long-term survivors are over-represented, so the arm is depleted of the "
                     f"patients who would have had the event early."),
            fix="Require new use at index: everyone must be treatment-free in a washout window "
                "before the index date.",
        ))
    if design.comparator == "nonuser":
        out.append(Finding(
            code="CONFOUNDING_INDICATION", title="Confounding by indication", severity="negative",
            mechanism="Compares sicker treated patients with healthier untreated patients.",
            message=("GLP-1 is prescribed to the sickest patients, and non-users are the ones who "
                     "never needed intensification. Comparing against non-use compares sick with "
                     "well, not drug with drug."),
            fix="Use an active comparator: patients starting the alternative therapy at the same "
                "point in the treatment pathway.",
        ))
    if not design.censor_gaps and a.events_in_gap > 0:
        out.append(Finding(
            code="INFORMATIVE_CENSORING", title="Informative censoring", severity="caution",
            mechanism="Drops events but keeps their time at risk.",
            message=(f"{a.events_in_gap} events fell inside a period of disenrolment and never reach "
                     f"the dataset, while the time at risk stays in the denominator. Disenrolment "
                     f"tracks illness, so the loss is not random."),
            fix="Censor at the first gap in enrolment and report the censoring rate by arm.",
        ))
    if "visits" not in design.adjust:
        out.append(Finding(
            code="RESIDUAL_CONFOUNDING", title="Residual confounding by health-seeking", severity="caution",
            mechanism="Leaves the health-seeking pathway unadjusted.",
            message=("Patients who see their doctor more often are both more likely to be prescribed "
                     "and more likely to have the event captured. Leaving visit frequency out of the "
                     "adjustment set leaves that pathway open."),
            fix="Adjust for pre-index visit frequency as a proxy for health-seeking and surveillance.",
        ))
    if not design.exclude_prior_event:
        out.append(Finding(
            code="PREVALENT_EVENT", title="Prevalent outcome at baseline", severity="caution",
            mechanism="Mixes prevention with recurrence in the same cohort.",
            message=("Patients who already had the outcome before index are included, so the cohort "
                     "mixes prevention with recurrence and the baseline risk no longer matches the "
                     "question."),
            fix="Exclude anyone with the outcome in the washout window before the index date.",
        ))
    return out


# ------------------------------------------------------------------ checklist


@dataclass(frozen=True)
class ChecklistItem:
    code: str
    item: str
    status: str          # "pass" | "partial" | "fail"
    note: str


def checklist(design: Design) -> list[ChecklistItem]:
    """A STaRT-RWE-style read of the protocol the design implies."""
    items: list[ChecklistItem] = []

    items.append(ChecklistItem(
        "ELIGIBILITY", "Eligibility applied before the index date",
        "pass" if design.exclude_prior_event else "fail",
        "Prior outcome excluded." if design.exclude_prior_event
        else "Prior outcome left in the cohort.",
    ))
    items.append(ChecklistItem(
        "INDEX", "Index date anchored on treatment initiation",
        "pass" if design.index_rule == "rx" else "fail",
        {"rx": "New-user, treatment-anchored.", "dx": "Anchored on the diagnosis code.",
         "random": "Anchored on an arbitrary day."}[design.index_rule],
    ))
    items.append(ChecklistItem(
        "COMPARATOR", "Active comparator at the same line of therapy",
        "pass" if design.comparator == "active" else "fail",
        "Metformin initiators." if design.comparator == "active" else "Non-users of GLP-1.",
    ))
    items.append(ChecklistItem(
        "WASHOUT", "New-user requirement with a washout window",
        "pass" if design.index_rule == "rx" else "partial",
        "Treatment-free before index." if design.index_rule == "rx"
        else "Prevalent users can enter the exposed arm.",
    ))
    measured = [k for k in design.adjust if k != "visits"]
    items.append(ChecklistItem(
        "CONFOUNDERS", "Pre-specified confounders measured pre-index",
        "pass" if len(measured) >= 3 else ("partial" if measured else "fail"),
        f"{len(measured)} measured confounder(s) in the adjustment set.",
    ))
    items.append(ChecklistItem(
        "SURVEILLANCE", "Health-seeking and surveillance adjusted for",
        "pass" if "visits" in design.adjust else "fail",
        "Visit frequency included." if "visits" in design.adjust else "Not adjusted.",
    ))
    items.append(ChecklistItem(
        "CENSORING", "Disenrolment and gaps handled as censoring",
        "pass" if design.censor_gaps else "fail",
        "Censored at the first gap." if design.censor_gaps else "Gaps ignored: events lost.",
    ))
    return items


def score(items: list[ChecklistItem]) -> int:
    """Checklist score out of 100: pass = 1, partial = 0.5, fail = 0."""
    weight = sum({"pass": 1.0, "partial": 0.5, "fail": 0.0}[i.status] for i in items)
    return int(round(100 * weight / len(items))) if items else 0


# -------------------------------------------------------------------- compare


@dataclass
class Comparison:
    """The learner's estimate beside the reference estimate."""

    design: Design
    analysis: Analysis
    reference: Analysis
    findings: list[Finding]
    items: list[ChecklistItem]
    score: int

    @property
    def bias(self) -> float:
        return self.analysis.rd - self.reference.rd

    @property
    def direction(self) -> str:
        if abs(self.bias) < 0.25:
            return "no material difference"
        return "flatters the drug" if self.bias < 0 else "penalises the drug"


def evaluate(cohort: list[Patient], design: Design) -> Comparison:
    reference = analyse(cohort, reference_design())
    analysis = analyse(cohort, design)
    items = checklist(design)
    return Comparison(design=design, analysis=analysis, reference=reference,
                      findings=findings(design, analysis), items=items, score=score(items))
