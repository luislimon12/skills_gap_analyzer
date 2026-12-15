"""Classify a posting's seniority (intern / junior / mid / senior) from its title and text.

How it works, in order:

1. Remove phrases where a seniority word does not mean seniority
   ("Senior Care Aide", "Lead Generation", "Student Services"...).
2. Look at the TITLE. Titles are always complete, so they are trusted first.
   The first level whose pattern matches wins, checked in this order:
   intern -> senior -> junior -> mid.
3. If the title has no signal, look at the DESCRIPTION:
   internship wording -> intern; otherwise the smallest "N years of experience"
   asked for decides (0-2 junior, 3-4 mid, 5+ senior); otherwise "entry-level" /
   "new grad" wording -> junior.
4. Nothing found -> "unknown". We never guess.

Adzuna descriptions are ~500-character excerpts, so the description step can miss
the sentence about experience; that is why the title always wins.

Examples:
    >>> classify_level("Senior Data Analyst")
    'senior'
    >>> classify_level("Data Analyst I - Remote")
    'junior'
    >>> classify_level("Data Analyst", "Requires 3+ years of experience with SQL.")
    'mid'
    >>> classify_level("Senior Care Aide")
    'unknown'
"""

import re

# The four levels, ordered from least to most senior. The dashboard shows them in this order.
LEVELS = ("intern", "junior", "mid", "senior")
UNKNOWN = "unknown"

# Human-friendly names shown in the dashboard's "Job level" filter and "Level" column.
LEVEL_LABELS = {
    "intern": "Intern / co-op",
    "junior": "Junior / entry",
    "mid": "Mid-level",
    "senior": "Senior / lead",
    UNKNOWN: "Unknown",
}

