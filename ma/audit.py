"""Model audit: find the planted defects in a submitted cost-effectiveness model.

This is the inverse of :mod:`ma.markov`. There the learner builds a model; here
they are handed one that a colleague has submitted for review and must decide
which of its features are genuine, evidenceable defects.

Two design rules make the exercise honest:

  * **Nothing is hard-coded as "the answer".** Every verdict comes from
    :func:`diagnose`, which inspects the case's own numbers. A candidate
    statement is a defect if and only if the check it points at fires, so the
    marking scheme cannot drift away from the model it describes.
  * **Every defect carries a consequence.** :func:`impact` re-runs the model as
    submitted and after repair, so the learner sees what the defect did to the
    ICER rather than being told that it mattered.

No Streamlit import: the page in ``ma/pages/audit.py`` only collects selections
and formats these results, and ``tests/test_audit.py`` exercises the engine
directly.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Sequence

import numpy as np

from ma import markov

TOL = 1e-6
MAX_REPAIR_CYCLES = 400

#: Domains from the Philips et al. (2004) checklist and AdViSHE, used to group
#: the defects and to frame what a reviewer actually looks for.
FRAMEWORK: tuple[tuple[str, str], ...] = (
    ("Structure",
     "Is the state space exhaustive and mutually exclusive, and is every transition "
     "clinically possible? Are dead states absorbing?"),
    ("Data",
     "Are probabilities, costs and utilities sourced, and do they apply to the cycle "
     "length the model actually uses?"),
    ("Consistency",
     "Are costs and outcomes discounted at the same rate, and is the same perspective "
     "held across both arms?"),
    ("Extrapolation",
     "Does the horizon cover the relevant lifetime? If it does not, is the truncation "
     "acknowledged rather than called 'lifetime'?"),
    ("Transparency",
     "Can a reviewer re-derive every number, and are the claims in the methods section "
     "true of the model that was run?"),
)

FRAMEWORK_SOURCE = (
    "Philips Z, Bojke L, Sculpher M, Claxton K, Golder S. Good practice guidelines for "
    "decision-analytic modelling in health technology assessment. Health Economics 2006;15:1–21. "
    "AdViSHE (Assessment of the Validation Status of Health-Economic decision models), 2016."
)


# ---------------------------------------------------------------------------
# Case definition
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StateSpec:
    """A health state in the submitted model (cost per cycle, utility per year)."""

    name: str
    cost: float
    utility: float
    dead: bool = False


@dataclass(frozen=True)
class Candidate:
    """A statement the learner can mark as a defect.

    ``check`` names the diagnostic that decides it. ``check is None`` marks a
    distractor: something a reviewer might *feel* is wrong but cannot evidence
    from the model, so marking it is a false alarm rather than diligence.
    """

    id: str
    text: str
    check: str | None
    domain: str
    note: str = ""


@dataclass(frozen=True)
class AuditCase:
    """One submitted model, exactly as handed over (defects included)."""

    key: str
    title: str
    product: str
    setting: str
    currency: str
    claims: tuple[str, ...]
    brief: str
    treated_states: tuple[StateSpec, ...]
    control_states: tuple[StateSpec, ...]
    treated: tuple[tuple[float, ...], ...]
    control: tuple[tuple[float, ...], ...]
    treated_start: str
    control_start: str
    cycles: int
    cycle_length: float
    claims_half_cycle: bool
    applies_half_cycle: bool
    cost_discount: float
    outcome_discount: float
    rates_are_annual: bool
    claims_lifetime: bool
    candidates: tuple[Candidate, ...]
    threshold: float = 30_000.0

    @property
    def horizon_years(self) -> float:
        return self.cycles * self.cycle_length


# ---------------------------------------------------------------------------
# Matrix helpers
# ---------------------------------------------------------------------------


def _array(matrix: Sequence[Sequence[float]]) -> np.ndarray:
    return np.asarray(matrix, dtype=float)


def _row_normalise(matrix: np.ndarray) -> np.ndarray:
    """Force every row to sum to 1, the repair for a row that does not."""
    out = np.array(matrix, dtype=float)
    totals = out.sum(axis=1)
    for i, total in enumerate(totals):
        if total <= TOL:
            out[i, :] = 0.0
            out[i, i] = 1.0
        else:
            out[i, :] = out[i, :] / total
    return out


def _absorbing(matrix: np.ndarray, index: int) -> np.ndarray:
    """Make one state absorbing, the repair for a dead state patients can leave."""
    out = np.array(matrix, dtype=float)
    out[index, :] = 0.0
    out[index, index] = 1.0
    return out


def _annual_to_cycle(matrix: np.ndarray, length: float) -> np.ndarray:
    """Convert annual probabilities to per-cycle probabilities for a cycle length."""
    converted = 1.0 - (1.0 - np.clip(matrix, 0.0, 1.0)) ** length
    return _row_normalise(converted)


def _start_vector(states: Sequence[StateSpec], name: str) -> np.ndarray:
    vector = np.zeros(len(states), dtype=float)
    vector[[s.name for s in states].index(name)] = 1.0
    return vector


def _trace(matrix: np.ndarray, start: np.ndarray, cycles: int) -> np.ndarray:
    """Cohort distribution at the start and end of every cycle (unnormalised)."""
    out = np.zeros((cycles + 1, matrix.shape[0]), dtype=float)
    out[0] = start
    for t in range(cycles):
        out[t + 1] = out[t] @ matrix
    return out


def _dead_indices(states: Sequence[StateSpec]) -> list[int]:
    return [i for i, s in enumerate(states) if s.dead]


def _alive_share(matrix: np.ndarray, states: Sequence[StateSpec], start: str,
                 cycles: int) -> float:
    """Share of the cohort not in a dead state after ``cycles`` cycles."""
    trace = _trace(matrix, _start_vector(states, start), cycles)
    dead = _dead_indices(states)
    end = trace[-1]
    if not dead:
        return float(end.sum())
    return float(end.sum() - end[dead].sum())


def _totals(states: Sequence[StateSpec], matrix: np.ndarray, start: str, cycles: int,
            cycle_length: float, discount: float, half_cycle: bool) -> tuple[float, float]:
    """Discounted cost and QALYs for one arm, exactly as the spec states them."""
    trace = _trace(matrix, _start_vector(states, start), cycles)
    exposure = (trace[:-1] + trace[1:]) / 2.0 if half_cycle else trace[:-1]
    offset = 0.5 if half_cycle else 0.0
    factors = 1.0 / (1.0 + discount) ** ((np.arange(cycles) + offset) * cycle_length)
    cost = exposure @ np.array([s.cost for s in states], dtype=float)
    qaly = exposure @ np.array([s.utility for s in states], dtype=float) * cycle_length
    return float(cost @ factors), float(qaly @ factors)


# ---------------------------------------------------------------------------
# Diagnostics — every verdict is computed, never asserted
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    """The result of one diagnostic on one case."""

    check: str
    domain: str
    breached: bool
    evidence: str
    fix: str
    severity: str = "Material"


def _check_row_sums(case: AuditCase) -> Finding:
    """Does every transition row sum to 1? If not, probability mass is created."""
    for label, states, matrix, start in (
        ("drug arm", case.treated_states, _array(case.treated), case.treated_start),
        ("comparator", case.control_states, _array(case.control), case.control_start),
    ):
        totals = matrix.sum(axis=1)
        bad = [i for i, total in enumerate(totals) if abs(total - 1.0) > TOL]
        if bad:
            i = bad[0]
            mass = float(_trace(matrix, _start_vector(states, start), case.cycles)[-1].sum())
            return Finding(
                check="row_sums", domain="Structure", breached=True,
                evidence=(f"The {label}'s **{states[i].name}** row sums to {totals[i]:.3f}. "
                          f"Each cycle {abs(totals[i] - 1) * 100:.0f} percentage points of cohort are "
                          f"created from nothing, so after {case.cycles} cycles the arm holds "
                          f"{mass:.2f} patients per starting patient — cost and QALYs are both inflated."),
                fix=("Renormalise the row so it sums to 1 (each cell divided by the row total), "
                     "then check the resulting trace still behaves clinically."),
            )
    return Finding("row_sums", "Structure", False,
                   "Every transition row sums to 1 within rounding.", "No action needed.")


def _check_dead_absorbing(case: AuditCase) -> Finding:
    """Can patients leave a dead state? If so the cohort never fully dies."""
    for label, states, matrix in (
        ("drug arm", case.treated_states, _array(case.treated)),
        ("comparator", case.control_states, _array(case.control)),
    ):
        for i, state in enumerate(states):
            if not state.dead:
                continue
            if not np.isclose(matrix[i, i], 1.0, atol=TOL):
                leaving = float(1.0 - matrix[i, i])
                target = int(np.argmax(np.where(np.arange(len(states)) == i, -1.0, matrix[i])))
                return Finding(
                    check="dead_absorbing", domain="Structure", breached=True,
                    evidence=(f"In the {label}, {leaving:.1%} of the cohort leaves **{state.name}** "
                              f"each cycle and returns to **{states[target].name}**. Death is not a "
                              "one-way door, so the model resurrects patients and accrues further cost "
                              "and QALYs for them."),
                    fix=(f"Make {state.name} absorbing: a self-transition of 1 and zero probability "
                         "on every other cell in that row."),
                )
    return Finding("dead_absorbing", "Structure", False,
                   "Every state flagged dead is absorbing.", "No action needed.")


def _check_discount_parity(case: AuditCase) -> Finding:
    """Are costs and outcomes discounted at the same rate?"""
    if abs(case.cost_discount - case.outcome_discount) <= TOL:
        return Finding("discount_parity", "Consistency", False,
                       f"Costs and QALYs are both discounted at {case.outcome_discount:.1%}.",
                       "No action needed.")
    offset = 0.5 if case.applies_half_cycle else 0.0
    factors = 1.0 / (1.0 + max(case.cost_discount, case.outcome_discount)) ** (
        (np.arange(case.cycles) + offset) * case.cycle_length)
    overstated = 1.0 / float(factors.mean()) - 1.0
    cheaper, dearer = sorted((case.cost_discount, case.outcome_discount))
    return Finding(
        check="discount_parity", domain="Consistency", breached=True,
        evidence=(f"Costs are discounted at {cheaper:.1%} while QALYs are discounted at {dearer:.1%}. "
                  f"An undiscounted numerator against a discounted denominator inflates the ICER by "
                  f"roughly {overstated:.0%} at this horizon."),
        fix="Discount both streams at the same rate — 3.5% per year for a NICE-style reference case.",
    )


def _check_cycle_coherence(case: AuditCase) -> Finding:
    """Are annual probabilities used on cycles shorter than a year?"""
    if not case.rates_are_annual or np.isclose(case.cycle_length, 1.0):
        return Finding("cycle_coherence", "Data", False,
                       "Transition probabilities are on the same time basis as the cycle length.",
                       "No action needed.")
    states = case.treated_states
    matrix = _array(case.treated)
    row = [s.name for s in states].index(case.treated_start)
    dead = _dead_indices(states)
    # Quote the death probability from the start state: the most consequential
    # conversion, and the one a reviewer can check by hand.
    if dead and matrix[row, dead[0]] > TOL:
        annual = float(matrix[row, dead[0]])
        what = f"{states[dead[0]].name.lower()} probability"
    else:
        off_diagonal = [matrix[row, j] for j in range(len(states)) if j != row]
        annual = float(max(off_diagonal)) if off_diagonal else 0.0
        what = "transition probability"
    per_cycle = 1.0 - (1.0 - annual) ** case.cycle_length
    return Finding(
        check="cycle_coherence", domain="Data", breached=True,
        evidence=(f"Annual probabilities are applied unchanged to {case.cycle_length:g}-year cycles. "
                  f"A {annual:.1%} annual {what} is {per_cycle:.2%} per cycle, not {annual:.1%}: "
                  f"over {case.cycles} cycles the model implies "
                  f"{(1 - annual) ** case.cycles:.0%} survival where the annual rate implies "
                  f"{(1 - annual) ** case.horizon_years:.0%}."),
        fix=(f"Convert every probability: p_cycle = 1 - (1 - p_annual) ^ {case.cycle_length:g}, then "
             "renormalise each row so it still sums to 1."),
    )


def _check_half_cycle(case: AuditCase) -> Finding:
    """Does the model do what the methods section says about half-cycle correction?"""
    if case.claims_half_cycle and not case.applies_half_cycle:
        return Finding(
            check="half_cycle", domain="Transparency", breached=True,
            evidence=("The cover note says the model is half-cycle corrected, but the submitted "
                      "settings apply no correction: every state is credited a full cycle in the "
                      "cycle a patient enters it, which overstates early cost and QALYs."),
            fix="Either apply the correction or delete the claim from the methods section — a claim "
                "that the model does not implement is the defect a reviewer will find first.",
        )
    if case.applies_half_cycle and not case.claims_half_cycle:
        return Finding(
            check="half_cycle", domain="Transparency", breached=True,
            evidence="The model applies a half-cycle correction that the methods section never mentions.",
            fix="State the correction in the methods section, or remove it.",
            severity="Minor",
        )
    return Finding("half_cycle", "Transparency", False,
                   "The half-cycle claim matches what the model applies.", "No action needed.")


def _check_horizon(case: AuditCase) -> Finding:
    """Does a 'lifetime' horizon actually run to (near) extinction?"""
    if not case.claims_lifetime:
        return Finding("horizon", "Extrapolation", False,
                       f"The model declares a fixed {case.horizon_years:g}-year horizon rather than a "
                       "lifetime one, so truncation is disclosed.", "No action needed.")
    # Isolate the horizon question: normalise rows and absorb the dead state first,
    # so a row-sum or dead-state defect cannot be blamed on the horizon.
    matrix = _array(case.treated)
    for i in _dead_indices(case.treated_states):
        matrix = _absorbing(_row_normalise(matrix), i)
    alive = _alive_share(matrix, case.treated_states, case.treated_start, case.cycles)
    if alive > 0.05:
        return Finding(
            check="horizon", domain="Extrapolation", breached=True,
            evidence=(f"The cover note calls this a lifetime horizon, but {alive:.0%} of the cohort is "
                      f"still alive after {case.horizon_years:g} years. Costs and QALYs beyond that "
                      "point are never accrued, so the drug's long-run benefit is cut off."),
            fix=("Extend the horizon until the cohort is (near) extinct — or state plainly that the "
                 "analysis is truncated at the trial's follow-up."),
        )
    return Finding("horizon", "Extrapolation", False,
                   f"Only {alive:.1%} of the cohort is alive at the end of the horizon.",
                   "No action needed.")


def _check_arm_cost_symmetry(case: AuditCase) -> Finding:
    """Is the comparator charged for the treated arm's therapy?"""
    control_names = {s.name for s in case.control_states}
    treated_only = [s for s in case.treated_states if s.name not in control_names and s.cost > 0]
    if not treated_only:
        return Finding("arm_cost_symmetry", "Consistency", False,
                       "Both arms use the same state set, so therapy costs cannot leak between them.",
                       "No action needed.")
    control_costs = {s.name: s.cost for s in case.control_states}
    for state in treated_only:
        for name, cost in control_costs.items():
            if np.isclose(cost, state.cost, atol=0.5):
                return Finding(
                    check="arm_cost_symmetry", domain="Consistency", breached=True,
                    evidence=(f"The comparator's **{name}** state is costed at {case.currency}{cost:,.0f} "
                              f"per cycle — the same as the drug arm's **{state.name}**, a state the "
                              "comparator never enters. The therapy's cost is being charged to standard "
                              "care, which flatters the incremental cost."),
                    fix=("Cost the comparator from standard-care resource use only; the therapy's cost "
                         "belongs to the treated arm alone."),
                )
    return Finding("arm_cost_symmetry", "Consistency", False,
                   "No comparator state is costed at a treated-arm-only cost.", "No action needed.")


