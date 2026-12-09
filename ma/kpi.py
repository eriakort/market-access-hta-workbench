"""Access KPI dashboard: read the numbers, then name the barrier behind the shift.

The module answers one question that access teams are asked constantly and
rarely drilled on: *something moved — what caused it?*  A learner is shown a
twelve-month series for one payer segment. Two windows are compared: months
1-6 (baseline) and months 7-12 (after whatever changed). Each candidate cause
has a signature — a step-therapy requirement roughly doubles PA volume while
cutting approvals, a rebate moves net price and leaves utilisation alone, a
mix shift moves covered lives and volume together, and so on. The engine scores
how well each signature matches the observed deltas and ranks the hypotheses.

Everything here is deterministic and offline:

* the series is **synthetic teaching data**, generated in this file from a
  per-segment baseline and the cause's effect table, so the app ships no
  patient data and no real payer performance figures;
* the case content lives in ``data/access_kpi_cases.csv`` and carries the same
  source/date discipline as the rest of the workbench — including the word
  "synthetic" in the source title, so nothing reads as a real benchmark.

Deliberately not modelled: the diagnosis is a teaching heuristic on a
manufactured series, not an epidemiological attribution method.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from functools import lru_cache

from ma import data

MONTHS = 12
SHIFT_INDEX = 7  # 1-based: months 1-6 are the baseline, 7-12 come after the change
YEAR = 2026

# A level metric counts as "did not move" below this relative change; a rate
# metric below this many absolute points. Keeps noise from scoring as a signal.
FLAT_LEVEL = 0.03
FLAT_RATE = 0.01
MAX_TOLERANCE = 0.15  # rate deltas this far from the expected shift score zero

MAX_ACTION_WORDS = 60


# ---------------------------------------------------------------- metrics
@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    kind: str  # "level" (relative change) or "rate" (absolute points)
    decimals: int
    direction: str  # "up", "down" or "" when there is no good direction
    why: str


METRICS = (
    Metric("trx", "TRx per 1,000 lives", "level", 2, "up",
           "The demand outcome every other line is supposed to protect."),
    Metric("pa", "PA submissions per 1,000 lives", "level", 2, "",
           "How much paperwork stands between a patient and therapy."),
    Metric("approval", "PA approval rate", "rate", 3, "up",
           "Whether the paperwork clears the payer's criteria."),
    Metric("abandonment", "Abandonment rate", "rate", 3, "down",
           "Patients who never fill after approval — friction, not policy."),
    Metric("days", "Days to fill", "level", 1, "down",
           "Prescription to dispense: what the patient actually experiences."),
    Metric("net", "Net price per TRx", "level", 2, "",
           "What reaches the P&L after rebates and discounts."),
    Metric("lives", "Covered lives", "level", 0, "",
           "Context: a bigger book changes every per-life number."),
)
METRIC_BY_KEY = {m.key: m for m in METRICS}


# ---------------------------------------------------------------- baselines
# Starting points for the synthetic series, one per payer segment. The ratios
# are what matters for the exercise, not the absolute scale.
BASE = {
    "Commercial": {"lives": 2_400_000, "trx": 8.40, "pa": 22.0, "approval": 0.78,
                   "abandonment": 0.12, "days": 6.5, "net": 1_450.0},
    "Medicare Part D": {"lives": 1_150_000, "trx": 12.60, "pa": 6.0, "approval": 0.86,
                        "abandonment": 0.09, "days": 4.8, "net": 395.0},
    "Medicaid": {"lives": 640_000, "trx": 6.20, "pa": 31.0, "approval": 0.71,
                 "abandonment": 0.18, "days": 9.2, "net": 310.0},
}


# ---------------------------------------------------------------- causes
@dataclass(frozen=True)
class Cause:
    code: str
    label: str
    mechanism: str
    levels: dict  # expected multiplier per level metric
    rates: dict  # expected absolute shift per rate metric


CAUSES = (
    Cause(
        "step_therapy",
        "A step-therapy requirement was added to the PA criteria",
        "New criteria force patients to fail a cheaper therapy first, so the "
        "same patients generate far more submissions and fewer approvals.",
        {"trx": 0.80, "pa": 2.20, "days": 1.60, "net": 1.00, "lives": 1.00},
        {"approval": -0.20, "abandonment": 0.13},
    ),
    Cause(
        "tier_improvement",
        "The formulary tier moved down and the copay fell",
        "A better tier removes cost friction: more fills clear, fewer patients "
        "walk away, and paperwork eases.",
        {"trx": 1.30, "pa": 0.75, "days": 0.85, "net": 0.94, "lives": 1.00},
        {"approval": 0.05, "abandonment": -0.04},
    ),
    Cause(
        "contract_rebate",
        "A confidential rebate was agreed with the payer",
        "A rebate is a price term. It moves net price and leaves utilisation, "
        "approvals and time to fill untouched.",
        {"trx": 1.00, "pa": 1.00, "days": 1.00, "net": 0.72, "lives": 1.00},
        {"approval": 0.00, "abandonment": 0.00},
    ),
    Cause(
        "mix_shift",
        "The book shifted toward lower-net-price lives",
        "Nothing in the contract changed; the denominator did. Covered lives step up, "
        "per-life use holds (so total fills grow with the book) and the blended net "
        "price falls without any price cut.",
        # Per-life rates hold: the book grows (lives +25%, so total fills grow with it)
        # and only the blended net price moves. TRx and PA are per 1,000 lives.
        {"trx": 1.00, "pa": 1.00, "days": 1.05, "net": 0.88, "lives": 1.25},
        {"approval": -0.02, "abandonment": 0.01},
    ),
    Cause(
        "reauth_shortened",
        "The reauthorisation interval was shortened",
        "The same patients come back through the gate more often: submissions "
        "and time to fill rise while approvals hold, because the criteria did not change.",
        {"trx": 0.90, "pa": 1.45, "days": 1.70, "net": 1.00, "lives": 1.00},
        {"approval": 0.00, "abandonment": 0.04},
    ),
    Cause(
        "hub_friction",
        "Specialty pharmacy or hub friction appeared",
        "The payer keeps saying yes; the loss happens between approval and "
        "dispense, so abandonment and time to fill rise while approvals hold.",
        {"trx": 0.85, "pa": 1.00, "days": 1.45, "net": 1.00, "lives": 1.00},
        {"approval": 0.00, "abandonment": 0.14},
    ),
)
CAUSE_BY_CODE = {c.code: c for c in CAUSES}


# ---------------------------------------------------------------- series
@dataclass(frozen=True)
class Month:
    month: str
    index: int
    phase: str  # "before" or "after"
    lives: int
    trx: float
    pa: float
    approval: float
    abandonment: float
    days: float
    net: float

    def value(self, key: str) -> float:
        return getattr(self, key)

    @property
    def label(self) -> str:
        return _month_label(self.month)


def _month_label(month: str) -> str:
    year, number = month.split("-")
    names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"{names[int(number) - 1]} {year[2:]}"


def _wiggle(index: int, scale: float) -> float:
    """Deterministic month-to-month noise, so the series looks real but repeats."""
    return 1.0 + scale * math.sin(1.7 * index + 0.4)


def series(case) -> tuple[Month, ...]:
    """Build the twelve-month series implied by a case's segment and cause."""
    base = BASE[case.segment]
    cause = CAUSE_BY_CODE[case.cause_code]
    out = []
    for index in range(1, MONTHS + 1):
        after = index >= SHIFT_INDEX
        levels = {}
        for key in ("lives", "trx", "pa", "days", "net"):
            factor = cause.levels.get(key, 1.0) if after else 1.0
            scale = 0.006 if key == "lives" else 0.010
            levels[key] = base[key] * factor * _wiggle(index, scale)
        rates = {}
        for key in ("approval", "abandonment"):
            shift = cause.rates.get(key, 0.0) if after else 0.0
            rates[key] = base[key] + shift + 0.004 * math.sin(1.3 * index + 1.1)
        out.append(
            Month(
                month=f"{YEAR}-{index:02d}",
                index=index,
                phase="after" if after else "before",
                lives=int(round(levels["lives"])),
                trx=round(levels["trx"], 2),
                pa=round(levels["pa"], 2),
                approval=round(min(0.98, max(0.02, rates["approval"])), 3),
                abandonment=round(min(0.98, max(0.02, rates["abandonment"])), 3),
                days=round(levels["days"], 1),
                net=round(levels["net"], 2),
            )
        )
    return tuple(out)


