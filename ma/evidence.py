"""Evidence synthesis: search quality, PRISMA arithmetic and ITC feasibility.

Three deterministic tools, no LLM in the loop:

* a real Boolean query parser and evaluator, so a strategy can be *scored*
  against a tagged corpus instead of being marked "good" by eye;
* PRISMA flow reconciliation, which names the exact stage that does not add up;
* an indirect-treatment-comparison triage over a study network, which decides
  between a direct comparison, an NMA, a MAIC and "not defensible".

Everything here is pure functions over plain data so the page stays thin and
the numerics can be tested without Streamlit.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

WORD = re.compile(r"[a-z0-9][a-z0-9\-]*")
_OPERATORS = {"and", "or", "not"}


# ---------------------------------------------------------------- text helpers
def words(text: str) -> list[str]:
    """Lowercase word tokens. Hyphens stay inside a word so glp-1 survives."""
    return WORD.findall(str(text).lower())


def normalise(text: str) -> str:
    return " ".join(words(text))


# ------------------------------------------------------------ Boolean queries
class QueryError(ValueError):
    """Raised when a Boolean query cannot be parsed."""


def tokenize(query: str) -> list[tuple[str, str]]:
    """Split a query into ('op'|'term'|'phrase'|'paren', value) tokens."""
    tokens: list[tuple[str, str]] = []
    i, n = 0, len(query)
    while i < n:
        ch = query[i]
        if ch.isspace():
            i += 1
        elif ch in "()":
            tokens.append(("paren", ch))
            i += 1
        elif ch == '"':
            end = query.find('"', i + 1)
            if end == -1:
                raise QueryError('unclosed quote: every " needs a partner')
            phrase = normalise(query[i + 1:end])
            if not phrase:
                raise QueryError("empty quoted phrase")
            tokens.append(("phrase", phrase))
            i = end + 1
        else:
            match = re.match(r"[^\s()\"]+", query[i:])
            word = match.group(0)
            i += len(word)
            low = word.lower()
            tokens.append(("op", low) if low in _OPERATORS else ("term", low))
    return tokens


def parse(query: str):
    """Parse a Boolean query into a tuple AST. Precedence: NOT > AND > OR."""
    tokens = tokenize(query)
    if not tokens:
        raise QueryError("the query is empty")
    node, pos = _parse_or(tokens, 0)
    if pos != len(tokens):
        kind, value = tokens[pos]
        if kind in ("term", "phrase"):
            raise QueryError(f"'{value}' follows a complete expression: add AND or OR between terms")
        raise QueryError(f"unexpected '{value}': check the brackets and operators")
    return node


def _parse_or(tokens, i):
    node, i = _parse_and(tokens, i)
    children = [node]
    while i < len(tokens) and tokens[i] == ("op", "or"):
        nxt, i = _parse_and(tokens, i + 1)
        children.append(nxt)
    return (node if len(children) == 1 else ("or", children)), i


def _parse_and(tokens, i):
    node, i = _parse_not(tokens, i)
    children = [node]
    while i < len(tokens) and tokens[i] in (("op", "and"), ("op", "not")):
        # PubMed-style infix NOT: "obesity NOT surgery" means "obesity AND NOT surgery".
        start = i + 1 if tokens[i] == ("op", "and") else i
        nxt, i = _parse_not(tokens, start)
        children.append(nxt)
    return (node if len(children) == 1 else ("and", children)), i


def _parse_not(tokens, i):
    if i < len(tokens) and tokens[i] == ("op", "not"):
        node, i = _parse_not(tokens, i + 1)
        return ("not", node), i
    return _parse_atom(tokens, i)


def _parse_atom(tokens, i):
    if i >= len(tokens):
        raise QueryError("the query ends where a term was expected")
    kind, value = tokens[i]
    if kind == "paren":
        if value == ")":
            raise QueryError("unbalanced brackets: a ) has no matching (")
        node, i = _parse_or(tokens, i + 1)
        if i >= len(tokens) or tokens[i] != ("paren", ")"):
            raise QueryError("unbalanced brackets: a ( is never closed")
        return node, i + 1
    if kind in ("term", "phrase"):
        return (kind, value), i + 1
    raise QueryError(f"'{value}' was not expected here")


def _term_hits(term: str, toks: list[str]) -> bool:
    if term.endswith("*"):
        stem = term[:-1]
        if not stem:
            raise QueryError("* needs at least one letter in front of it")
        return any(t.startswith(stem) for t in toks)
    return term in toks


def _phrase_hits(phrase: str, toks: list[str]) -> bool:
    wanted = phrase.split()
    if not wanted:
        return False
    span = len(wanted)
    return any(toks[i:i + span] == wanted for i in range(len(toks) - span + 1))


def evaluate(node, text: str) -> bool:
    """Does a parsed query match one record's text?"""
    toks = words(text)

    def ev(n) -> bool:
        kind = n[0]
        if kind == "term":
            return _term_hits(n[1], toks)
        if kind == "phrase":
            return _phrase_hits(n[1], toks)
        if kind == "not":
            return not ev(n[1])
        if kind == "and":
            return all(ev(c) for c in n[1])
        if kind == "or":
            return any(ev(c) for c in n[1])
        raise QueryError(f"unknown node {kind!r}")

    return ev(node)


