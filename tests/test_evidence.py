"""Tests for the evidence synthesis engine."""
import pytest

from ma.evidence import (
    DIRECT,
    MAIC,
    NMA,
    NMA_CAUTION,
    NOT_DEFENSIBLE,
    PrismaFlow,
    QueryError,
    Study,
    build_query,
    concept_gaps,
    evaluate,
    matches,
    network_rows,
    parse,
    prisma_check,
    prisma_consistent,
    score_search,
    tokenize,
    triage,
)


# --------------------------------------------------------------- Boolean parsing
def test_operators_are_case_insensitive():
    assert matches("obesity and weight", "obesity weight")
    assert matches("obesity AND weight", "obesity weight")


def test_terms_must_appear_as_words():
    assert matches("obesity", "adults with obesity")
    assert not matches("obesity", "adults with antiobesity drugs")


def test_truncation_matches_word_stems():
    assert matches("obes*", "obese adults")
    assert matches("obes*", "obesity prevalence")
    assert not matches("obes*", "obsolete")


def test_phrase_matches_consecutive_words():
    assert matches('"weight loss"', "change in weight loss at week 72")
    assert not matches('"weight loss"', "loss of weight")


def test_phrase_does_not_match_inside_a_hyphenated_word():
    # weight-loss is one token, so the phrase "weight loss" is not present
    assert not matches('"weight loss"', "weight-loss outcomes")


def test_and_requires_both_terms():
    assert matches("obesity AND placebo", "obesity placebo trial")
    assert not matches("obesity AND placebo", "obesity trial")


def test_or_requires_one_term():
    assert matches("obesity OR obese", "obese adults")
    assert not matches("obesity OR obese", "overweight adults")


def test_not_excludes():
    assert matches("obesity NOT surgery", "obesity drug trial")
    assert not matches("obesity NOT surgery", "obesity surgery trial")


def test_and_binds_tighter_than_or():
    # a OR (b AND c): "b" alone must not match
    assert matches("a OR b AND c", "a")
    assert not matches("a OR b AND c", "b")
    assert matches("a OR b AND c", "b c")


def test_brackets_override_precedence():
    assert matches("(a OR b) AND c", "b c")
    assert not matches("(a OR b) AND c", "a")


def test_not_binds_tighter_than_and():
    assert matches("obesity AND NOT surgery", "obesity drugs")
    assert not matches("obesity AND NOT surgery", "obesity surgery")


def test_nested_brackets():
    query = "(obesity OR obese) AND (tirzepatide OR semaglutide) AND placebo"
    assert matches(query, "obese adults given tirzepatide or placebo")
    assert not matches(query, "obese adults given orlistat or placebo")


def test_tokenize_reports_kinds():
    kinds = [kind for kind, _ in tokenize('(obesity OR "weight loss") AND placebo')]
    assert kinds == ["paren", "term", "op", "phrase", "paren", "op", "term"]


@pytest.mark.parametrize("query", ["", "   ", "()"])
def test_empty_query_raises(query):
    with pytest.raises(QueryError):
        parse(query)


def test_unclosed_quote_raises():
    with pytest.raises(QueryError, match="quote"):
        parse('"weight loss')


def test_unclosed_bracket_raises():
    with pytest.raises(QueryError, match="bracket"):
        parse("(obesity AND placebo")


def test_stray_close_bracket_raises():
    with pytest.raises(QueryError, match="bracket"):
        parse("obesity)")


def test_missing_operator_between_terms_raises():
    with pytest.raises(QueryError, match="AND or OR"):
        parse("obesity placebo")


def test_dangling_operator_raises():
    with pytest.raises(QueryError):
        parse("obesity AND")


def test_bare_wildcard_raises():
    with pytest.raises(QueryError, match="at least one letter"):
        evaluate(parse("*"), "anything")


# ------------------------------------------------------------- query building
def test_build_query_quotes_multiword_synonyms():
    query = build_query({"Population": ["obesity", "body mass index"]})
    assert query == '(obesity OR "body mass index")'


def test_build_query_ands_the_blocks():
    query = build_query({"A": ["obesity"], "B": ["placebo"]})
    assert query == "obesity AND placebo"


