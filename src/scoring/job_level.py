"""Classify a posting's seniority (intern / junior / mid / senior) from its title and text.

The title is trusted first because it is always complete, while Adzuna descriptions are
short excerpts. When the title says nothing, a "N+ years of experience" cue in the
description decides. Postings with no signal stay "unknown" rather than being guessed.
"""

import re

LEVELS = ("intern", "junior", "mid", "senior")
UNKNOWN = "unknown"
LEVEL_LABELS = {"intern": "Intern / co-op", "junior": "Junior / entry", "mid": "Mid-level",
                "senior": "Senior / lead", UNKNOWN: "Unknown"}

# Phrases where a seniority word is not about seniority ("senior care aide", "lead hand"...).
_FALSE_POSITIVES = re.compile(
    r"\b(?:senior(?:s)?\s+(?:care|living|home|centre|center|services?|residence|community|support)"
    r"|(?:care|home|living)\s+(?:for|of)\s+seniors?"
    r"|lead\s+(?:generation|gen|abatement|paint)"
    r"|principal(?:'s)?\s+(?:office|secretary|assistant)"
    r"|student\s+(?:services|affairs|success|life|recruitment|records))\b",
    re.IGNORECASE,
)

_TITLE_PATTERNS = [
    ("intern", r"\b(?:intern(?:ship)?s?|co-?op|student|trainee|apprentice|summer\s+analyst)\b"),
    ("senior", r"\b(?:senior|sr\.?|lead|principal|head\s+of|director|manager|architect"
               r"|chief|vp|vice\s+president)\b|\bstaff\s+(?:[\w-]+\s+)?(?:engineer|scientist|developer)\b|\b(?:iii|iv|v)\b|\blevel\s*[3-5]\b"),
    ("junior", r"\b(?:junior|jr\.?|entry[-\s]level|entry|new\s+grad(?:uate)?|graduate|associate"
               r"|early\s+career|beginner)\b|\b(?:i|1)\s*$|\blevel\s*1\b"),
    ("mid", r"\b(?:intermediate|mid[-\s]?level|mid|experienced)\b|\b(?:ii|2)\s*$|\blevel\s*2\b"),
]
_TITLE_RES = [(level, re.compile(pattern, re.IGNORECASE)) for level, pattern in _TITLE_PATTERNS]

# "3+ years", "2-4 years", "minimum of 5 years", "at least 7 yrs" ... of experience.
_YEARS_RE = re.compile(
    r"(?:minimum\s+(?:of\s+)?|at\s+least\s+)?(\d{1,2})\s*(?:\+|-|–|to)?\s*(\d{1,2})?\s*\+?\s*"
    r"(?:years?|yrs?)\b(?:\s+of)?(?:\s+[\w-]+){0,4}?\s+experience",
    re.IGNORECASE,
)
_DESCRIPTION_INTERN_RE = re.compile(
    r"\b(?:internship|co-?op\s+(?:term|placement|position)|currently\s+enrolled)\b", re.IGNORECASE)
_DESCRIPTION_ENTRY_RE = re.compile(
    r"\b(?:entry[-\s]level|new\s+grad(?:uate)?s?|no\s+(?:prior\s+)?experience\s+(?:is\s+)?required)\b",
    re.IGNORECASE)


def level_from_years(years: int) -> str:
    """Map the minimum years of experience asked for to a level."""
    if years <= 2:
        return "junior"
    if years <= 4:
        return "mid"
    return "senior"


def _title_level(title: str) -> str | None:
    cleaned = _FALSE_POSITIVES.sub(" ", title or "")
    # Drop a trailing qualifier such as " - Remote" or " (Contract)" so "Analyst I - Remote" ends in "I".
    core = re.split(r"\s+[-–|(/]\s*", cleaned.strip(), maxsplit=1)[0]
    for level, pattern in _TITLE_RES:
        if pattern.search(core) or (level in ("intern", "senior") and pattern.search(cleaned)):
            return level
    return None


def _description_level(description: str) -> str | None:
    text = _FALSE_POSITIVES.sub(" ", description or "")
    if _DESCRIPTION_INTERN_RE.search(text):
        return "intern"
    years = [int(match.group(1)) for match in _YEARS_RE.finditer(text) if int(match.group(1)) <= 20]
    if years:
        return level_from_years(min(years))
    if _DESCRIPTION_ENTRY_RE.search(text):
        return "junior"
    return None


def classify_level(title: str | None, description: str | None = None) -> str:
    """Return one of "intern", "junior", "mid", "senior" or "unknown"."""
    return _title_level(title or "") or _description_level(description or "") or UNKNOWN
