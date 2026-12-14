"""The warning that shows on every tab when the newest run is too old."""

import streamlit as st

import data
import fmt


def stale_warning(load_id):
    """Nothing on a fresh page. A warning when the newest run is more than STALE_HOURS old."""
    if data.is_stale(load_id):
        age = fmt.age_text(data.run_age(load_id))
        st.warning(
            f"The newest run is {age} old, more than {data.STALE_HOURS} hours. "
            "The PC that runs Dagster may be off, so these numbers are not current."
        )