def test_build_query_skips_empty_blocks():
    query = build_query({"A": ["obesity"], "B": []})
    assert query == "obesity"


def test_build_query_needs_at_least_one_term():
    with pytest.raises(QueryError):
        build_query({"A": [], "B": ["  "]})


def test_built_query_parses_and_matches():
    query = build_query({"A": ["obesity", "obese"], "B": ["weight loss", "body weight"]})
    assert matches(query, "obese adults with a change in body weight")


# --------------------------------------------------------------- search scoring
CORPUS = [
    {"id": "S1", "eligible": True, "text": "tirzepatide versus placebo in adults with obesity"},
    {"id": "S2", "eligible": True, "text": "tirzepatide versus placebo in adults with obesity, body weight"},
    {"id": "S3", "eligible": True, "text": "tirzepatide versus usual care in obesity, weight reduction"},
    {"id": "S4", "eligible": False, "text": "semaglutide versus placebo in obesity"},
    {"id": "S5", "eligible": False, "text": "bariatric surgery in obesity"},
]


def test_score_search_counts_found_and_missed():
    score = score_search("obesity AND tirzepatide AND placebo", CORPUS)
    assert score.retrieved == ("S1", "S2")
    assert score.missed == ("S3",)
    assert score.gold_total == 3
    assert score.hits == 2


def test_score_search_recall_and_precision():
    score = score_search("obesity AND tirzepatide AND placebo", CORPUS)
    assert score.recall == pytest.approx(2 / 3)
    assert score.precision == pytest.approx(1.0)


def test_score_search_reports_irrelevant_hits():
    score = score_search("obes*", CORPUS)
    assert set(score.irrelevant) == {"S4", "S5"}
    assert score.recall == pytest.approx(1.0)
    assert score.precision == pytest.approx(3 / 5)


def test_score_search_perfect_flag():
    assert score_search("tirzepatide", [{"id": "A", "eligible": True, "text": "tirzepatide"}]).perfect
    assert not score_search("obesity", CORPUS).perfect


def test_score_search_with_no_gold_records_has_zero_recall():
    score = score_search("obesity", [{"id": "A", "eligible": False, "text": "obesity"}])
    assert score.recall == 0.0
    assert score.precision == 0.0


def test_score_search_surfaces_query_errors():
    with pytest.raises(QueryError):
        score_search("obesity AND", CORPUS)


CONCEPTS = {
    "Population": ["obesity", "obese", "body mass index"],
    "Intervention": ["tirzepatide", "dual agonist"],
    "Outcome": ["weight loss", "body weight"],
}


def test_concept_gaps_names_the_missing_wording():
    gaps = concept_gaps(
        '(obesity OR obese) AND tirzepatide AND "weight loss"',
        "tirzepatide versus placebo in obese adults, change in body weight",
        CONCEPTS,
    )
    assert len(gaps) == 1
    assert "Outcome" in gaps[0]
    assert "body weight" in gaps[0]


def test_concept_gaps_is_empty_when_every_wording_is_covered():
    gaps = concept_gaps(
        '(obesity OR obese) AND (tirzepatide OR "dual agonist") AND ("weight loss" OR "body weight")',
        "dual agonist in obese adults, body weight change",
        CONCEPTS,
    )
    assert gaps == []


def test_concept_gaps_ignores_concepts_the_record_does_not_use():
    gaps = concept_gaps("obesity", "obesity trial with no drug named", CONCEPTS)
    assert gaps == []


# ------------------------------------------------------------------ PRISMA flow
def consistent_flow(**overrides):
    base = dict(
        database_records=100,
        register_records=0,
        duplicates_removed=10,
        records_screened=90,
        title_abstract_excluded=80,
        full_text_assessed=10,
        included=4,
        exclusion_reasons=(("Wrong population", 3), ("Wrong comparator", 3)),
    )
    base.update(overrides)
    return PrismaFlow(**base)


def codes(flow):
    return [finding.code for finding in prisma_check(flow)]


