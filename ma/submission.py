"""Submission writing mode: the three-part answer an HTA body actually decides on.

Every market asks the same three questions — what are you claiming, what proves
it, what exactly do you want — but each body constrains the answer differently.
NICE wants a reference-case ICER; G-BA wants an appropriate comparator and an
added-benefit category and will not use an ICER at all; HAS wants an ASMR level;
AMCP wants a tier and prior-authorisation wording.

Scoring is deterministic and rule-based, so it works offline and the same draft
always receives the same feedback. The content (prompts, required elements,
model answers, sources) lives in ``data/submission_markets.csv``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from ma import data

PART_KEYS = ("position", "evidence", "ask")

# A part is scored on what it contains, whether it quantifies, and whether it
# respects the word budget. Numbers are only weighted where they decide the
# answer, which is the evidence part.
_COVERAGE, _NUMBERS, _LENGTH = 0.70, 0.15, 0.15


@dataclass(frozen=True)
class Element:
    """One thing the answer must contain, and why a reviewer looks for it."""

    code: str
    label: str
    keywords: tuple[str, ...]
    why: str


@dataclass(frozen=True)
class Part:
    key: str
    title: str
    prompt: str
    word_budget: int
    elements: tuple[Element, ...]
    needs_numbers: bool = False


@dataclass(frozen=True)
class Market:
    key: str
    market: str
    body: str
    framework: str
    decision: str
    parts: tuple[Part, ...]
    model: dict
    difference: str
    source_title: str
    source_url: str
    last_verified: str

    def part(self, key: str) -> Part:
        for part in self.parts:
            if part.key == key:
                return part
        raise KeyError(key)

    def model_drafts(self) -> dict:
        """The model answer as a drafts mapping, ready to score or display."""
        return {key: self.model.get(key, "") for key in PART_KEYS}


@dataclass(frozen=True)
class PartScore:
    key: str
    title: str
    score: float
    words: int
    budget: int
    covered: tuple[str, ...]
    missing: tuple[str, ...]
    numbers: int

    @property
    def over_budget(self) -> int:
        return max(0, self.words - self.budget)


@dataclass(frozen=True)
class Finding:
    code: str
    part: str
    severity: str  # high | medium | low
    title: str
    message: str
    fix: str


@dataclass(frozen=True)
class Assessment:
    market: Market
    parts: tuple[PartScore, ...]
    findings: tuple[Finding, ...]
    score: float
    verdict: str
    tone: str
    weakest: str

    @property
    def covered(self) -> int:
        return sum(len(part.covered) for part in self.parts)

    @property
    def required(self) -> int:
        return sum(len(part.covered) + len(part.missing) for part in self.parts)

    def part(self, key: str) -> PartScore:
        for part in self.parts:
            if part.key == key:
                return part
        raise KeyError(key)


# --------------------------------------------------------------------------- #
# Content loading
# --------------------------------------------------------------------------- #
def _chunks(spec: str) -> list[str]:
    return [chunk.strip() for chunk in spec.split(";;") if chunk.strip()]


def _element(chunk: str) -> Element:
    """Parse ``code|Label|keyword,keyword|why`` into an Element."""
    code, label, keywords, why = (field.strip() for field in chunk.split("|", 3))
    words = tuple(word.strip().lower() for word in keywords.split(",") if word.strip())
    if not words:
        raise ValueError(f"element {code!r} has no keywords")
    return Element(code=code, label=label, keywords=words, why=why)


def _elements(spec: str) -> tuple[Element, ...]:
    return tuple(_element(chunk) for chunk in _chunks(spec))


@lru_cache(maxsize=1)
def markets() -> tuple[Market, ...]:
    """Every submission route, in the order the file lists them."""
    out = []
    for row in data.submission_markets().itertuples(index=False):
        budget = int(row.word_budget)
        parts = (
            Part("position", "Position", row.position_prompt, budget, _elements(row.position_elements)),
            Part("evidence", "Evidence", row.evidence_prompt, budget, _elements(row.evidence_elements),
                 needs_numbers=True),
            Part("ask", "Ask", row.ask_prompt, budget, _elements(row.ask_elements)),
        )
        out.append(Market(
            key=row.key, market=row.market, body=row.body, framework=row.framework, decision=row.decision,
            parts=parts,
            model={"position": row.model_position, "evidence": row.model_evidence, "ask": row.model_ask},
            difference=row.difference, source_title=row.source_title, source_url=row.source_url,
            last_verified=row.last_verified,
        ))
    return tuple(out)


def market_by_key(key: str) -> Market:
    for market in markets():
        if market.key == key:
            return market
    raise KeyError(key)


def differences() -> list[dict]:
    """The same three questions, answered under seven different rule sets."""
    return [{"Market": m.market, "Body": m.body, "What changes here": m.difference} for m in markets()]


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _present(text: str, keyword: str) -> bool:
    """Whole-word match for a single keyword or a short phrase.

    Whole words avoid 'icer' matching inside 'pricer'; phrases allow any run of
    whitespace between their words.
    """
    body = r"\s+".join(re.escape(word) for word in keyword.split())
    prefix = r"(?<![a-z0-9])" if keyword[:1].isalnum() else ""
    suffix = r"(?![a-z0-9])" if keyword[-1:].isalnum() else ""
    return re.search(prefix + body + suffix, text, flags=re.IGNORECASE) is not None


def _numbers(text: str) -> int:
    return len(set(re.findall(r"\d[\d,.]*", text)))


def _length_score(words: int, budget: int) -> float:
    if words == 0:
        return 0.0
    if words > budget:
        return max(0.0, 1.0 - (words - budget) / budget)
    if words >= 0.4 * budget:
        return 1.0
    return 0.6  # on time but too thin to carry an argument


def score_part(part: Part, text: str) -> PartScore:
    text = text or ""
    words = len(text.split())
    covered, missing = [], []
    for element in part.elements:
        hit = any(_present(text, keyword) for keyword in element.keywords)
        (covered if hit else missing).append(element.label)

    coverage = len(covered) / len(part.elements) if part.elements else 0.0
    length = _length_score(words, part.word_budget)
    numbers = _numbers(text)
    if part.needs_numbers:
        score = 100 * (_COVERAGE * coverage + _NUMBERS * min(1.0, numbers / 2) + _LENGTH * length)
    else:
        # Without a numbers requirement the coverage weight absorbs it, so an
        # element-free part can still not score on length alone.
        score = 100 * ((_COVERAGE + _NUMBERS) * coverage + _LENGTH * length)
    return PartScore(key=part.key, title=part.title, score=round(score, 1), words=words,
                     budget=part.word_budget, covered=tuple(covered), missing=tuple(missing),
                     numbers=numbers)


def _verdict(score: float) -> tuple[str, str]:
    if score >= 85:
        return "Submission-ready", "positive"
    if score >= 65:
        return "Defensible with edits", "caution"
    if score >= 40:
        return "Missing elements the committee will notice", "negative"
    return "Not yet an answer", "negative"


def assess(market: Market, drafts: dict) -> Assessment:
    """Score a three-part draft against one market's rules."""
    parts = tuple(score_part(part, drafts.get(part.key, "")) for part in market.parts)
    findings: list[Finding] = []

    for part, scored in zip(market.parts, parts):
        title = part.title.lower()
        if scored.words == 0:
            findings.append(Finding(
                code=f"{part.key}-empty", part=part.key, severity="high",
                title=f"No {title} drafted",
                message=f"{market.body} decides on three things, and an empty {title} means the committee "
                        f"writes that answer for you — usually against the product.",
                fix=f"Write two sentences: {part.prompt}",
            ))
            continue
        for element in part.elements:
            if element.label not in scored.missing:
                continue
            findings.append(Finding(
                code=f"{part.key}-{element.code}", part=part.key,
                severity="high" if part.key == "position" else "medium",
                title=f"{part.title}: {element.label}",
                message=element.why,
                fix=f"State it in the opening sentence of your {title}.",
            ))
        if scored.over_budget:
            findings.append(Finding(
                code=f"{part.key}-long", part=part.key, severity="low",
                title=f"{part.title} runs {scored.over_budget} words over",
                message=f"The budget is {scored.budget} words. Reviewers read the first two sentences and skim.",
                fix="Cut the background and keep the claim and its number.",
            ))
        if part.needs_numbers and scored.numbers == 0:
            findings.append(Finding(
                code=f"{part.key}-numbers", part=part.key, severity="medium",
                title="No number in the evidence part",
                message="An evidence claim without a number is an opinion, and opinions do not move a committee.",
                fix="Quote the effect size, ICER or budget impact with its unit.",
            ))

    score = round(sum(part.score for part in parts) / len(parts), 1)
    verdict, tone = _verdict(score)
    weakest = min(parts, key=lambda part: part.score).title
    return Assessment(market=market, parts=parts, findings=tuple(findings), score=score,
                      verdict=verdict, tone=tone, weakest=weakest)