#: Registered diagnostics. A candidate is a defect if and only if its check fires.
CHECKS: tuple[tuple[str, Callable[[AuditCase], Finding]], ...] = (
    ("row_sums", _check_row_sums),
    ("dead_absorbing", _check_dead_absorbing),
    ("discount_parity", _check_discount_parity),
    ("cycle_coherence", _check_cycle_coherence),
    ("half_cycle", _check_half_cycle),
    ("horizon", _check_horizon),
    ("arm_cost_symmetry", _check_arm_cost_symmetry),
)


def diagnose(case: AuditCase) -> dict[str, Finding]:
    """Run every diagnostic on a case, keyed by check name."""
    return {name: check(case) for name, check in CHECKS}


# ---------------------------------------------------------------------------
# Repair and impact
# ---------------------------------------------------------------------------


def _repaired_arm(states: Sequence[StateSpec], matrix: np.ndarray, start: str,
                  case: AuditCase, cycles: int) -> markov.MarkovModel:
    """One arm with every structural defect repaired, as a runnable model."""
    m = _row_normalise(matrix)
    for i in _dead_indices(states):
        m = _absorbing(m, i)
    if case.rates_are_annual and not np.isclose(case.cycle_length, 1.0):
        m = _annual_to_cycle(m, case.cycle_length)
        for i in _dead_indices(states):
            m = _absorbing(m, i)
    discount = case.outcome_discount if case.outcome_discount > 0 else case.cost_discount
    return markov.MarkovModel(
        name="repaired",
        states=tuple(markov.State(name=s.name, cost=s.cost, utility=s.utility, dead=s.dead) for s in states),
        transition=m,
        start=tuple(_start_vector(states, start)),
        cycles=cycles,
        cycle_length=case.cycle_length,
        discount_rate=discount,
        half_cycle=True,
    )