def matches(query: str, text: str) -> bool:
    return evaluate(parse(query), text)


def build_query(blocks: dict[str, list[str]]) -> str:
    """Turn concept blocks into an AND-of-ORs query.

    Multi-word synonyms are quoted, so a phrase matches as a phrase rather than
    as two loose words. Empty blocks are skipped.
    """
    parts = []
    for synonyms in blocks.values():
        terms = []
        for raw in synonyms:
            term = normalise(raw)
            if not term:
                continue
            terms.append(f'"{term}"' if " " in term else term)
        if terms:
            inner = " OR ".join(terms)
            parts.append(f"({inner})" if len(terms) > 1 else inner)
    if not parts:
        raise QueryError("no search terms: fill at least one concept block")
    return " AND ".join(parts)


# --------------------------------------------------------------- search scoring
@dataclass(frozen=True)
class SearchScore:
    """Outcome of running one strategy against a tagged corpus."""

    retrieved: tuple[str, ...]
    missed: tuple[str, ...]
    irrelevant: tuple[str, ...]
    recall: float
    precision: float
    hits: int
    gold_total: int

    @property
    def perfect(self) -> bool:
        return not self.missed and not self.irrelevant


def score_search(query: str, records, *, id_key="id", text_key="text", gold_key="eligible") -> SearchScore:
    """Score a strategy: what it found, what it missed, what it dragged in."""
    node = parse(query)
    retrieved, missed, irrelevant = [], [], []
    gold_total = 0
    for record in records:
        gold = bool(record[gold_key])
        hit = evaluate(node, record[text_key])
        gold_total += gold
        if hit and gold:
            retrieved.append(record[id_key])
        elif hit:
            irrelevant.append(record[id_key])
        elif gold:
            missed.append(record[id_key])
    hits = len(retrieved) + len(irrelevant)
    return SearchScore(
        retrieved=tuple(retrieved),
        missed=tuple(missed),
        irrelevant=tuple(irrelevant),
        recall=len(retrieved) / gold_total if gold_total else 0.0,
        precision=len(retrieved) / hits if hits else 0.0,
        hits=hits,
        gold_total=gold_total,
    )


def _has_synonym(toks: list[str], synonyms) -> bool:
    for raw in synonyms:
        stem = normalise(raw).rstrip("*")
        if not stem:
            continue
        parts = stem.split()
        if len(parts) > 1:
            if _phrase_hits(stem, toks) or all(p in toks for p in parts):
                return True
            continue
        if any(t == stem or t.startswith(stem) or (len(t) >= 4 and stem.startswith(t)) for t in toks):
            return True
    return False


def concept_gaps(query: str, text: str, concepts: dict[str, list[str]]) -> list[str]:
    """Wording a record uses that the strategy never mentions.

    The coaching hint for a missed study: it names the concept *and* the exact
    synonym the record used, so the fix is obvious ("Outcome: 'body weight'")
    rather than "you missed S2".
    """
    query_toks = words(query)
    record_toks = words(text)
    gaps = []
    for name, synonyms in concepts.items():
        missing = [
            raw for raw in synonyms
            if _has_synonym(record_toks, [raw]) and not _has_synonym(query_toks, [raw])
        ]
        if missing:
            gaps.append(f"{name}: " + ", ".join(f"'{m}'" for m in missing))
    return gaps


# ---------------------------------------------------------------- PRISMA flow
@dataclass(frozen=True)
class PrismaFlow:
    """Counts entered at each PRISMA stage, exactly as a submission reports them."""

    database_records: int
    register_records: int = 0
    duplicates_removed: int = 0
    records_screened: int = 0
    title_abstract_excluded: int = 0
    not_retrieved: int = 0          # PRISMA 2020: reports sought but not retrieved
    full_text_assessed: int = 0
    included: int = 0
    exclusion_reasons: tuple[tuple[str, int], ...] = ()

    @property
    def identified(self) -> int:
        return self.database_records + self.register_records

    @property
    def after_duplicates(self) -> int:
        return self.identified - self.duplicates_removed

    @property
    def expected_assessed(self) -> int:
        return self.records_screened - self.title_abstract_excluded - self.not_retrieved

    @property
    def excluded_at_full_text(self) -> int:
        return sum(count for _, count in self.exclusion_reasons)

    @property
    def expected_included(self) -> int:
        return self.full_text_assessed - self.excluded_at_full_text