# ---------------------------------------------------------------- signals
@dataclass(frozen=True)
class Signal:
    key: str
    label: str
    kind: str
    before: float
    after: float
    delta: float
    flat: bool

    @property
    def text(self) -> str:
        if self.flat:
            return "no move"
        if self.kind == "level":
            return f"{self.delta:+.0%}"
        return f"{self.delta * 100:+.0f} pts"


def compare(months) -> tuple[Signal, ...]:
    """Average the two windows and describe the move for every metric."""
    before = [m for m in months if m.phase == "before"]
    after = [m for m in months if m.phase == "after"]
    if not before or not after:
        raise ValueError("a series needs both a baseline window and a post-change window")
    out = []
    for metric in METRICS:
        b = sum(m.value(metric.key) for m in before) / len(before)
        a = sum(m.value(metric.key) for m in after) / len(after)
        if metric.kind == "level":
            delta = (a - b) / b if b else 0.0
            flat = abs(delta) < FLAT_LEVEL
        else:
            delta = a - b
            flat = abs(delta) < FLAT_RATE
        out.append(Signal(metric.key, metric.label, metric.kind,
                          round(b, 3), round(a, 3), round(delta, 4), flat))
    return tuple(out)


def agreement(signal: Signal, cause: Cause) -> float:
    """How well one observed move fits one cause's expected move (0..1).

    Level metrics are compared as ratios on a log scale, so a 2.2x expected
    rise and a 2.0x observed rise are close while a flat series is not. Rate
    metrics are compared on absolute points. A metric the cause does not
    expect to move has to be flat; a metric that stays flat when the cause
    predicts a move scores nothing.
    """
    if signal.kind == "level":
        expected = cause.levels.get(signal.key, 1.0)
        if signal.flat and abs(expected - 1.0) < 1e-9:
            return 1.0
        if signal.flat or abs(expected - 1.0) < 1e-9:
            return 0.0
        observed = 1.0 + signal.delta
        if observed <= 0:
            return 0.0
        return max(0.0, 1.0 - abs(math.log(observed / expected)) / math.log(2.0))
    expected = cause.rates.get(signal.key, 0.0)
    if signal.flat and abs(expected) < 1e-9:
        return 1.0
    if signal.flat or abs(expected) < 1e-9:
        return 0.0
    return max(0.0, 1.0 - abs(signal.delta - expected) / MAX_TOLERANCE)


