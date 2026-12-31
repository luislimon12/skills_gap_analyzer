from datetime import date

from src.scoring.interview_report import check_report

TODAY = date(2026, 12, 29)


def good_report():
    """A fully filled-in, sensible report that should pass every check."""
    return {
        "company": "RBC",
        "role": "Data Analyst",
        "date": date(2026, 11, 15),
        "difficulty": 4,
        "skills": ["SQL", "Power BI"],
        "covered": "SQL joins and basic queries, Power BI DAX functions",
    }


def test_good_report_has_no_problems():
    assert check_report(good_report(), today=TODAY) == []


def test_report_without_company_is_rejected():
    report = good_report()
    report["company"] = "   "
    assert check_report(report, today=TODAY) == ["Pick or type a company."]


def test_report_without_skills_is_rejected():
    report = good_report()
    report["skills"] = []
    assert check_report(report, today=TODAY) == ["Pick at least 1 skill."]

def test_report_with_future_date_is_rejected():
    report = good_report()
    report["date"] = date(2027, 1, 15)
    assert check_report(report, today=TODAY) == ["The interview date can't be in the future."]

def test_report_with_email_in_text_is_rejected():
    report = good_report()
    report["covered"] = "SQL joins, ask jsmith@rbc.com for more"
    assert check_report(report, today=TODAY) == ["Please remove email addresses from your answer."]
