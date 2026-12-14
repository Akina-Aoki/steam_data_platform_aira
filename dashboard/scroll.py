"""Scroll the page to one element, for example to the game that was just clicked.

Streamlit has no scroll command, so this runs a few lines of JavaScript in a small hidden
frame. The frame looks for the element in the page around it by its id (the `anchor` of
st.title). Not checked inside Snowflake: if the frame is blocked there, nothing breaks, the
page just does not scroll.
"""

import streamlit.components.v1 as components


def script(anchor):
    """The JavaScript text. Two tries, because the page may still be growing at the first."""
    return (
        "<script>"
        "function go() {"
        f"  const el = window.parent.document.getElementById('{anchor}');"
        "  if (el) { el.scrollIntoView({behavior: 'smooth', block: 'start'}); }"
        "}"
        "setTimeout(go, 300); setTimeout(go, 1000);"
        "</script>"
    )


def to_anchor(anchor):
    components.html(script(anchor), height=0)
