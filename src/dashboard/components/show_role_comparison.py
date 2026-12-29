"""Show how one resume matches every tracked role."""

import pandas as pd
import streamlit as st


def role_comparison_table(rows):
    """Turn compare_roles rows into table rows a student can read."""
    table = []
    for row in rows:
        if row["match"] is None:
            match_text = "–"
        else:
            match_text = f"{row['match']:.0%}"
        table.append({
            "Role": row["role"],
            "Match": match_text,
            "Top missing skills": ", ".join(row["missing"]),
            "Note": row["note"],
        })
    return table


def render_role_comparison(rows):
    """Draw the comparison table with notes on what it means."""
    if not rows:
        st.info("No roles to compare yet.")
        return
    st.dataframe(pd.DataFrame(role_comparison_table(rows)), width="stretch", hide_index=True)
    st.caption(
        "Match is the share of each role's in-demand skills that your resume has. "
        "It is a different measure from Role fit. "
        "Based on all collected ads, not the country filter above."
    )