@dataclass(frozen=True)
class Hypothesis:
    cause: Cause
    score: float
    because: str

    @property
    def code(self) -> str:
        return self.cause.code

    @property
    def label(self) -> str:
        return self.cause.label


def _because(signals, cause) -> str:
    scored = sorted(((agreement(s, cause), s) for s in signals), key=lambda p: -p[0])
    best = [s for a, s in scored if a >= 0.8][:2]
    worst_score, worst = min(scored, key=lambda p: p[0])
    lead = "; ".join(f"{s.label} {s.text}" for s in best) or "no metric supports it"
    if worst_score < 0.5:
        return f"{lead} — but {worst.label.lower()} {worst.text} does not fit."
    return f"{lead}."


def rank(months, causes=CAUSES) -> tuple[Hypothesis, ...]:
    """Rank every cause by how well its signature matches the series."""
    signals = compare(months)
    order = {c.code: i for i, c in enumerate(causes)}
    scored = [
        Hypothesis(cause, round(sum(agreement(s, cause) for s in signals) / len(signals), 3),
                   _because(signals, cause))
        for cause in causes
    ]
    return tuple(sorted(scored, key=lambda h: (-h.score, order[h.code])))


@dataclass(frozen=True)
class Diagnosis:
    case: "Case"
    months: tuple[Month, ...]
    signals: tuple[Signal, ...]
    ranking: tuple[Hypothesis, ...]

    @property
    def top(self) -> Hypothesis:
        return self.ranking[0]

    @property
    def truth(self) -> Hypothesis:
        return self.hypothesis(self.case.cause_code)

    def hypothesis(self, code: str) -> Hypothesis:
        for h in self.ranking:
            if h.code == code:
                return h
        raise KeyError(code)

    @property
    def correct_rank(self) -> int:
        """1-based position of the true cause in the ranking."""
        return [h.code for h in self.ranking].index(self.case.cause_code) + 1

    @property
    def moved(self) -> tuple[Signal, ...]:
        return tuple(s for s in self.signals if not s.flat)


def diagnose(case) -> Diagnosis:
    months = series(case)
    return Diagnosis(case, months, compare(months), rank(months))


# ---------------------------------------------------------------- display
def fmt(metric: Metric, value: float) -> str:
    if metric.kind == "rate":
        return f"{value * 100:.1f}%"
    if metric.key in ("net", "lives"):
        return f"{value:,.0f}"
    return f"{value:.2f}" if metric.decimals == 2 else f"{value:.1f}"


def _tone(metric: Metric, signal: Signal) -> str:
    if signal.flat:
        return "neutral"
    if not metric.direction:
        return "info"
    up = signal.delta > 0
    good = up if metric.direction == "up" else not up
    return "positive" if good else "negative"


