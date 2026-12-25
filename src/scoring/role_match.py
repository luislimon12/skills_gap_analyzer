def match_score(wanted, resume_skills):
    """Share of a role's skill weight that the resume covers, from 0 to 1."""
    total = sum(wanted.values())
    if total == 0:
        return 0.0
    have = 0.0
    for skill, weight in wanted.items():
        if skill in resume_skills:
            have += weight
    return have / total


def top_missing(wanted, resume_skills, n=3):
    """The n heaviest skills the role wants that the resume lacks."""
    missing = [s for s in wanted if s not in resume_skills]
    missing.sort(key=lambda s: wanted[s], reverse=True)
    return missing[:n]