def test_consistent_flow_has_no_findings():
    assert prisma_check(consistent_flow()) == []
    assert prisma_consistent(consistent_flow())


def test_identified_adds_registers():
    flow = consistent_flow(register_records=20, duplicates_removed=10, records_screened=110,
                           title_abstract_excluded=100, full_text_assessed=10, included=4)
    assert flow.identified == 120
    assert prisma_consistent(flow)


def test_screen_mismatch_is_detected():
    flow = consistent_flow(records_screened=95)
    found = [f for f in prisma_check(flow) if f.code == "screen_mismatch"]
    assert found and found[0].expected == 90 and found[0].entered == 95


def test_assess_mismatch_is_detected():
    flow = consistent_flow(title_abstract_excluded=78)
    found = [f for f in prisma_check(flow) if f.code == "assess_mismatch"]
    assert found and found[0].expected == 12


def test_include_mismatch_is_detected():
    flow = consistent_flow(included=6)
    found = [f for f in prisma_check(flow) if f.code == "include_mismatch"]
    assert found and found[0].expected == 4 and found[0].entered == 6


def test_duplicates_over_identified_is_detected():
    assert "duplicates_over_identified" in codes(consistent_flow(duplicates_removed=200))


def test_negative_count_is_detected():
    assert "negative" in codes(consistent_flow(included=-1))


def test_missing_reasons_is_detected():
    flow = consistent_flow(exclusion_reasons=(), included=4)
    assert "missing_reasons" in codes(flow)


def test_blank_reason_name_is_detected():
    flow = consistent_flow(exclusion_reasons=(("", 6),))
    assert "blank_reason" in codes(flow)


def test_derived_stages():
    flow = consistent_flow()
    assert flow.after_duplicates == 90
    assert flow.expected_assessed == 10
    assert flow.excluded_at_full_text == 6
    assert flow.expected_included == 4


def test_errors_are_reported_before_consistent_result():
    assert not prisma_consistent(consistent_flow(included=7))


# --------------------------------------------------------------- ITC triage
def study(sid, treatment, comparator, population="Adults with obesity",
          weeks=72, design="RCT", n=500):
    return Study(sid, treatment, comparator, population, weeks, design, n)


TWO_ARM = [
    study("T1", "Tirzepatide", "Placebo", weeks=72),
    study("T2", "Semaglutide", "Placebo", weeks=68),
]


def test_head_to_head_rct_wins():
    network = TWO_ARM + [study("T3", "Tirzepatide", "Semaglutide", weeks=70)]
    result = triage(network, ("Tirzepatide", "Semaglutide"))
    assert result.verdict == DIRECT
    assert result.connected
    assert result.path == ("Tirzepatide", "Semaglutide")


def test_common_comparator_gives_feasible_nma():
    result = triage(TWO_ARM, ("Tirzepatide", "Semaglutide"))
    assert result.verdict == NMA
    assert result.defensible
    assert result.path == ("Tirzepatide", "Placebo", "Semaglutide")
    assert result.n_treatments == 3
    assert result.n_studies == 2


def test_population_difference_forces_caution():
    network = [
        study("T1", "Tirzepatide", "Placebo", weeks=72),
        study("T2", "Semaglutide", "Placebo", population="Adults with obesity and type 2 diabetes", weeks=68),
    ]
    result = triage(network, ("Tirzepatide", "Semaglutide"))
    assert result.verdict == NMA_CAUTION
    assert not result.defensible
    assert any("population" in reason.lower() for reason in result.reasons)


def test_follow_up_spread_forces_caution():
    network = [
        study("T1", "Tirzepatide", "Placebo", weeks=72),
        study("T2", "Semaglutide", "Placebo", weeks=40),
    ]
    result = triage(network, ("Tirzepatide", "Semaglutide"))
    assert result.verdict == NMA_CAUTION
    assert result.follow_up_spread == pytest.approx(1.8)
    assert any("Follow-up" in reason for reason in result.reasons)


def test_follow_up_tolerance_is_configurable():
    network = [
        study("T1", "Tirzepatide", "Placebo", weeks=72),
        study("T2", "Semaglutide", "Placebo", weeks=40),
    ]
    assert triage(network, ("Tirzepatide", "Semaglutide"), follow_up_tolerance=2.0).verdict == NMA