def tiles(months) -> list[dict]:
    """Latest value plus the move since the baseline window, per metric."""
    signals = {s.key: s for s in compare(months)}
    last = months[-1]
    out = []
    for metric in METRICS:
        if metric.key == "lives":
            continue
        signal = signals[metric.key]
        out.append({
            "key": metric.key,
            "label": metric.label,
            "value": fmt(metric, last.value(metric.key)),
            "delta": signal.text,
            "tone": _tone(metric, signal),
            "why": metric.why,
        })
    return out


def table_rows(months) -> list[dict]:
    return [
        {
            "Month": m.label,
            "Window": "after" if m.phase == "after" else "baseline",
            "Covered lives": f"{m.lives:,}",
            "TRx per 1,000": f"{m.trx:.2f}",
            "PA per 1,000": f"{m.pa:.2f}",
            "Approval": f"{m.approval * 100:.1f}%",
            "Abandonment": f"{m.abandonment * 100:.1f}%",
            "Days to fill": f"{m.days:.1f}",
            "Net price": f"{m.net:,.0f}",
        }
        for m in months
    ]


def indexed(months) -> list[dict]:
    """Every metric rebased to 100 on the baseline window, for one chart."""
    before = [m for m in months if m.phase == "before"]
    means = {metric.key: sum(m.value(metric.key) for m in before) / len(before)
             for metric in METRICS}
    rows = []
    for m in months:
        row = {"Month": m.label}
        for metric in METRICS:
            if metric.key == "lives":
                continue
            base = means[metric.key]
            row[metric.label] = round(100.0 * m.value(metric.key) / base, 1) if base else 100.0
        rows.append(row)
    return rows


# ---------------------------------------------------------------- content
@dataclass(frozen=True)
class Option:
    code: str
    label: str
    why: str


@dataclass(frozen=True)
class Element:
    code: str
    label: str
    keywords: tuple[str, ...]
    why: str


@dataclass(frozen=True)
class Case:
    id: str
    segment: str
    headline: str
    question: str
    options: tuple[Option, ...]
    cause_code: str
    evidence_note: str
    action_prompt: str
    elements: tuple[Element, ...]
    model_action: str
    source_title: str
    source_url: str
    last_verified: str
    verified: str

    @property
    def option_codes(self) -> tuple[str, ...]:
        return tuple(o.code for o in self.options)

    def option(self, code: str) -> Option:
        for o in self.options:
            if o.code == code:
                return o
        raise KeyError(code)


def _chunks(spec: str) -> list[str]:
    return [c.strip() for c in spec.split(";;") if c.strip()]


def _option(spec: str) -> Option:
    code, label, why = [p.strip() for p in spec.split("|")]
    return Option(code, label, why)


def _element(spec: str) -> Element:
    code, label, keywords, why = [p.strip() for p in spec.split("|")]
    words = tuple(k.strip().lower() for k in keywords.split("+") if k.strip())
    if not words:
        raise ValueError(f"required element {code!r} has no keywords")
    return Element(code, label, words, why)


@lru_cache(maxsize=1)
def cases() -> tuple[Case, ...]:
    """Load and validate the case file once; fail loudly on a bad edit."""
    out = []
    for row in data.access_kpi_cases().itertuples(index=False):
        options = tuple(_option(c) for c in _chunks(row.options))
        elements = tuple(_element(c) for c in _chunks(row.required_elements))
        if len(options) < 2:
            raise ValueError(f"case {row.case_id!r} needs at least two options")
        if not elements:
            raise ValueError(f"case {row.case_id!r} has no required elements")
        if row.cause_code not in CAUSE_BY_CODE:
            raise ValueError(f"case {row.case_id!r} names an unknown cause {row.cause_code!r}")
        if row.cause_code not in {o.code for o in options}:
            raise ValueError(f"case {row.case_id!r} does not offer its own cause as an option")
        if row.segment not in BASE:
            raise ValueError(f"case {row.case_id!r} names an unknown segment {row.segment!r}")
        if not row.source_url.startswith("https://"):
            raise ValueError(f"case {row.case_id!r} needs an https source")
        out.append(
            Case(
                id=row.case_id,
                segment=row.segment,
                headline=row.headline,
                question=row.question,
                options=options,
                cause_code=row.cause_code,
                evidence_note=row.evidence_note,
                action_prompt=row.action_prompt,
                elements=elements,
                model_action=row.model_action,
                source_title=row.source_title,
                source_url=row.source_url,
                last_verified=row.last_verified,
                verified=row.verified,
            )
        )
    if not out:
        raise ValueError("data/access_kpi_cases.csv is empty")
    ids = [c.id for c in out]
    if len(ids) != len(set(ids)):
        raise ValueError("data/access_kpi_cases.csv has duplicate case ids")
    return tuple(out)