def _cycles_for_lifetime(case: AuditCase) -> int:
    """Cycles needed for a 'lifetime' claim to actually reach extinction."""
    if not case.claims_lifetime:
        return case.cycles
    needed = case.cycles
    while needed < MAX_REPAIR_CYCLES:
        matrix = _array(case.treated)
        for i in _dead_indices(case.treated_states):
            matrix = _absorbing(_row_normalise(matrix), i)
        if _alive_share(matrix, case.treated_states, case.treated_start, needed) <= 0.01:
            break
        needed += max(1, int(round(1.0 / max(case.cycle_length, TOL))))
    return min(needed, MAX_REPAIR_CYCLES)


def _corrected_control_states(case: AuditCase) -> tuple[StateSpec, ...]:
    """Comparator states with any therapy cost that leaked across arms removed.

    Where a comparator state is costed at the same value as a state only the
    treated arm enters, the comparator is re-costed from the treated arm's
    same-named state — its own standard-care resource use.
    """
    if not _check_arm_cost_symmetry(case).breached:
        return tuple(case.control_states)
    treated_costs = {s.name: s.cost for s in case.treated_states}
    control_names = {s.name for s in case.control_states}
    therapy_costs = [s.cost for s in case.treated_states
                     if s.name not in control_names and s.cost > 0]
    fixed = []
    for state in case.control_states:
        leaked = any(np.isclose(state.cost, c, atol=0.5) for c in therapy_costs)
        if leaked and state.name in treated_costs:
            fixed.append(replace(state, cost=treated_costs[state.name]))
        else:
            fixed.append(state)
    return tuple(fixed)


