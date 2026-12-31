"""Match a posting's job title against a searched role."""

import re


def title_matches_role(title: str, role: str) -> bool:
    """True when every word of the role appears in the title, in any order.

    "Senior Data Analyst, Growth" and "Analyst, Data & Insights" both match
    "Data Analyst"; "Business Analyst" does not.
    """
    title_words = set(re.findall(r"[a-z0-9]+", title.lower()))
    role_words = re.findall(r"[a-z0-9]+", role.lower())
    return bool(role_words) and all(w in title_words for w in role_words)
