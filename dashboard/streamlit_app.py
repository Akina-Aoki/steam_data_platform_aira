"""Dashboard skeleton (ticket A1): connect as STEAM_REPORTER and count one mart."""

import streamlit as st

st.set_page_config(page_title="Steam games dashboard", layout="wide")
st.title("Steam games dashboard")

# The only connection code. The login comes from .streamlit/secrets.toml.
conn = st.connection("snowflake")

role = conn.query("select current_role()", ttl=0).iloc[0, 0]
rows = conn.query("select count(*) from STEAM_DB.MARTS.MART_GAME_DETAIL", ttl=0).iloc[0, 0]

st.caption(f"Logged in with the role {role}")
st.metric("Rows in MART_GAME_DETAIL", f"{rows:,}")