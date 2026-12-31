"""Form where students report what an interview covered. Nothing is saved yet."""

import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st  # noqa: E402
from sqlalchemy import select  # noqa: E402

from src.dashboard.utils import load_settings, settings_engine  # noqa: E402
from src.db.schema import jobs  # noqa: E402
from src.scoring.skill_matcher import load_taxonomy  # noqa: E402
from src.worker.config import load_ingestion_config  # noqa: E402

st.set_page_config(page_title="Report an interview - Skills Gap Analyzer", layout="centered")

# Part 2: the choices for the dropdowns
ASSESSMENT_TYPES = ["Coding test", "Excel test", "Case study", "Written test",
                    "Personality test", "Presentation", "Group exercise", "Other"]

settings = load_settings()
engine = settings_engine(settings)
roles = load_ingestion_config()["queries"] or settings["target_roles"]
skill_names = sorted({skill.name for skill in load_taxonomy()})
with engine.connect() as conn:
    company_names = sorted({row[0] for row in conn.execute(select(jobs.c.company).distinct()) if row[0]})

# Part 3: the form
st.title("Report an interview")
st.write("Help other students prepare. Describe the topics, not the exact questions. "
         "No names or emails are saved.")

with st.form("interview_report"):
    company = st.selectbox("Company", company_names, index=None,
                           placeholder="Pick or type a company", accept_new_options=True)
    role = st.selectbox("Role", roles, index=None, placeholder="Pick a role")
    when = st.date_input("When was the interview?", max_value=date.today())
    difficulty = st.slider("How hard was it?", 1, 5, 3, help="1 = easy, 5 = very hard")
    rounds = st.number_input("How many interviews?", min_value=1, max_value=10, value=1)
    had_test = st.radio("Was there a test?", ["Yes", "No"], horizontal=True)
    test_types = st.multiselect("What kind of assessment?", ASSESSMENT_TYPES)
    covered = st.text_area("In a sentence or two, what did the assessment or technical round cover?",
                           max_chars=300,
                           placeholder="For example: SQL joins and basic queries, Power BI DAX functions")
    skills = st.multiselect("Skills that came up", skill_names)
    weeks = st.number_input("Weeks to hear back (optional)", min_value=0, max_value=26, value=None)
    status = st.radio("You are a...", ["Student", "Graduate", "Prefer not to say"], index=2)
    sent = st.form_submit_button("Submit report")

# Part 4: what Submit does, for now
if sent:
    answers = {
        "company": company, "role": role, "date": when, "difficulty": difficulty,
        "rounds": rounds, "had_test": had_test == "Yes", "test_types": test_types,
        "covered": covered.strip(), "skills": skills, "weeks": weeks, "status": status,
    }
    st.success("Here's what you sent. Nothing was saved, this is a test version.")
    st.json(answers, expanded=True)