def repair(case: AuditCase) -> tuple[markov.MarkovModel, markov.MarkovModel]:
    """The submitted model rebuilt with every diagnosed defect corrected.

    The result is a real :class:`markov.MarkovModel`, so the constructor's own
    validation proves the repair is internally consistent.
    """
    cycles = _cycles_for_lifetime(case)
    treated = _repaired_arm(case.treated_states, _array(case.treated), case.treated_start, case, cycles)
    control = _repaired_arm(_corrected_control_states(case), _array(case.control),
                            case.control_start, case, cycles)
    return treated, control


@dataclass(frozen=True)
class Impact:
    """What the defects did to the answer."""

    cost_submitted: float
    qaly_submitted: float
    icer_submitted: float
    cost_repaired: float
    qaly_repaired: float
    icer_repaired: float
    status_repaired: str
    horizon_repaired: float
    note: str

    @property
    def icer_moved(self) -> float:
        if not np.isfinite(self.icer_submitted) or not np.isfinite(self.icer_repaired):
            return float("nan")
        return self.icer_repaired - self.icer_submitted


def impact(case: AuditCase) -> Impact:
    """Evaluate the model as submitted and after repair, and say what changed."""
    cost_t, qaly_t = _totals(case.treated_states, _array(case.treated), case.treated_start,
                             case.cycles, case.cycle_length, case.cost_discount, case.applies_half_cycle)
    cost_c, qaly_c = _totals(case.control_states, _array(case.control), case.control_start,
                             case.cycles, case.cycle_length, case.cost_discount, case.applies_half_cycle)
    d_cost, d_qaly = cost_t - cost_c, qaly_t - qaly_c
    icer_submitted = d_cost / d_qaly if abs(d_qaly) > TOL else float("inf")

    treated, control = repair(case)
    repaired = markov.compare(treated, control, threshold=case.threshold)

    if not np.isfinite(icer_submitted):
        note = "As submitted the model produces no finite ICER, so nothing downstream is usable."
    elif repaired.icer < icer_submitted:
        note = (f"Repairing the defects lowers the ICER from {icer_submitted:,.0f} to "
                f"{repaired.icer:,.0f}: the defects were flattering the product.")
    elif repaired.icer > icer_submitted:
        note = (f"Repairing the defects raises the ICER from {icer_submitted:,.0f} to "
                f"{repaired.icer:,.0f}: the defects were understating cost or overstating benefit.")
    else:
        note = "The defects leave the ICER almost unchanged here — which is worth knowing, not ignoring."

    return Impact(
        cost_submitted=cost_t, qaly_submitted=qaly_t, icer_submitted=float(icer_submitted),
        cost_repaired=repaired.treatment.discounted_cost,
        qaly_repaired=repaired.treatment.discounted_qaly,
        icer_repaired=float(repaired.icer),
        status_repaired=repaired.status(), horizon_repaired=treated.horizon_years, note=note,
    )


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AuditResult:
    """Marking of one audit attempt."""

    findings: dict[str, Finding]
    found: tuple[str, ...]
    missed: tuple[str, ...]
    false_alarms: tuple[str, ...]
    cleared: tuple[str, ...]
    precision: float
    recall: float
    score: float
    verdict: str

    @property
    def defects(self) -> int:
        return len(self.found) + len(self.missed)