@dataclass(frozen=True)
class PrismaFinding:
    code: str
    message: str
    expected: int | None = None
    entered: int | None = None
    severity: str = "error"


def prisma_check(flow: PrismaFlow) -> list[PrismaFinding]:
    """Every stage that does not reconcile, with the arithmetic that failed."""
    found: list[PrismaFinding] = []
    counts = {
        "database records": flow.database_records,
        "register records": flow.register_records,
        "duplicates removed": flow.duplicates_removed,
        "records screened": flow.records_screened,
        "excluded at title/abstract": flow.title_abstract_excluded,
        "reports not retrieved": flow.not_retrieved,
        "full texts assessed": flow.full_text_assessed,
        "included": flow.included,
    }
    for label, value in counts.items():
        if value < 0:
            found.append(PrismaFinding(
                "negative", f"{label.capitalize()} cannot be negative ({value}).", 0, value))

    if flow.duplicates_removed > flow.identified:
        found.append(PrismaFinding(
            "duplicates_over_identified",
            f"You removed {flow.duplicates_removed} duplicates from {flow.identified} identified records.",
            flow.identified, flow.duplicates_removed))

    if flow.records_screened != flow.after_duplicates:
        found.append(PrismaFinding(
            "screen_mismatch",
            f"Records screened should be identified minus duplicates: "
            f"{flow.identified} − {flow.duplicates_removed} = {flow.after_duplicates}.",
            flow.after_duplicates, flow.records_screened))

    if flow.full_text_assessed != flow.expected_assessed:
        found.append(PrismaFinding(
            "assess_mismatch",
            f"Full texts assessed should be screened minus title/abstract exclusions minus reports not "
            f"retrieved: {flow.records_screened} − {flow.title_abstract_excluded} − {flow.not_retrieved} "
            f"= {flow.expected_assessed}.",
            flow.expected_assessed, flow.full_text_assessed))

    if flow.full_text_assessed > flow.included and not flow.exclusion_reasons:
        found.append(PrismaFinding(
            "missing_reasons",
            "Full texts were excluded but no exclusion reason is recorded. "
            "PRISMA requires a named reason with a count for each one."))

    for name, count in flow.exclusion_reasons:
        if not str(name).strip():
            found.append(PrismaFinding("blank_reason", "An exclusion reason has a count but no name.", None, count))
        if count < 0:
            found.append(PrismaFinding(
                "negative", f"Exclusion reason '{name}' has a negative count ({count}).", 0, count))

    if flow.included != flow.expected_included:
        found.append(PrismaFinding(
            "include_mismatch",
            f"Included studies should be full texts minus the {flow.excluded_at_full_text} excluded: "
            f"{flow.full_text_assessed} − {flow.excluded_at_full_text} = {flow.expected_included}.",
            flow.expected_included, flow.included))

    return found


def prisma_consistent(flow: PrismaFlow) -> bool:
    return not any(f.severity == "error" for f in prisma_check(flow))


# ------------------------------------------------------- ITC / NMA feasibility
DIRECT = "Direct comparison available"
NMA = "NMA feasible"
NMA_CAUTION = "NMA with caution"
MAIC = "MAIC (needs IPD)"
NOT_DEFENSIBLE = "Not defensible"

VERDICTS = (DIRECT, NMA, NMA_CAUTION, MAIC, NOT_DEFENSIBLE)


@dataclass(frozen=True)
class Study:
    study_id: str
    treatment: str
    comparator: str
    population: str
    follow_up_weeks: float
    design: str
    n: int = 0


@dataclass(frozen=True)
class Triage:
    verdict: str
    reasons: tuple[str, ...]
    blockers: tuple[str, ...]
    connected: bool
    path: tuple[str, ...]
    n_studies: int
    n_treatments: int
    follow_up_spread: float
    populations: tuple[str, ...]

    @property
    def defensible(self) -> bool:
        return self.verdict in (DIRECT, NMA)


def _adjacency(studies):
    adj: dict[str, set[str]] = {}
    for s in studies:
        adj.setdefault(s.treatment, set()).add(s.comparator)
        adj.setdefault(s.comparator, set()).add(s.treatment)
    return adj


def shortest_path(adj, start, end):
    """Breadth-first path between two treatments, or None when disconnected."""
    if start not in adj or end not in adj:
        return None
    previous = {start: None}
    queue = [start]
    while queue:
        current = queue.pop(0)
        if current == end:
            break
        for nxt in sorted(adj.get(current, ())):
            if nxt not in previous:
                previous[nxt] = current
                queue.append(nxt)
    if end not in previous:
        return None
    path, node = [], end
    while node is not None:
        path.append(node)
        node = previous[node]
    return tuple(reversed(path))


