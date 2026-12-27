import pytest

from src.scoring.role_match import compare_roles, match_score, top_missing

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


def make_ads(text, how_many):
    """Make a list of fake job ads that all say the same thing."""
    return [{"title": "Job", "full_text": text, "posted_date": "2026-12-20"}] * how_many


def test_compare_roles_puts_best_match_first():
    ads_by_role = {
        "Developer": make_ads("We need Python.", 5),   # resume has none of this
        "Analyst": make_ads("We need SQL.", 5),        # resume has all of this
    }
    rows = compare_roles(ads_by_role, {"SQL"})
    assert rows[0]["role"] == "Analyst"
    assert rows[1]["role"] == "Developer"


def test_compare_roles_skips_role_with_too_few_ads():
    ads_by_role = {"Electrician": make_ads("We need SQL.", 2)}   # only 2 ads, we need 5
    rows = compare_roles(ads_by_role, {"SQL"})
    assert rows[0]["match"] is None
    assert rows[0]["note"] == "not enough job ads yet"


def test_compare_roles_gives_no_score_when_ads_have_no_known_skills():
    ads_by_role = {"Mystery": make_ads("We need a friendly person.", 5)}
    rows = compare_roles(ads_by_role, {"SQL"})
    assert rows[0]["match"] is None
    assert rows[0]["note"] == "no known skills found in the ads"


def test_compare_roles_keeps_every_role():
    ads_by_role = {
        "Analyst": make_ads("We need SQL.", 5),                 # gets a score
        "Electrician": make_ads("We need SQL.", 2),             # too few ads
        "Mystery": make_ads("We need a friendly person.", 5),   # no known skills
    }
    rows = compare_roles(ads_by_role, {"SQL"})
    assert len(rows) == 3
    assert {row["role"] for row in rows} == {"Analyst", "Electrician", "Mystery"}
