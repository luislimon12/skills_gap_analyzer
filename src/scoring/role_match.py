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
