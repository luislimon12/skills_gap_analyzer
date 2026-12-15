"""Job level (intern / junior / mid / senior) mined from posting titles and descriptions.

Covers: title cues, trap titles where a seniority word is not about seniority, the
years-of-experience fallback in descriptions, title-over-description priority, and that
postings loaded from the database carry the level.
"""

import pytest

from src.db.jobs_repo import load_jobs_for_role
from src.scoring.job_level import classify_level, level_from_years
from tests.helpers import make_job, upsert


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Data Analyst Intern", "intern"),
        ("Summer Co-op Student - Data", "intern"),
        ("Business Intelligence Internship (Fall 2026)", "intern"),
        ("Junior Data Analyst", "junior"),
        ("Jr. Data Scientist", "junior"),
        ("Data Analyst I", "junior"),
        ("Data Analyst I - Remote", "junior"),
        ("Entry Level Business Analyst", "junior"),
        ("New Grad Software Engineer", "junior"),
        ("Associate Data Scientist", "junior"),
        ("Data Analyst II", "mid"),
        ("Intermediate Data Engineer", "mid"),
        ("Mid-Level Data Analyst", "mid"),
        # A numeral followed by a comma still ends the core title.
        ("Data Analyst I, Finance", "junior"),
        ("Data Analyst II, Finance", "mid"),
        ("Data Analyst, II", "mid"),
        ("Data Analyst, Junior", "junior"),
        ("Data Analyst - $1,000 Signing Bonus", "unknown"),
        ("Earn 1,000 Weekly Data Analyst", "unknown"),
        ("Senior Data Analyst", "senior"),
        ("Sr Data Engineer", "senior"),
        ("Lead Data Scientist", "senior"),
        ("Team Lead, Business Intelligence", "senior"),
        ("Principal Data Engineer", "senior"),
        ("Data Analyst III", "senior"),
        ("Analytics Manager", "senior"),
        ("Staff Software Engineer", "senior"),
        ("Data Analyst - Senior", "senior"),
        # Seniority words that are not about seniority.
        ("Senior Care Aide", "unknown"),
        ("Lead Generation Specialist", "unknown"),
        ("Staff Accountant", "unknown"),
        ("Data Analyst - Student Services", "unknown"),
        ("Data Analyst", "unknown"),
        ("Power BI Developer", "unknown"),
    ],
)
def test_job_level_comes_from_the_title(title, expected):
    # No description is passed, so only the title rules can decide.
    assert classify_level(title) == expected


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("Requires 3+ years of experience with SQL.", "mid"),
        ("Minimum of 5 years of hands-on experience.", "senior"),
        ("0-2 years experience in analytics.", "junior"),
        ("2 to 4 years of relevant work experience.", "junior"),
        ("We have served clients for 25 years. 7+ years of professional experience.", "senior"),
        # Decimals count from the whole number, not from the digit after the point.
        ("1.5 years of experience.", "junior"),
        ("3.5+ years of experience.", "mid"),
        ("1.5-2.5 years of experience.", "junior"),
        ("Strong SQL skills.5+ years of experience.", "senior"),
        # Possessive forms, with a straight or a curly apostrophe.
        ("5 years' experience in analytics.", "senior"),
        ("3 years\u2019 relevant experience.", "mid"),
        ("1 year's experience.", "junior"),
        ("This is an entry-level role for new grads.", "junior"),
        ("Open to students currently enrolled in a degree.", "intern"),
        ("Founded 10 years ago, we value experience.", "unknown"),
        ("Strong SQL and Python skills.", "unknown"),
        (None, "unknown"),
    ],
)
def test_job_level_falls_back_to_experience_wording(description, expected):
    # "Data Analyst" has no seniority signal, so the description decides.
    assert classify_level("Data Analyst", description) == expected


def test_title_wins_over_description_and_years_map_to_levels():
    assert classify_level("Senior Data Analyst", "1+ years of experience") == "senior"
    assert classify_level(None, None) == "unknown"
    assert [level_from_years(y) for y in (0, 2, 3, 4, 5, 10)] == [
        "junior", "junior", "mid", "mid", "senior", "senior"]


def test_stored_postings_carry_their_job_level(engine):
    # Round trip through the real upsert/load code: job_level is added by _posting_dict().
    upsert(engine, [
        make_job(1, title="Junior Data Analyst"),
        make_job(2, title="Data Analyst", description="Requirements: 6+ years of SQL experience."),
        make_job(3, title="Data Analyst"),
    ])
    with engine.connect() as conn:
        postings = load_jobs_for_role(conn, "Data Analyst")
    assert {p["source_id"]: p["job_level"] for p in postings} == {
        "1": "junior", "2": "senior", "3": "unknown"}
