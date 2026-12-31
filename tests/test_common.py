"""Shared helpers: text cleaning, job title filter, and country/province lookup."""

import pytest

from src.common.geography import normalize_geography
from src.common.text import clean_text, html_to_text
from src.common.titles import title_matches_role


def test_html_to_text_handles_double_escaped_html():
    text = html_to_text(
        "&lt;p&gt;You will use &lt;strong&gt;SQL&lt;/strong&gt; daily.&lt;/p&gt;"
        "&lt;ul&gt;&lt;li&gt;3+ years of Python&lt;/li&gt;&lt;li&gt;dbt &amp;amp; Airflow&lt;/li&gt;&lt;/ul&gt;"
    )
    assert text == "You will use SQL daily.\n\n- 3+ years of Python\n- dbt & Airflow"


def test_clean_text_normalizes_bullets_ligatures_and_whitespace():
    raw = "• Built ﬁnancial dashboards  in  Tableau\r\n\r\n\r\n\r\n▪ SQL"
    assert clean_text(raw) == "- Built financial dashboards in Tableau\n\n- SQL"


@pytest.mark.parametrize("title, expected", [
    ("Senior Data Analyst, Growth", True),
    ("Analyst, Data & Insights", True),
    ("Business Analyst", False),
    ("Database Administrator", False),
])
def test_title_matches_role(title, expected):
    assert title_matches_role(title, "Data Analyst") is expected


@pytest.mark.parametrize(
    "location, country_hint, expected",
    [
        ("Toronto, ON", None, ("Canada", "Ontario")),
        ("Ottawa, Ontario, Canada", None, ("Canada", "Ontario")),
        ("Seattle, WA", None, ("United States", "Washington")),
        ("Ontario, California", None, ("United States", "California")),
        ("Remote", None, ("", "")),
    ],
)
def test_normalize_geography(location, country_hint, expected):
    assert normalize_geography(location, country_hint) == expected
