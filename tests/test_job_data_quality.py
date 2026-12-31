"""Which ads are kept, how their skills are weighted, and what a rejected search does to a run."""

from datetime import timedelta

import pytest

from src.db import runs_repo
from src.scoring.demand_scorer import demand_profile
from src.sources.base import FetchResult, SourceError
from src.worker.config import ConfigError, load_ingestion_config
from src.worker.cycle import run_cycle
from src.worker.title_filter import title_fits_role
from tests.helpers import T0, FakeSource, make_job, pages_of, statuses, worker_config

ALIASES = load_ingestion_config()["title_aliases"]


@pytest.fixture(autouse=True)
def alerts_sent(monkeypatch):
    sent = []
    monkeypatch.setattr("src.worker.cycle.send_alert", lambda *args, **kwargs: sent.append(args[0]))
    return sent


# ---------------------------------------------------------------- job titles


@pytest.mark.parametrize("role, title, country, kept", [
    ("Registered Nurse", "Registered Nurses, ICU", "ca", True),
    ("Registered Nurse", "RN - Emergency", "ca", True),
    ("Personal Support Worker", "Personal Support Workers (PSW)", "ca", True),
    ("Line Cook", "Line Cooks", "ca", True),
    ("Software Developer", "Senior Software Engineer", "us", True),
    ("Warehouse Associate", "Warehouse Worker - Nights", "ca", True),
    ("Data Analyst", "Analyst, Data & Insights", "ca", True),
    ("AZ Driver", "AZ/DZ Drivers", "ca", True),
    ("AZ Driver", "Truck Driver, AZ", "ca", True),
    ("AZ Driver", "Delivery Driver (Tempe, AZ)", "us", False),
    ("Data Analyst", "Business Analyst", "ca", False),
    ("Software Developer", "Sales Engineer, Software", "ca", True),  # word order is ignored
    ("Software Developer", "Mechanical Engineer", "ca", False),
    ("Registered Nurse", "Learning Coordinator", "ca", False),  # "RN" must be a whole word
])
def test_titles_kept_for_a_role(role, title, country, kept):
    assert title_fits_role(title, role, ALIASES.get(role, ()), country) is kept


def test_worker_uses_the_configured_aliases(engine):
    source = FakeSource({("ca", "Registered Nurse"): [
        [make_job(1, title="RN - Emergency"), make_job(2, title="Clinic Receptionist")],
    ]})
    config = worker_config(queries=["Registered Nurse"], title_aliases={"registered nurse": ["RN"]})
    run_cycle(engine, config, source=source, now=T0, sleep=lambda s: None)
    assert statuses(engine) == {"1": "active"}


def test_a_search_term_can_be_limited_to_some_countries(engine):
    source = FakeSource()
    config = worker_config(queries=["Data Analyst", "AZ Driver"], query_countries={"az driver": ["ca"]},
                           sources={"adzuna": {"countries": ["ca", "us"]}})
    run_cycle(engine, config, source=source, now=T0, sleep=lambda s: None)
    assert {(c.country, c.query) for c in source.calls} == {
        ("ca", "Data Analyst"), ("us", "Data Analyst"), ("ca", "AZ Driver"),
    }


def test_shipped_config_searches_az_driver_in_canada_only():
    config = load_ingestion_config()
    assert config["query_countries"] == {"AZ Driver": ["ca"]}
    assert "AZ Driver" in config["queries"]


