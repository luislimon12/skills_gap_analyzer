# Change log: job level mining (`feature/job-level`)

From the meeting notes: *"mine job level, junior, intern, experienced."*

Branch: `feature/job-level`, based on `main` at `de21b4c`.

## What it does

Every posting now gets a seniority level: `intern`, `junior`, `mid`, `senior` or `unknown`.

1. **Title first.** Titles are always complete, so they are trusted first. Examples: "Senior Data Analyst" is senior, "Data Analyst I" is junior.
2. **Description second.** Used only when the title has no signal. A phrase like "3+ years of experience" decides, using the smallest number of years asked for:
   - 0–2 years: junior
   - 3–4 years: mid
   - 5+ years: senior
3. **Otherwise `unknown`.** It never guesses.
4. **Traps that are blocked:**
   - "Senior Care Aide": care for seniors, not a senior role.
   - "Lead Generation": a sales task, not a team lead.
   - "Staff Accountant": usually entry level.
   - "Student Services": a department name, not a student job.

On the dashboard, a **Job level** filter sits next to Country and Province / state. Choosing a level re-scores the resume against postings at that level only: demand, Wilson CI, weighted demand, GapScore, FitScore and the charts. The posting table also gets a **Level** column.

## Files changed

| File | Change |
|---|---|
| `src/scoring/job_level.py` | **New.** `classify_level(title, description)`, `level_from_years()`, `LEVELS`, `LEVEL_LABELS`. Each regex is written in `re.VERBOSE` form with inline comments and examples. |
| `src/db/jobs_repo.py` | `_posting_dict()` adds `"job_level"`. It is computed when postings are read, so there is no new DB column and no migration. |
| `src/dashboard/app.py` | Adds the "Job level" selectbox, with a count for each level, after the location filters. Also adds the Level column in the browse table. The level is part of the analysis key and the skill-search state, so changing it counts as a new analysis or refresh. The caption now reads "after location and level filters". |
| `tests/test_job_level.py` | **New.** 53 tests: 34 titles (including trap titles), 17 descriptions, title-over-description priority, and a DB round trip. |
| `tests/test_web.py` | One AppTest checks that the filter only offers levels present in the sample, shows their counts, and narrows the analysed sample. |
| `docs/CHANGES_job_level.md` | **New.** This file. |

## Commits

1. `c6d8efa`: **Mine job level (intern/junior/mid/senior) from postings.** Adds the feature, the dashboard filter and the tests.
2. **Comment job level code and add change log.** English comments and examples for every regex, comments on the dashboard, repo and test changes, and this file. Behavior is unchanged: the old and new `classify_level` return the same result for all 864 title × description combinations tried.
3. **Fix three job level regex misses.**
   - "1.5 years of experience" is read as 1 year (junior), not 5 (senior).
   - "Data Analyst II, Finance" is mid: a numeral before a comma now counts, like one at the end of the title.
   - "5 years' experience" and "1 year's experience" are recognised, with a straight or curly apostrophe.

## Verification

- `pytest`: 143 passed, 1 failed. The failure is `test_only_one_worker_can_hold_the_lock`. It also fails on `main` before these changes, and only on Windows, because the test reads a file it holds an OS lock on. CI runs on Linux.
- Doctests in `src/scoring/job_level.py` pass: `pytest --doctest-modules src/scoring/job_level.py`.
- Manual check in the dashboard with 9 demo postings:
  - Level counts shown: Intern 1, Junior 2, Mid 2, Senior 2, Unknown 2.
  - Selecting "Senior / lead" narrows the sample to 2 postings.
  - The Level column shows the right labels.

## Not changed / known limits

- No schema change. The level is recomputed on every load, so improving the rules also updates old postings.
- Adzuna descriptions are ~500-character excerpts. A posting whose title has no level and whose excerpt cuts off before the experience sentence stays `unknown`.
- Found while testing, but not changed (existing code in `src/scoring/demand_scorer.py`): requirement weighting works line by line. When an excerpt puts "Requirements: SQL. Nice to have: Power BI" on one line, SQL is also weighted as "preferred" (0.5).