def flaw_candidates(case: AuditCase) -> tuple[Candidate, ...]:
    """Candidates that point at a diagnostic (whether or not it fires)."""
    return tuple(c for c in case.candidates if c.check is not None)


def defect_ids(case: AuditCase) -> tuple[str, ...]:
    """Candidate ids that are genuine defects in this case."""
    findings = diagnose(case)
    return tuple(c.id for c in case.candidates if c.check and findings[c.check].breached)


def score(case: AuditCase, selected: Sequence[str]) -> AuditResult:
    """Mark a selection of candidate ids against the computed defects."""
    findings = diagnose(case)
    chosen = set(selected)
    found, missed, false_alarms, cleared = [], [], [], []
    for candidate in case.candidates:
        is_defect = bool(candidate.check) and findings[candidate.check].breached
        picked = candidate.id in chosen
        if is_defect and picked:
            found.append(candidate.id)
        elif is_defect:
            missed.append(candidate.id)
        elif picked:
            false_alarms.append(candidate.id)
        else:
            cleared.append(candidate.id)

    precision = len(found) / (len(found) + len(false_alarms)) if (found or false_alarms) else 0.0
    recall = len(found) / (len(found) + len(missed)) if (found or missed) else 1.0
    if not found:
        score_value = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
        score_value = round(100 * f1, 1)

    if score_value >= 90:
        verdict = "Reviewer-ready: you found the defects that would stop this model at scrutiny."
    elif score_value >= 70:
        verdict = "Solid: the material defects are yours, with some noise around the edges."
    elif score_value >= 40:
        verdict = "Partial: at least one defect that changes the decision went unnoticed."
    else:
        verdict = "Not yet: the model's answer rests on defects this audit did not catch."

    return AuditResult(findings=findings, found=tuple(found), missed=tuple(missed),
                       false_alarms=tuple(false_alarms), cleared=tuple(cleared),
                       precision=precision, recall=recall, score=score_value, verdict=verdict)