# ---------------------------------------------------------------------------------------
# Step 1: false positives
# ---------------------------------------------------------------------------------------
# Phrases that contain a seniority word but are NOT about seniority. They are replaced
# by a space before any level pattern runs, so the words inside them cannot match.
#
#   "Senior Care Aide"                 -> "  Aide"             (care for seniors, not a senior role)
#   "Lead Generation Specialist"       -> "  Specialist"       (sales job, not a team lead)
#   "Data Analyst - Student Services"  -> "Data Analyst -  "   (a department, not an intern)
#   "Principal's Office Assistant"     -> "  Assistant"        (a school, not a principal engineer)
_FALSE_POSITIVES = re.compile(
    r"""
    \b(?:
        seniors?\s+                       # "senior care", "seniors living", "senior home"...
          (?:care|living|home|centre|center|services?|residence|community|support)
      | (?:care|home|living)\s+(?:for|of)\s+seniors?   # "care for seniors", "home of seniors"
      | lead\s+(?:generation|gen|abatement|paint)      # "lead generation", "lead abatement" (the metal)
      | principal(?:'s)?\s+(?:office|secretary|assistant)            # school principal
      | student\s+(?:services|affairs|success|life|recruitment|records)  # university departments
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# ---------------------------------------------------------------------------------------
# Step 2: title patterns
# ---------------------------------------------------------------------------------------
# Checked in this order; the first match wins. Intern is checked before senior so that
# "Senior Analyst Intern" counts as an internship. Senior is checked before junior so that
# "Associate Director" counts as senior (it contains "associate", which is a junior cue).
# All patterns ignore case.
_TITLE_PATTERNS = [
    (
        "intern",
        r"""
        \b(?:
            intern(?:ship)?s?     # "Data Analyst Intern", "BI Internship", "Interns"
          | co-?op                # "Co-op Student", "Coop Data Analyst"
          | student               # "Summer Student - Analytics"
          | trainee               # "Graduate Trainee"
          | apprentice            # "Apprentice Electrician"
          | summer\s+analyst      # "Summer Analyst" (banking internships)
        )\b
        """,
    ),
    (
        "senior",
        r"""
        \b(?:
            senior | sr\.?        # "Senior Data Analyst", "Sr. Data Engineer", "Sr Data Engineer"
          | lead                  # "Lead Data Scientist", "Team Lead, BI"
          | principal             # "Principal Data Engineer"
          | head\s+of             # "Head of Analytics"
          | director | manager    # "Director of Data", "Analytics Manager"
          | architect             # "Data Architect"
          | chief | vp            # "Chief Data Officer", "VP Analytics"
          | vice\s+president      # "Vice President, Data"
        )\b
        # "Staff" only when it is the engineering rank: "Staff Software Engineer",
        # "Staff Data Scientist". "Staff Accountant" is usually entry level, so it is not matched.
        | \bstaff\s+(?:[\w-]+\s+)?(?:engineer|scientist|developer)\b
        # Roman numerals III / IV / V as a separate word: "Data Analyst III", "Engineer IV".
        | \b(?:iii|iv|v)\b
        # "Level 3" to "Level 5": "Analyst Level 4".
        | \blevel\s*[3-5]\b
        """,
    ),
    (
        "junior",
        r"""
        \b(?:
            junior | jr\.?        # "Junior Data Analyst", "Jr. Data Scientist"
          | entry[-\s]level       # "Entry-Level Analyst", "Entry Level Analyst"
          | entry                 # "Entry Business Analyst"
          | new\s+grad(?:uate)?   # "New Grad Software Engineer", "New Graduate Analyst"
          | graduate              # "Graduate Data Analyst"
          | associate             # "Associate Data Scientist"
          | early\s+career        # "Early Career Analyst"
          | beginner
        )\b
        # A final "I" or "1" (checked on the title with any " - Remote" suffix removed):
        # "Data Analyst I", "Analyst 1". It must be at the very end so the "I" in
        # "BI Developer" or "I.T. Support" does not count. A comma also ends it ("Data
        # Analyst I, Finance"), unless it is a thousands separator ("1,000").
        | \b(?:i|1)\s*(?:$|,(?!\d))
        | \blevel\s*1\b           # "Analyst Level 1"
        """,
    ),
    (
        "mid",
        r"""
        \b(?:
            intermediate          # "Intermediate Data Engineer"
          | mid[-\s]?level        # "Mid-Level Analyst", "Mid Level Analyst", "Midlevel Analyst"
          | mid                   # "Mid Data Analyst"
          | experienced           # "Experienced Data Analyst"
        )\b
        # A final "II" or "2", or one before a comma: "Data Analyst II", "Analyst II, Finance".
        | \b(?:ii|2)\s*(?:$|,(?!\d))
        | \blevel\s*2\b           # "Analyst Level 2"
        """,
    ),
]
_TITLE_RES = [
    (level, re.compile(pattern, re.IGNORECASE | re.VERBOSE)) for level, pattern in _TITLE_PATTERNS
]

# Splits a title at its first " - ", " – ", " | ", " (" or " / " so only the core title is
# left: "Data Analyst I - Remote" -> "Data Analyst I", "Analyst II (Contract)" -> "Analyst II".
# The "ends with I / II" rules above need this, otherwise "Remote" would be the last word.
_TITLE_SUFFIX_SPLIT = re.compile(r"\s+[-–|(/]\s*")

# ---------------------------------------------------------------------------------------
# Step 3: description patterns (used only when the title has no signal)
# ---------------------------------------------------------------------------------------
# Years of experience. Group 1 captures the MINIMUM number of years asked for.
#
#   "3+ years of experience with SQL"           -> 3
#   "2-4 years of relevant work experience"     -> 2  (range: the lower bound counts)
#   "2 to 4 years experience"                   -> 2
#   "Minimum of 5 years of hands-on experience" -> 5
#   "at least 7 yrs of professional experience" -> 7
#   "1.5 years of experience"                   -> 1  (the decimal part is ignored)
#   "5 years' experience"                       -> 5
#   "We have served clients for 25 years."      -> no match ("experience" must follow)
#   "Founded 10 years ago, we value experience" -> no match (more than 4 words in between,
#                                                  and the comma breaks the word chain)
_YEARS_RE = re.compile(
    r"""
    (?:minimum\s+(?:of\s+)? | at\s+least\s+)?   # optional "minimum (of)" / "at least"
    (?<!\d)(?<!\d\.)                            # not inside a number: skip the "5" of "1.5"
    (\d{1,2})(?:\.\d+)?                         # group 1: the (minimum) number of years
    \s*(?:\+|-|–|to)?\s*                        # optional "+", "-", "–" or "to" (ranges)
    (?:(\d{1,2})(?:\.\d+)?)?                    # group 2: optional upper bound of a range (unused)
    \s*\+?\s*                                   # optional "+" after a range: "3-5+ years"
    (?:years?|yrs?)\b                           # "year", "years", "yr", "yrs"
    (?:['’]s?)?                                 # optional possessive: "years'", "year's"
    (?:\s+of)?                                  # optional "of"
    (?:\s+[\w-]+){0,4}?                         # up to 4 words in between: "of relevant work",
                                                #   "of hands-on", "of professional"
    \s+experience                               # must end with the word "experience"
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Internship wording in the description.
#   "This is a 4-month co-op term"           -> intern
#   "Open to students currently enrolled..." -> intern
#   "Summer internship with our BI team"     -> intern
_DESCRIPTION_INTERN_RE = re.compile(
    r"""
    \b(?:
        internship
      | co-?op\s+(?:term|placement|position)   # "co-op term", "coop placement", "co-op position"
      | currently\s+enrolled                   # "must be currently enrolled in a degree"
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Entry-level wording in the description (only used when no years are found).
#   "This is an entry-level role"     -> junior
#   "New grads are welcome to apply"  -> junior
#   "No prior experience is required" -> junior
_DESCRIPTION_ENTRY_RE = re.compile(
    r"""
    \b(?:
        entry[-\s]level                                  # "entry-level", "entry level"
      | new\s+grad(?:uate)?s?                            # "new grad(s)", "new graduate(s)"
      | no\s+(?:prior\s+)?experience\s+(?:is\s+)?required  # "no (prior) experience (is) required"
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Numbers above this are not years of experience ("25 years in business" style noise).
_MAX_YEARS = 20


def level_from_years(years: int) -> str:
    """Map the minimum years of experience asked for to a level.

    >>> [level_from_years(y) for y in (0, 2, 3, 4, 5, 10)]
    ['junior', 'junior', 'mid', 'mid', 'senior', 'senior']
    """
    if years <= 2:
        return "junior"
    if years <= 4:
        return "mid"
    return "senior"


def _title_level(title: str) -> str | None:
    """Level from the title alone, or None when the title has no seniority signal.

    >>> _title_level("Data Analyst II (Contract)")
    'mid'
    >>> _title_level("Lead Generation Specialist") is None
    True
    """
    # Step 1: blank out false positives ("Senior Care Aide" -> "  Aide").
    cleaned = _FALSE_POSITIVES.sub(" ", title or "")
    # Keep only the core title: "Data Analyst I - Remote" -> "Data Analyst I".
    core = _TITLE_SUFFIX_SPLIT.split(cleaned.strip(), maxsplit=1)[0]
    for level, pattern in _TITLE_RES:
        # Every level is checked on the core title. Intern and senior words also count in
        # the suffix ("Data Analyst - Senior", "Analytics (Co-op)"); junior/mid do not, because
        # their "ends with I / II" rules only make sense on the core title.
        if pattern.search(core) or (level in ("intern", "senior") and pattern.search(cleaned)):
            return level
    return None


def _description_level(description: str) -> str | None:
    """Level from the description, or None when it has no signal.

    >>> _description_level("2-4 years of experience. Minimum of 6 years of SQL experience.")
    'junior'
    """
    text = _FALSE_POSITIVES.sub(" ", description or "")
    if _DESCRIPTION_INTERN_RE.search(text):
        return "intern"
    # Collect every "N years ... experience" mention and use the smallest N: postings often
    # list several requirements, and the lowest bar says who can actually apply.
    years = [
        int(match.group(1))
        for match in _YEARS_RE.finditer(text)
        if int(match.group(1)) <= _MAX_YEARS
    ]
    if years:
        return level_from_years(min(years))
    if _DESCRIPTION_ENTRY_RE.search(text):
        return "junior"
    return None


def classify_level(title: str | None, description: str | None = None) -> str:
    """Return one of "intern", "junior", "mid", "senior" or "unknown".

    The title decides first; the description is used only when the title has no signal.

    >>> classify_level("Senior Data Analyst", "1+ years of experience")  # title wins
    'senior'
    >>> classify_level("Data Analyst", "Minimum of 5 years of hands-on experience.")
    'senior'
    >>> classify_level("Power BI Developer")
    'unknown'
    """
    return _title_level(title or "") or _description_level(description or "") or UNKNOWN
