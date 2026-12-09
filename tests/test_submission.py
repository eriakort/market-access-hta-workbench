"""Submission writing: the rubric has to be sharp enough to teach, and stable."""
import re

import pytest

from ma import submission


@pytest.fixture(scope="module")
def markets():
    return submission.markets()


def test_seven_routes_load(markets):
    assert len(markets) == 7
    assert len({m.key for m in markets}) == 7
    assert len({m.body for m in markets}) == 7


def test_every_market_has_the_three_parts(markets):
    for market in markets:
        assert tuple(p.key for p in market.parts) == submission.PART_KEYS
        assert all(p.prompt for p in market.parts)
        assert all(p.word_budget > 0 for p in market.parts)


def test_prompts_are_questions(markets):
    for market in markets:
        for part in market.parts:
            assert part.prompt.rstrip().endswith("?"), f"{market.body}/{part.key} prompt is not a question"


def test_sources_are_https_and_dated(markets):
    for market in markets:
        assert market.source_url.startswith("https://"), market.body
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", market.last_verified), market.body


def test_every_element_explains_why(markets):
    for market in markets:
        for part in market.parts:
            assert part.elements, f"{market.body}/{part.key} has no required elements"
            for element in part.elements:
                assert element.keywords, f"{market.body}/{element.code} has no keywords"
                assert len(element.why) > 40, f"{market.body}/{element.code} does not explain itself"


def test_model_answers_score_full_marks(markets):
    """The reference answers define the ceiling: if one drops, the rubric or the
    keyword list has drifted and the learner is being marked against a broken key."""
    for market in markets:
        assessment = submission.assess(market, market.model_drafts())
        assert assessment.score >= 85, f"{market.body} model answer scores {assessment.score}"
        assert assessment.findings == (), f"{market.body} model answer still has findings"
        assert assessment.covered == assessment.required, f"{market.body} model misses an element"


def test_model_drafts_map_the_three_parts(markets):
    for market in markets:
        drafts = market.model_drafts()
        assert set(drafts) == set(submission.PART_KEYS)
        assert all(drafts[key] for key in submission.PART_KEYS)


def test_empty_draft_is_not_an_answer(markets):
    nice = submission.market_by_key("nice")
    assessment = submission.assess(nice, {})
    assert assessment.score == 0.0
    assert assessment.verdict == "Not yet an answer"
    assert assessment.tone == "negative"
    assert {f.code for f in assessment.findings} == {"position-empty", "evidence-empty", "ask-empty"}
    assert all(f.severity == "high" for f in assessment.findings)


def test_missing_comparator_is_named(markets):
    nice = submission.market_by_key("nice")
    assessment = submission.assess(nice, {
        "position": "We claim 0.42 QALYs at £28,000 per QALY inside the £25,000 to £35,000 band, in the NHS reference case "
                    "with a 3.5% discount and the severity modifier applied.",
        "evidence": nice.model["evidence"],
        "ask": nice.model["ask"],
    })
    position = assessment.part("position")
    assert "Comparator is standard NHS care" in position.missing
    assert any(f.code == "position-comparator" for f in assessment.findings)
    assert assessment.score < 100


def test_evidence_without_numbers_is_flagged(markets):
    nice = submission.market_by_key("nice")
    assessment = submission.assess(nice, {
        "position": nice.model["position"],
        "evidence": "The ICER is cost-effective on a probabilistic sensitivity analysis with utilities taken from the "
                    "trial, so the conclusion holds under uncertainty and the committee should accept it.",
        "ask": nice.model["ask"],
    })
    assert any(f.code == "evidence-numbers" for f in assessment.findings)
    assert assessment.part("evidence").numbers == 0
    assert assessment.part("evidence").score < 100


def test_over_budget_is_flagged_and_costs_score(markets):
    nice = submission.market_by_key("nice")
    filler = " ".join(["background"] * 120)
    assessment = submission.assess(nice, {
        "position": nice.model["position"] + " " + filler,
        "evidence": nice.model["evidence"],
        "ask": nice.model["ask"],
    })
    position = assessment.part("position")
    assert position.over_budget > 0
    assert any(f.code == "position-long" for f in assessment.findings)
    assert position.score < 100


