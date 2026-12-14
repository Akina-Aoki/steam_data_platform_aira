"""The line under a title that says how fresh the data is (used by every tab)."""

import streamlit as st

import data
import fmt


def freshness(load_id):
    """When the newest run started, and a warning when it is too old."""
    started = data.run_started(load_id)
    age = fmt.age_text(data.run_age(load_id))
    st.caption(f"Last updated {started:%Y-%m-%d %H:%M} (Stockholm time), {age} ago")
    if data.is_stale(load_id):
        st.warning(
            f"The newest run is {age} old, more than {data.STALE_HOURS} hours. "
            "The PC that runs Dagster may be off, so these numbers are not current."
        )
