"""A little CSS to make labels and buttons bigger. Nothing breaks if it is ignored.

The page is readable without it (headings carry the structure). It is only an extra, and
it is not checked inside Snowflake, which may remove style tags.
"""

import streamlit as st

CSS = """
<style>
/* "Rank by": bigger choices */
.st-key-rank_by label p { font-size: 1.3rem; font-weight: 600; }
/* The labels of the number cards */
[data-testid="stMetricLabel"] p { font-size: 1.15rem; font-weight: 600; }
/* The Steam store page and Website buttons: bigger, bold, clearly clickable */
[data-testid="stLinkButton"] a { font-size: 1.15rem; font-weight: 700; padding: 0.7rem 1rem; }
</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)
