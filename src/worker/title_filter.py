"""Decide whether a posting's job title belongs to a searched role.

Adzuna matches search terms anywhere in an ad, so a search for "Registered Nurse"
also returns ads for other jobs that only mention one. This filter keeps the ads
whose title names the role, or one of its other names (``title_aliases`` in
config/ingestion.yaml).
"""

from __future__ import annotations

import re
from typing import Iterable

# Words that are part of a role in Canada but a place in the United States:
# "AZ Driver" is an Ontario licence class, "Driver - Phoenix, AZ" is in Arizona.
_US_PLACE_WORDS = {"az"}


def _words(text: str) -> set[str]:
    """Lowercase words without a plural "s", so "Nurses" equals "Nurse"."""
    return {
        word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word
        for word in re.findall(r"[a-z0-9]+", text.lower())
    }


def title_fits_role(title: str, role: str, aliases: Iterable[str] = (), country: str = "") -> bool:
    """True when the title contains every word of the role, or of one of its aliases.

    Word order and plurals don't matter: "Registered Nurses, ICU" and "Nurse, Registered"
    both fit "Registered Nurse". "RN - Emergency" fits when "RN" is an alias.
    """
    title_words = _words(title)
    if country.strip().lower() == "us":
        title_words -= _US_PLACE_WORDS
    return any(words and words <= title_words for words in map(_words, (role, *aliases)))
