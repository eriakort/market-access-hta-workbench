"""Country pathway map: coverage of all nine markets and decision-layer distinctions."""
from ma.pages.country_access import pathways


def test_nine_unique_market_pathways_are_available():
    rows = pathways()
    assert len(rows) == 9
    assert len({row["key"] for row in rows}) == 9
    assert len({row["market"] for row in rows}) == 9


def test_every_pathway_has_actionable_decision_and_evidence_content():
    required = {"route", "decision", "evidence", "economics", "execution", "failure", "source", "url", "verification"}
    for row in pathways():
        assert required <= row.keys(), row["market"]
        for field in required:
            assert row[field].strip(), f"{row['market']}: {field}"
        assert row["url"].startswith("https://"), row["market"]


def test_pathway_map_distinguishes_assessment_from_implementation():
    text = " ".join(row["route"] + " " + row["execution"] for row in pathways()).casefold()
    for concept in ("implementation", "regional", "payer", "price", "funding"):
        assert concept in text


def test_germany_does_not_frame_amnog_as_icer_threshold_decision():
    germany = next(row for row in pathways() if row["key"] == "germany")
    assert "not an icer threshold decision" in germany["economics"].casefold()
    assert "appropriate comparator" in germany["decision"].casefold()


def test_ireland_does_not_treat_ncpe_as_final_funder():
    ireland = next(row for row in pathways() if row["key"] == "ireland")
    assert "does not itself constitute the final" in ireland["decision"].casefold()


def test_spain_distinguishes_ipt_cipm_and_regional_implementation():
    spain = next(row for row in pathways() if row["key"] == "spain")
    assert all(term in spain["route"].casefold() for term in ("ipt", "cipm", "autonomous communities"))