def candidate(case: AuditCase, candidate_id: str) -> Candidate:
    for c in case.candidates:
        if c.id == candidate_id:
            return c
    raise ValueError(f"no candidate {candidate_id!r} in case {case.key!r}")


# ---------------------------------------------------------------------------
# The two model packs
# ---------------------------------------------------------------------------

_OBESITY = AuditCase(
    key="obesity",
    title="Obesity · tirzepatide vs standard care",
    product="Tirzepatide",
    setting="NICE-style single technology appraisal, 20-year horizon",
    currency="€",
    brief=(
        "A colleague has submitted this model for the UK appraisal. Their cover note claims: "
        "a **lifetime horizon**; **half-cycle correction applied**; **costs and QALYs both "
        "discounted at 3.5%**; and **annual transition probabilities with a one-year cycle**."
    ),
    claims=(
        "Lifetime horizon",
        "Half-cycle correction applied",
        "Costs and QALYs both discounted at 3.5%",
        "Annual probabilities, one-year cycle",
    ),
    treated_states=(
        StateSpec("On treatment", 2140.0, 0.82),
        StateSpec("Off treatment", 620.0, 0.74),
        StateSpec("Dead", 0.0, 0.0, dead=True),
    ),
    control_states=(
        StateSpec("On treatment", 2140.0, 0.82),
        StateSpec("Off treatment", 620.0, 0.74),
        StateSpec("Dead", 0.0, 0.0, dead=True),
    ),
    treated=(
        (0.880, 0.110, 0.090),   # sums to 1.080 — the planted structure defect
        (0.020, 0.910, 0.070),
        (0.000, 0.000, 1.000),
    ),
    control=(
        (0.010, 0.890, 0.100),   # comparator never receives the drug: stays off treatment
        (0.010, 0.890, 0.100),
        (0.000, 0.000, 1.000),
    ),
    treated_start="On treatment",
    control_start="Off treatment",
    cycles=20,
    cycle_length=1.0,
    claims_half_cycle=True,
    applies_half_cycle=False,   # planted transparency defect
    cost_discount=0.035,
    outcome_discount=0.035,
    rates_are_annual=True,
    claims_lifetime=True,       # planted extrapolation defect
    candidates=(
        Candidate("a1", "The drug arm's 'On treatment' row sums to 1.08, so probability mass is created every cycle.",
                  "row_sums", "Structure"),
        Candidate("a2", "The cover note promises a lifetime horizon, but a sizeable share of the cohort is still alive when it ends.",
                  "horizon", "Extrapolation"),
        Candidate("a3", "The discount rate of 3.5% is wrong: NICE requires 1.5% for costs and 3.5% only for outcomes.",
                  None, "Consistency",
                  "The reference case discounts costs and outcomes at the same 3.5%. Marking this is a false alarm — "
                  "and a reviewer who hears it will stop trusting the rest of your audit."),
        Candidate("a4", "The methods section claims half-cycle correction, but no correction is applied.",
                  "half_cycle", "Transparency"),
        Candidate("a5", "Because the ICER comes out above the threshold, the model itself is invalid.",
                  None, "Extrapolation",
                  "An ICER above threshold is a *result*, not a defect. Conflating the two is the most common "
                  "way an audit loses credibility."),
        Candidate("a6", "A 20-year horizon is too long for obesity; it should be cut to 10 years.",
                  None, "Extrapolation",
                  "Horizon length is a judgement, and here it is the wrong direction: the real problem is that "
                  "the horizon is called lifetime while still truncating."),
    ),
)

