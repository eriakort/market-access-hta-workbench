"""Competency self-assessment: measure what the job asks, then generate the plan that closes it.

Statements are the workbench's operational phrasing of the ISPOR HEOR competency
domains, each mapped to the module that actually trains it. Nothing here calls a
model: the diagnosis and the curriculum are deterministic, so a learner can
reproduce them and argue with them.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ma.progress import next_question

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "competencies.csv"
THRESHOLDS = ROOT / "data" / "thresholds.csv"

RATING_LABELS = {1: "Aware", 2: "Can explain", 3: "Can do", 4: "Can defend"}
WEAK_AT = 2          # <= this counts as a gap worth planning against
WEEKS = 4
BLOCKS_PER_WEEK = 5
BLOCK_MINUTES = 15
REVIEW_CARDS = 3
MAX_CARDS = 12
REVIEW_EVERY = 4     # every fourth block is retrieval, not new input
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
BANDS = ((85, "Interview-ready"), (65, "Nearly there"), (45, "Building"), (0, "Early"))
REVIEW_MODULE = "review"
REVIEW_TITLE = "Retrieval: the numbers you will be asked for"

COLUMNS = ("domain", "competency", "statement_id", "weight", "module_key",
           "why_it_matters", "source_title", "source_url", "last_verified", "verified")


@dataclass(frozen=True)
class Statement:
    domain: str
    id: str
    text: str
    weight: int
    module: str
    why: str
    source_title: str
    source_url: str
    last_verified: str


@dataclass(frozen=True)
class DomainScore:
    domain: str
    rated: int
    total: int
    mean: float
    missing: int        # weighted points still missing (4 = one full-weight gap)
    score: int          # 0-100
    band: str


@dataclass(frozen=True)
class Diagnosis:
    score: int
    band: str
    by_domain: tuple
    weak_domains: tuple
    weak: tuple
    strengths: tuple
    unrated: tuple
    next_module: str
    rated_count: int
    total: int


@dataclass(frozen=True)
class Block:
    week: int
    day: int
    weekday: str
    kind: str           # "study" | "review"
    module: str
    title: str
    focus: tuple        # statement ids
    cards: tuple        # numeric card ids
    minutes: int


@dataclass(frozen=True)
class Plan:
    start: date
    weeks: int
    blocks: tuple
    minutes: int
    modules: tuple


def band(score):
    for floor, name in BANDS:
        if score >= floor:
            return name
    return BANDS[-1][1]


def _checked(row, lineno):
    missing = [c for c in COLUMNS if not str(row.get(c) or "").strip()]
    if missing:
        raise ValueError(f"competencies.csv row {lineno}: missing {', '.join(missing)}")
    try:
        weight = int(row["weight"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"competencies.csv row {lineno}: weight must be an integer") from exc
    if not 1 <= weight <= 3:
        raise ValueError(f"competencies.csv row {lineno}: weight must be 1-3")
    if not row["source_url"].startswith("https://"):
        raise ValueError(f"competencies.csv row {lineno}: source_url must be https")
    try:
        date.fromisoformat(row["last_verified"])
    except ValueError as exc:
        raise ValueError(f"competencies.csv row {lineno}: last_verified must be an ISO date") from exc
    if row["verified"].strip().lower() not in ("yes", "no"):
        raise ValueError(f"competencies.csv row {lineno}: verified must be yes or no")
    return Statement(
        domain=row["domain"].strip(),
        id=row["statement_id"].strip(),
        text=row["competency"].strip(),
        weight=weight,
        module=row["module_key"].strip(),
        why=row["why_it_matters"].strip(),
        source_title=row["source_title"].strip(),
        source_url=row["source_url"].strip(),
        last_verified=row["last_verified"].strip(),
    )


def load(path=None):
    """Read and validate the competency statements. Raises on a malformed row."""
    path = Path(path or DATA)
    rows = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        absent = [c for c in COLUMNS if c not in header]
        if absent:
            raise ValueError(f"{path.name}: missing columns {', '.join(absent)}")
        for lineno, raw in enumerate(reader, start=2):
            rows.append(_checked(raw, lineno))
    seen = set()
    for s in rows:
        if s.id in seen:
            raise ValueError(f"competencies.csv: duplicate statement_id {s.id}")
        seen.add(s.id)
    if not rows:
        raise ValueError(f"{path.name}: no competency statements")
    return tuple(rows)


def group_by_domain(rows):
    """Framework order preserved: domains appear in the order the file lists them."""
    order, groups = [], {}
    for s in rows:
        if s.domain not in groups:
            groups[s.domain] = []
            order.append(s.domain)
        groups[s.domain].append(s)
    return [(d, groups[d]) for d in order]


def clean_ratings(ratings):
    """Keep only well-formed 1-4 integers; anything else is treated as unrated."""
    out = {}
    for key, value in (ratings or {}).items():
        if isinstance(value, int) and 1 <= value <= 4:
            out[key] = value
    return out


def diagnose(rows, ratings):
    """Score the self-assessment. An unrated statement counts as a gap, not as neutral."""
    ratings = clean_ratings(ratings)
    order = {s.id: i for i, s in enumerate(rows)}
    total_weight = sum(s.weight for s in rows) or 1
    earned = 0
    by_domain = []
    for domain, group in group_by_domain(rows):
        weight = sum(s.weight for s in group)
        got = sum(ratings[s.id] * s.weight for s in group if s.id in ratings)
        earned += got
        rated = [ratings[s.id] for s in group if s.id in ratings]
        mean = sum(rated) / len(rated) if rated else 0.0
        score = round(100 * got / (4 * weight)) if weight else 0
        by_domain.append(DomainScore(domain, len(rated), len(group), round(mean, 2),
                                     weight * 4 - got, score, band(score)))
    score = round(100 * earned / (4 * total_weight))
    weak = tuple(sorted((s for s in rows if ratings.get(s.id, 0) <= WEAK_AT),
                        key=lambda s: (-s.weight, order[s.id])))
    strengths = tuple(s for s in rows if ratings.get(s.id) == 4)
    unrated = tuple(s.id for s in rows if s.id not in ratings)
    weak_domains = tuple(sorted(by_domain, key=lambda d: (d.score, -d.total)))
    return Diagnosis(
        score=score,
        band=band(score),
        by_domain=tuple(by_domain),
        weak_domains=weak_domains,
        weak=weak,
        strengths=strengths,
        unrated=unrated,
        next_module=weak[0].module if weak else rows[0].module,
        rated_count=len(ratings),
        total=len(rows),
    )


def numeric_cards(path=None):
    """Every threshold in the data files, as one retrieval card — the numbers decay fastest."""
    path = Path(path or THRESHOLDS)
    cards = []
    if not path.exists():
        return cards
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            low = str(row.get("low") or "").strip()
            high = str(row.get("high") or "").strip()
            if not (low and high):
                continue
            market = str(row.get("market") or "").strip()
            currency = str(row.get("currency") or "").strip()
            note = str(row.get("note") or "").strip()
            verified = str(row.get("verified") or "").strip().lower() == "yes"
            # Keep the row's caveat: several ranges are benchmarks or teaching proxies, not
            # official thresholds, and the card must not present them as one.
            answer = f"{int(float(low)):,}–{int(float(high)):,} {currency}".strip()
            if note:
                answer += f" — {note}"
            if not verified:
                answer += " (not an official, verified threshold)"
            cards.append({
                "id": f"threshold:{market}",
                "prompt": f"Cost-effectiveness reference range — {market}?",
                "answer": answer,
                "verified": verified,
            })
    return cards


def review_queue(cards, progress=None, limit=MAX_CARDS):
    """Order cards through the existing Leitner boxes: lowest box first."""
    state = dict(progress or {})
    state.setdefault("questions", {})
    remaining = list(cards)
    queued = []
    while remaining and len(queued) < limit:
        nxt = next_question(state, [c["id"] for c in remaining])
        card = next(c for c in remaining if c["id"] == nxt)
        queued.append(card)
        remaining.remove(card)
    return queued


def build_plan(rows, ratings, start=None, weeks=WEEKS):
    """A four-week curriculum: 15-minute blocks, modules interleaved, retrieval every fourth block."""
    start = start or date.today()
    diag = diagnose(rows, ratings)
    targets = list(diag.weak) or list(rows)
    modules = []
    for s in targets:
        if s.module not in modules:
            modules.append(s.module)
    queue = {m: [s for s in targets if s.module == m] for m in modules}
    order = []
    while any(queue[m] for m in modules):
        for m in modules:
            if queue[m]:
                order.append(queue[m].pop(0))
    cards = [c["id"] for c in numeric_cards()]
    blocks = []
    study = 0
    for idx in range(weeks * BLOCKS_PER_WEEK):
        week, day = idx // BLOCKS_PER_WEEK + 1, idx % BLOCKS_PER_WEEK
        if cards and (idx + 1) % REVIEW_EVERY == 0:
            picks = tuple(cards[(study * REVIEW_CARDS + k) % len(cards)]
                          for k in range(min(REVIEW_CARDS, len(cards))))
            blocks.append(Block(week, day, WEEKDAYS[day], "review", REVIEW_MODULE,
                                REVIEW_TITLE, (), picks, BLOCK_MINUTES))
            continue
        if not order:
            continue
        target = order[study % len(order)]
        study += 1
        blocks.append(Block(week, day, WEEKDAYS[day], "study", target.module,
                            target.text, (target.id,), (), BLOCK_MINUTES))
    return Plan(start, weeks, tuple(blocks), len(blocks) * BLOCK_MINUTES, tuple(modules))


def plan_markdown(plan, diag, labels=None):
    """Export the diagnosis and the plan as a Markdown file a learner can keep."""
    labels = labels or {}
    name = lambda key: labels.get(key, "Numbers review" if key == REVIEW_MODULE else key)
    lines = ["# Competency diagnosis and four-week plan", "",
             f"Readiness **{diag.score}/100** — {diag.band}. "
             f"{diag.rated_count} of {diag.total} statements rated.", "",
             "## Where the gaps are", "",
             "| Domain | Score | Rated | Band |", "|---|---|---|---|"]
    for d in diag.by_domain:
        lines.append(f"| {d.domain} | {d.score} | {d.rated}/{d.total} | {d.band} |")
    if diag.weak:
        lines += ["", "## Statements to work on", ""]
        for s in diag.weak:
            lines.append(f"- **{s.domain}** — {s.text} → {name(s.module)}")
    lines += ["", f"## The plan — starting {plan.start.isoformat()}", ""]
    for week in range(1, plan.weeks + 1):
        week_blocks = [b for b in plan.blocks if b.week == week]
        if not week_blocks:
            continue
        lines.append(f"### Week {week}")
        lines.append("")
        for b in week_blocks:
            lines.append(f"- **{b.weekday}** · {name(b.module)} — {b.title} ({b.minutes} min)")
        lines.append("")
    lines += [f"Total {plan.minutes} minutes across {len(plan.blocks)} blocks.", "",
              f"Statements: {diag_source(plan)}"]
    return "\n".join(lines)


def diag_source(plan=None):
    """Provenance for the export: the statements are the workbench's own, informed by ISPOR's framework."""
    return ("the workbench's own wording, informed by the ISPOR HEOR Competencies Framework "
            "(https://www.ispor.org/heor-resources/heor-competencies-framework); not ISPOR's statements")
