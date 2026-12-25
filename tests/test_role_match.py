import pytest

from src.scoring.role_match import match_score, top_missing

WANTED = {"SQL": 0.8, "Excel": 0.6}


def test_some_skills_gives_share_of_weight():
    assert match_score(WANTED, {"SQL"}) == pytest.approx(0.8 / 1.4)


def test_all_skills_gives_full_match():
    assert match_score(WANTED, {"SQL", "Excel"}) == pytest.approx(1.0)


def test_no_matching_skills_gives_zero():
    assert match_score(WANTED, {"Python"}) == 0.0


def test_role_with_no_skills_gives_zero():
    assert match_score({}, {"SQL"}) == 0.0

def test_top_missing_finds_excel():
    assert top_missing(WANTED, {"SQL"}) == ["Excel"]


def test_top_missing_finds_sql():
    assert top_missing(WANTED, {"Excel"}) == ["SQL"]