def case_by_id(case_id: str) -> Case:
    for case in cases():
        if case.id == case_id:
            return case
    raise KeyError(case_id)


# ---------------------------------------------------------------- scoring
@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # "high" or "medium"
    title: str
    message: str
    fix: str


@dataclass(frozen=True)
class CaseAssessment:
    case_id: str
    choice: str
    correct: bool
    coverage: float
    score: float
    verdict: str
    tone: str
    covered: tuple[str, ...]
    missing: tuple[str, ...]
    findings: tuple[Finding, ...]


CHOICE_POINTS = 60.0
ACTION_POINTS = 40.0
FULL_COVERAGE = 0.75


def _present(text: str, phrase: str) -> bool:
    """Whole-word match, so 'pa' does not fire inside 'separate'."""
    return re.search(rf"(?<![\w-]){re.escape(phrase)}(?![\w-])", text, re.IGNORECASE) is not None


def words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][\w'-]*", text or ""))


def assess(case: Case, choice: str, action: str) -> CaseAssessment:
    """Score a learner's pick and their written action."""
    if choice not in case.option_codes:
        raise ValueError(f"{choice!r} is not an option in case {case.id!r}")
    diag = diagnose(case)
    correct = choice == case.cause_code
    text = action or ""
    covered, missing = [], []
    for element in case.elements:
        if any(_present(text, keyword) for keyword in element.keywords):
            covered.append(element.label)
        else:
            missing.append(element.label)
    coverage = len(covered) / len(case.elements) if case.elements else 0.0
    score = CHOICE_POINTS * (1.0 if correct else 0.0) + ACTION_POINTS * coverage
    verdict, tone = _verdict(correct, coverage)

    findings = []
    if not correct:
        chosen = diag.hypothesis(choice)
        findings.append(Finding(
            "cause", "high",
            f"{diag.truth.label} fits the series better",
            f"You picked {chosen.label}. That signature scores {chosen.score:.2f} "
            f"against the series; the barrier that actually fits scores {diag.truth.score:.2f}. "
            f"{chosen.cause.mechanism}",
            f"Re-read the move in {diag.moved[0].label.lower()} and check which "
            f"metrics did *not* move — that is what separates the two.",
        ))
    if missing:
        first = next(e for e in case.elements if e.label == missing[0])
        findings.append(Finding(
            "action", "medium",
            "The action plan is missing a step",
            "A named barrier is not yet an action plan. Missing: "
            + ", ".join(missing) + ".",
            first.why,
        ))
    if words(text) > MAX_ACTION_WORDS:
        findings.append(Finding(
            "length", "medium",
            "Longer than the room you will get",
            f"{words(text)} words against a {MAX_ACTION_WORDS}-word brief. "
            "Access decisions get a paragraph, not a page.",
            "Cut the setup and lead with the barrier, the economics and the ask.",
        ))
    return CaseAssessment(case.id, choice, correct, round(coverage, 3), round(score, 1),
                          verdict, tone, tuple(covered), tuple(missing), tuple(findings))


def _verdict(correct: bool, coverage: float) -> tuple[str, str]:
    if correct and coverage >= FULL_COVERAGE:
        return "Interview-ready read", "positive"
    if correct:
        return "Right barrier, thin action plan", "caution"
    if coverage >= FULL_COVERAGE:
        return "Good plan for the wrong barrier", "negative"
    return "Not yet a diagnosis", "negative"


def case_markdown(case: Case, assessment: CaseAssessment) -> str:
    diag = diagnose(case)
    lines = [
        f"# {case.segment} — {case.headline}",
        "",
        f"**Case:** {case.id} · **Verdict:** {assessment.verdict} · "
        f"**Score:** {assessment.score:.0f}/100",
        "",
        f"## {case.question}",
        "",
    ]
    lines += [f"- {o.label}" for o in case.options]
    lines += ["", "## What the numbers say", ""]
    lines += [f"- {s.label}: {s.text}" for s in diag.signals if not s.flat]
    lines += [
        "",
        f"**Barrier:** {diag.truth.label}",
        "",
        case.evidence_note,
        "",
        "## Model action",
        "",
        case.model_action,
        "",
        f"*{case.source_title} — verified {case.last_verified}.*",
    ]
    return "\n".join(lines)
