from src.scoring.demand_scorer import demand_profile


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


def get_match(row):
    """Used for sorting: the match score of one row."""
    return row["match"]


def compare_roles(ads_by_role, resume_skills, min_ads=5):
    """Score one resume against every role, best match first."""
    rows = []
    for role, ads in ads_by_role.items():
        if len(ads) < min_ads:
            rows.append({"role": role, "match": None, "missing": [], "note": "not enough job ads yet"})
            continue
        wanted = {row["skill"]: row["weighted_demand"] for row in demand_profile(ads)}
        if not wanted:
            rows.append({"role": role, "match": None, "missing": [], "note": "no known skills found in the ads"})
            continue
        rows.append({
            "role": role,
            "match": match_score(wanted, resume_skills),
            "missing": top_missing(wanted, resume_skills),
            "note": "",
        })

    scored = []
    not_scored = []
    for row in rows:
        if row["match"] is None:
            not_scored.append(row)
        else:
            scored.append(row)

    scored.sort(key=get_match, reverse=True)
    return scored + not_scored