def test_whole_word_matching_does_not_credit_lookalikes():
    assert submission._present("the ICER is £28,000", "icer") is True
    assert submission._present("this is a pricer, not an icer", "icer") is True
    assert submission._present("the pricer is aggressive", "icer") is False
    assert submission._present("service medical rendu", "service médical rendu") is False
    assert submission._present("SMR is important", "smr") is True


def test_phrases_tolerate_whitespace():
    assert submission._present("NHS and personal\nsocial   services perspective", "nhs and personal social services") is True


def test_assessment_is_deterministic(markets):
    nice = submission.market_by_key("nice")
    first = submission.assess(nice, nice.model_drafts())
    second = submission.assess(nice, nice.model_drafts())
    assert first == second


def test_weakest_part_points_at_the_empty_one(markets):
    nice = submission.market_by_key("nice")
    assessment = submission.assess(nice, {"evidence": nice.model["evidence"], "ask": nice.model["ask"]})
    assert assessment.weakest == "Position"


def test_verdict_thresholds():
    assert submission._verdict(90)[0] == "Submission-ready"
    assert submission._verdict(70)[0] == "Defensible with edits"
    assert submission._verdict(50)[0] == "Missing elements the committee will notice"
    assert submission._verdict(10)[0] == "Not yet an answer"


def test_german_route_refuses_the_icer_frame(markets):
    """G-BA does not decide on an ICER, so its evidence part must ask for the absence."""
    gba = submission.market_by_key("gba")
    codes = {element.code for element in gba.part("evidence").elements}
    assert "noicer" in codes
    assert "zvt" in {element.code for element in gba.part("position").elements}
    assessment = submission.assess(gba, {
        "position": "We claim added benefit of beträchtlich in the subgroup against the zweckmäßige Vergleichstherapie, "
                    "in the population named in the label.",
        "evidence": "The ICER is £28,000 per QALY against the comparator in a direct comparison, with mortality and "
                    "health-related quality of life endpoints and adverse events reported.",
        "ask": "We ask the G-BA to record beträchtlich added benefit in the restricted subgroup and to negotiate the "
               "Erstattungsbetrag price with a rebate.",
    })
    assert "No ICER in the added-benefit decision" in assessment.part("evidence").missing


def test_differences_cover_every_market_with_distinct_lessons(markets):
    rows = submission.differences()
    assert len(rows) == len(markets)
    assert len({row["What changes here"] for row in rows}) == len(rows)
    assert all(row["What changes here"] and row["Body"] for row in rows)


def test_market_by_key_rejects_unknown(markets):
    with pytest.raises(KeyError):
        submission.market_by_key("not-a-market")


def test_covered_and_missing_partition_the_elements(markets):
    nice = submission.market_by_key("nice")
    assessment = submission.assess(nice, {"position": nice.model["position"]})
    for part, scored in zip(nice.parts, assessment.parts):
        assert len(scored.covered) + len(scored.missing) == len(part.elements)


# --- review fixes (content accuracy) ---------------------------------------
def test_nice_severity_modifier_is_a_qaly_weight_not_a_band_shift():
    nice = submission.market_by_key("nice")
    text = " ".join(e.why for p in nice.parts for e in p.elements) + nice.model["position"]
    assert "moves a claim" not in text and "opens for this population" not in text
    assert "1.2 or 1.7" in text


def test_italy_does_not_claim_a_payback_exemption():
    aifa = submission.market_by_key("aifa")
    assert "exempts it from the standard payback" not in aifa.model["ask"]
    assert "repaid" in aifa.model["ask"]


def test_germany_case_is_flagged_hypothetical():
    gba = submission.market_by_key("gba")
    assert "§34" in gba.model["position"] and "metformin" not in gba.model["position"]


def test_every_model_answer_still_scores_full_marks():
    for market in submission.markets():
        assert submission.assess(market, market.model_drafts()).score == 100, market.key
