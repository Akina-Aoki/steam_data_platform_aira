"""Paradox Performance: the page setup, the connection and the tabs."""

import streamlit as st

import connection
import data
import style
import tab_games
import tab_genres
from theme import PAGE_TITLE

st.set_page_config(page_title=PAGE_TITLE, layout="wide")
style.apply()

conn = connection.Connection(st.connection("snowflake"))
load_id = data.latest_run(conn).iloc[0]["load_id"]

# One entry per tab. A new tab is one line here and one module.
TABS = {"Games": tab_games, "Genres": tab_genres}
for tab, module in zip(st.tabs(list(TABS)), TABS.values()):
    with tab:
        module.render(conn, load_id)
