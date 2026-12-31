"""Check an interview report before it is saved."""

import re
from datetime import date

EMAIL_PATTERN = re.compile(r"\S+@\S+\.\S+")


def check_report(answers, today=None):
    """Return a list of problems with the report. An empty list means it's fine."""
    today = today or date.today()
    problems = []

    if not (answers.get("company") or "").strip():
        problems.append("Pick or type a company.")

    if not answers.get("skills"):
        problems.append("Pick at least 1 skill.")

    if answers.get("date") and answers["date"] > today:
        problems.append("The interview date can't be in the future.")

    if EMAIL_PATTERN.search(answers.get("covered") or ""):
        problems.append("Please remove email addresses from your answer.")

    return problems
