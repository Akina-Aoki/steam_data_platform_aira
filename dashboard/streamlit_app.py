"""Steam games dashboard: the page setup, the connection and the tabs."""

import streamlit as st

import connection
import data
import fmt
import tab_game
import tab_games
import tab_genres
import tab_portfolio

st.set_page_config(page_title="Steam games dashboard", layout="wide")
st.title("Steam games dashboard")

conn = connection.Connection(st.connection("snowflake"))
load_id = data.latest_run(conn).iloc[0]["load_id"]
started = data.run_started(load_id)
age = fmt.age_text(data.run_age(load_id))
st.caption(f"Newest run: started {started:%Y-%m-%d %H:%M} (Stockholm time), {age} ago")
if data.is_stale(load_id):
    st.warning(
        f"The newest run is {age} old, more than {data.STALE_HOURS} hours. "
        "The PC that runs Dagster may be off, so these numbers are not current."
    )

# One entry per tab. A new tab is one line here and one module.
TABS = {"Portfolio": tab_portfolio, "Genres": tab_genres, "Games": tab_games,"Game": tab_game}
for tab, module in zip(st.tabs(list(TABS)), TABS.values()):
    with tab:
        module.render(conn, load_id)