def _edge_studies(studies, a, b):
    return [s for s in studies if {s.treatment, s.comparator} == {a, b}]


def triage(studies, target, *, ipd_available: bool = False, follow_up_tolerance: float = 1.5) -> Triage:
    """Decide what comparison method the evidence can actually support."""
    studies = list(studies)
    if len(target) != 2:
        raise ValueError("target must name exactly two treatments")
    a, b = target
    adj = _adjacency(studies)
    path = shortest_path(adj, a, b)
    follow_ups = [s.follow_up_weeks for s in studies if s.follow_up_weeks > 0]
    spread = (max(follow_ups) / min(follow_ups)) if len(follow_ups) > 1 else 1.0
    populations = tuple(sorted({s.population for s in studies}))
    shared = dict(
        connected=path is not None,
        path=path or (),
        n_studies=len(studies),
        n_treatments=len(adj),
        follow_up_spread=round(spread, 3),
        populations=populations,
    )

    direct_rcts = [s for s in _edge_studies(studies, a, b) if s.design == "RCT"]
    if direct_rcts:
        return Triage(
            verdict=DIRECT,
            reasons=(f"{len(direct_rcts)} head-to-head RCT(s) compare {a} with {b}, "
                     f"so no indirect comparison is needed.",),
            blockers=(),
            **shared,
        )

    if path is None:
        reasons = [f"No study links {a} to {b}: the evidence forms two disconnected networks."]
        if ipd_available:
            reasons.append(
                "With individual patient data, an unanchored matching-adjusted indirect comparison "
                "can bridge the gap. With no common comparator it must assume every prognostic "
                "factor and effect modifier is measured and adjusted for, a strong assumption that "
                "HTA bodies treat as weak evidence.")
            return Triage(verdict=MAIC, reasons=tuple(reasons), blockers=(), **shared)
        blockers = (
            "No common comparator exists, so a naive comparison would confound treatment effect "
            "with study and population differences.",
            "Options: obtain individual patient data for an unanchored MAIC (strong assumptions), "
            "or generate randomised evidence for the missing link.",
        )
        return Triage(verdict=NOT_DEFENSIBLE, reasons=tuple(reasons), blockers=blockers, **shared)

    reasons = [f"Connected through {len(path) - 2} intermediate treatment(s): {' → '.join(path)}."]
    link_designs = []
    for left, right in zip(path, path[1:]):
        designs = {s.design for s in _edge_studies(studies, left, right)}
        link_designs.append((left, right, designs))

    non_rct = [(f"{lt}–{rt}", ds) for lt, rt, ds in link_designs if ds and ds != {"RCT"}]
    if non_rct:
        pairs = ", ".join(pair for pair, _ in non_rct)
        reasons.append(f"The link(s) {pairs} rest on single-arm or observational evidence.")
        if len(non_rct) == len(link_designs):
            if ipd_available:
                reasons.append("Every link is non-randomised; only an unanchored matched comparison with IPD "
                               "remains, and it rests on strong assumptions.")
                return Triage(verdict=MAIC, reasons=tuple(reasons), blockers=(), **shared)
            blockers = ("Every link is non-randomised and no individual patient data is available.",
                        "Supply IPD for an unanchored MAIC, or find randomised evidence for at least one link.")
            return Triage(verdict=NOT_DEFENSIBLE, reasons=tuple(reasons), blockers=blockers, **shared)

    problems = []
    if len(populations) > 1:
        problems.append("Studies cover different populations (" + ", ".join(populations) +
                        "); transitivity has to be argued, not assumed.")
    if spread > follow_up_tolerance:
        problems.append(f"Follow-up ranges {min(follow_ups):.0f}–{max(follow_ups):.0f} weeks "
                        f"(×{spread:.2f}); effects on different time horizons are not directly exchangeable.")
    if non_rct:
        problems.append("At least one link is not randomised, which weakens the network as a whole.")

    if problems:
        return Triage(verdict=NMA_CAUTION, reasons=tuple(reasons + problems), blockers=(), **shared)
    reasons.append("All links are randomised, populations match and follow-up is comparable.")
    return Triage(verdict=NMA, reasons=tuple(reasons), blockers=(), **shared)


def network_rows(studies) -> list[dict]:
    """One row per edge, for display: who is compared, how, and on how many patients."""
    edges: dict[tuple[str, str], list[Study]] = {}
    for s in studies:
        key = tuple(sorted((s.treatment, s.comparator)))
        edges.setdefault(key, []).append(s)
    rows = []
    for (a, b), group in sorted(edges.items()):
        rows.append({
            "Comparison": f"{a} vs {b}",
            "Studies": len(group),
            "Designs": ", ".join(sorted({s.design for s in group})),
            "Patients": sum(s.n for s in group),
            "Populations": ", ".join(sorted({s.population for s in group})),
        })
    return rows