def test_disconnected_network_is_not_defensible():
    network = [
        study("T1", "Tirzepatide", "Placebo"),
        study("T2", "Semaglutide", "Orlistat"),
    ]
    result = triage(network, ("Tirzepatide", "Semaglutide"))
    assert result.verdict == NOT_DEFENSIBLE
    assert not result.connected
    assert result.path == ()
    assert result.blockers


def test_disconnected_network_with_ipd_allows_maic():
    network = [
        study("T1", "Tirzepatide", "Placebo"),
        study("T2", "Semaglutide", "Orlistat"),
    ]
    result = triage(network, ("Tirzepatide", "Semaglutide"), ipd_available=True)
    assert result.verdict == MAIC


def test_all_single_arm_links_need_ipd():
    network = [
        study("T1", "Tirzepatide", "Placebo", design="Single-arm"),
        study("T2", "Semaglutide", "Placebo", design="Single-arm"),
    ]
    assert triage(network, ("Tirzepatide", "Semaglutide")).verdict == NOT_DEFENSIBLE
    assert triage(network, ("Tirzepatide", "Semaglutide"), ipd_available=True).verdict == MAIC


def test_one_weak_link_is_caution_not_blocked():
    network = [
        study("T1", "Tirzepatide", "Placebo"),
        study("T2", "Semaglutide", "Placebo", design="Observational"),
    ]
    result = triage(network, ("Tirzepatide", "Semaglutide"))
    assert result.verdict == NMA_CAUTION
    assert any("not randomised" in reason for reason in result.reasons)


def test_target_must_be_two_treatments():
    with pytest.raises(ValueError):
        triage(TWO_ARM, ("Tirzepatide", "Placebo", "Semaglutide"))


def test_unknown_target_is_not_defensible():
    result = triage(TWO_ARM, ("Tirzepatide", "Untested"))
    assert result.verdict == NOT_DEFENSIBLE
    assert not result.connected


def test_shortest_path_prefers_the_closer_route():
    network = [
        study("T1", "A", "B"),
        study("T2", "B", "C"),
        study("T3", "A", "C"),
    ]
    assert triage(network, ("A", "C")).path == ("A", "C")


def test_network_rows_groups_by_comparison():
    rows = network_rows(TWO_ARM + [study("T4", "Semaglutide", "Placebo", n=100)])
    placebo_rows = [row for row in rows if "Placebo" in row["Comparison"]]
    assert len(placebo_rows) == 2
    semaglutide = next(row for row in placebo_rows if "Semaglutide" in row["Comparison"])
    assert semaglutide["Studies"] == 2
    assert semaglutide["Patients"] == 600


def test_network_rows_marks_designs():
    rows = network_rows([study("T1", "A", "B", design="Single-arm")])
    assert rows[0]["Designs"] == "Single-arm"


def test_reports_not_retrieved_reconcile():
    """PRISMA 2020: full texts assessed = screened - excluded - not retrieved."""
    flow = consistent_flow()
    shifted = PrismaFlow(**{**flow.__dict__, "not_retrieved": 2, "full_text_assessed": flow.full_text_assessed - 2,
                            "exclusion_reasons": (("Wrong population", 3), ("Wrong comparator", 1))})
    assert "assess_mismatch" not in codes(shifted)
    assert "assess_mismatch" in codes(PrismaFlow(**{**flow.__dict__, "not_retrieved": 2}))


def test_disconnected_network_calls_maic_unanchored():
    studies = [
        Study("A", "Tirzepatide", "Placebo", "Adults", 72, "RCT", 100),
        Study("B", "Semaglutide", "Lifestyle", "Adults", 68, "RCT", 100),
    ]
    for ipd in (True, False):
        result = triage(studies, ("Tirzepatide", "Semaglutide"), ipd_available=ipd)
        text = " ".join(result.reasons + result.blockers)
        assert "unanchored" in text and "anchored MAIC" not in text.replace("unanchored MAIC", "")