@pytest.mark.parametrize("value", ['"ca"', "[]"])
def test_query_countries_with_the_wrong_shape_are_reported(tmp_path, value):
    path = tmp_path / "ingestion.yaml"
    path.write_text(f'queries: ["AZ Driver"]\nquery_countries:\n  "AZ Driver": {value}\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="query_countries"):
        load_ingestion_config(path)


def test_aliases_with_the_wrong_shape_are_reported(tmp_path):
    path = tmp_path / "ingestion.yaml"
    path.write_text('queries: ["Registered Nurse"]\ntitle_aliases:\n  "Registered Nurse": "RN"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="title_aliases"):
        load_ingestion_config(path)


# -------------------------------------------------------------- skill weights


def weights(text):
    rows = demand_profile([{"title": "Analyst", "full_text": text, "posted_date": None}])
    return {row["skill"]: "preferred" if row["preferred_count"] else "required" for row in rows}


@pytest.mark.parametrize("extra", [
    "We offer a competitive salary and annual bonus.",
    "There is a signing bonus of $2,000.",
    "French is an asset.",
])
def test_unrelated_wording_leaves_required_skills_alone(extra):
    result = weights(f"You need SQL and Python. {extra}")
    assert (result["SQL"], result["Python"]) == ("required", "required")


@pytest.mark.parametrize("sentence", [
    "Tableau is a bonus.", "Bonus points for Tableau.", "Nice-to-have: Tableau.", "Tableau is an asset.",
    "BI tools, e.g. Tableau, preferred.",
])
def test_preferred_wording_still_counts_in_its_own_sentence(sentence):
    result = weights(f"You need SQL. {sentence} You will report to finance.")
    assert (result["SQL"], result["Tableau"]) == ("required", "preferred")


def test_headings_still_apply_to_the_lines_below_them():
    result = weights("Requirements\n- SQL\nNice to have:\n- Tableau\n- Python\nAnnual bonus")
    assert result == {"SQL": "required", "Tableau": "preferred", "Python": "preferred"}


def test_a_pay_bonus_line_is_not_a_heading():
    assert weights("Annual bonus\nYou will use SQL") == {"SQL": "required"}


# ---------------------------------------------------------- rejected searches


class RejectingSource(FakeSource):
    """Answers HTTP 400 for the given (query, page) pairs."""

    def __init__(self, pages, rejected, status_code=400):
        super().__init__(pages)
        self.rejected, self.status_code = rejected, status_code

    def fetch(self, criteria) -> FetchResult:
        if (criteria.query, criteria.page) in self.rejected:
            self.calls.append(criteria)
            raise SourceError(f"rejected (HTTP {self.status_code})", permanent=True, status_code=self.status_code)
        return super().fetch(criteria)


def cycle(engine, source, hours=0, **config):
    return run_cycle(engine, worker_config(queries=["Data Analyst", "Accountant"], **config), source=source,
                     now=T0 + timedelta(hours=hours), sleep=lambda s: None)


def two_roles(rejected, **kwargs):
    return RejectingSource({
        ("ca", "Data Analyst"): pages_of("a1", "a2", "a3", "a4", "a5"),
        ("ca", "Accountant"): [[make_job("b1", title="Accountant")]],
    }, rejected, **kwargs)


def task(engine, query):
    with engine.connect() as conn:
        return next(t for t in runs_repo.all_tasks(conn) if t["query"] == query)


def test_a_rejected_search_does_not_stop_the_others(engine, alerts_sent):
    source = two_roles({("Data Analyst", 1)})
    summary = cycle(engine, source)
    assert summary.status == "partial" and "Data Analyst" in summary.error
    assert statuses(engine) == {"b1": "active"} and alerts_sent == []

    def tries():
        return sum(call.query == "Data Analyst" for call in source.calls)

    cycle(engine, source, hours=1)
    assert tries() == 1  # not retried every hour
    source.rejected = set()
    cycle(engine, source, hours=24)
    assert tries() > 1 and task(engine, "Data Analyst")["last_error"] is None
    assert "a5" in statuses(engine)


def test_a_rejected_deep_page_ends_that_scan_without_marking_jobs_stale(engine):
    source = two_roles({("Data Analyst", 3)})
    cycle(engine, source)
    done = task(engine, "Data Analyst")
    assert (done["status"], done["page"], done["previous_scan_started_at"]) == ("complete", 1, None)
    for hours in (24, 48, 72, 96):
        before = len(source.calls)
        cycle(engine, source, hours=hours)
        assert any(c.query == "Data Analyst" and c.page == 3 for c in source.calls[before:])  # re-scanned daily
    assert set(statuses(engine).values()) == {"active"}


def test_a_rejected_update_does_not_block_other_updates(engine):
    source = two_roles(set())
    cycle(engine, source)
    source.rejected = {("Data Analyst", 1)}
    source.pages[("ca", "Accountant")] = [[make_job("b2", title="Accountant")]]
    assert cycle(engine, source, hours=1).status == "partial"
    assert statuses(engine)["b2"] == "active"


def test_a_run_where_everything_is_rejected_fails_and_alerts(engine, alerts_sent):
    assert cycle(engine, two_roles({("Data Analyst", 1), ("Accountant", 1)})).status == "failed"
    assert alerts_sent == ["Worker run failed"]


def test_rejected_keys_still_stop_the_run_at_once(engine):
    source = two_roles({("Data Analyst", 1)}, status_code=401)
    assert cycle(engine, source).status == "failed"
    assert len(source.calls) == 1