_ONCOLOGY = AuditCase(
    key="oncology",
    title="Oncology · CAR-T vs standard care (quarterly cycles)",
    product="CAR-T therapy",
    setting="UK-style appraisal, quarterly cycles, 10-year declared horizon",
    currency="£",
    brief=(
        "A second submission, this time a one-off cell therapy modelled in **quarterly** cycles. "
        "The cover note claims: **probabilities converted to the cycle length**; **'Dead' is "
        "absorbing**; **costs and outcomes discounted at 3.5%**; and **the comparator is costed "
        "from standard care, not from the trial arm**."
    ),
    claims=(
        "Probabilities converted to quarterly cycles",
        "'Dead' is absorbing",
        "Costs and outcomes both discounted at 3.5%",
        "Comparator costed from standard care",
    ),
    treated_states=(
        StateSpec("Post-infusion", 3900.0, 0.62),
        StateSpec("Progression-free", 380.0, 0.80),
        StateSpec("Progressed", 1850.0, 0.55),
        StateSpec("Dead", 0.0, 0.0, dead=True),
    ),
    control_states=(
        StateSpec("Progression-free", 380.0, 0.80),
        StateSpec("Progressed", 3900.0, 0.55),   # therapy cost leaks into the comparator
        StateSpec("Dead", 0.0, 0.0, dead=True),
    ),
    treated=(
        (0.000, 0.900, 0.070, 0.030),
        (0.000, 0.940, 0.050, 0.010),
        (0.000, 0.000, 0.970, 0.030),
        (0.000, 0.000, 0.030, 0.970),   # dead is not absorbing
    ),
    control=(
        (0.860, 0.100, 0.040),
        (0.000, 0.970, 0.030),
        (0.000, 0.000, 1.000),
    ),
    treated_start="Post-infusion",
    control_start="Progression-free",
    cycles=40,
    cycle_length=0.25,
    claims_half_cycle=True,
    applies_half_cycle=True,
    cost_discount=0.0,          # costs undiscounted against discounted QALYs
    outcome_discount=0.035,
    rates_are_annual=True,      # annual probabilities on quarterly cycles
    claims_lifetime=False,
    candidates=(
        Candidate("b1", "Patients can leave the 'Dead' state and return to 'Progressed'.",
                  "dead_absorbing", "Structure"),
        Candidate("b2", "Annual transition probabilities were applied to quarterly cycles without conversion.",
                  "cycle_coherence", "Data"),
        Candidate("b3", "Costs are undiscounted while QALYs are discounted at 3.5%.",
                  "discount_parity", "Consistency"),
        Candidate("b4", "Quarterly cycles are inappropriate for a one-off therapy, so the cycle length is a defect.",
                  None, "Structure",
                  "Cycle length is a modelling choice, not a defect. The defect is that annual probabilities "
                  "were dropped into quarterly cycles unconverted — that is what you can evidence."),
        Candidate("b5", "The comparator is charged the therapy's own per-cycle cost.",
                  "arm_cost_symmetry", "Consistency"),
        Candidate("b6", "The ICER should have been reported per responder rather than per QALY.",
                  None, "Data",
                  "A different analysis, not a defect in this one. Useful to raise as a *suggestion*, "
                  "not as an audit finding."),
        Candidate("b7", "A utility of 0.55 in progressed disease is too optimistic to be credible.",
                  None, "Data",
                  "A judgement about the source, not something you can demonstrate from the model. "
                  "Evidenceable audits win arguments; taste does not."),
    ),
)

CASES: tuple[AuditCase, ...] = (_OBESITY, _ONCOLOGY)


def case_by_key(key: str) -> AuditCase:
    for case in CASES:
        if case.key == key:
            return case
    raise ValueError(f"unknown audit case {key!r}; expected one of {[c.key for c in CASES]}")


def with_states(case: AuditCase, **changes: float) -> AuditCase:
    """Return a copy with one state's cost or utility replaced (``<state>__cost``)."""
    treated = list(case.treated_states)
    control = list(case.control_states)
    for key, value in changes.items():
        if "__" not in key:
            raise ValueError(f"expected '<state>__cost' or '<state>__utility', got {key!r}")
        name, attr = key.rsplit("__", 1)
        if attr not in {"cost", "utility"}:
            raise ValueError(f"cannot set {attr!r}; only cost and utility")
        for states in (treated, control):
            for i, state in enumerate(states):
                if state.name == name:
                    states[i] = replace(state, **{attr: float(value)})
    return replace(case, treated_states=tuple(treated), control_states=tuple(control))
