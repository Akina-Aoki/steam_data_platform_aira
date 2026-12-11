"""Dashboard (A1 and A2): temporary check that every data function runs."""

import streamlit as st

import data

st.set_page_config(page_title="Steam games dashboard", layout="wide")
st.title("Steam games dashboard")

conn = st.connection("snowflake")

latest = data.latest_run(conn)
load_id = latest.iloc[0]["load_id"]
started = data.run_started(load_id)
st.caption(f"Newest run: {load_id}, started {started:%Y-%m-%d %H:%M} (Stockholm time)")

games = data.games(conn, load_id)
checks = {
    "portfolio": data.portfolio(conn, load_id),
    "genres": data.genres(conn, load_id),
    "games": games,
    "game_history (first game)": data.game_history(conn, games.iloc[0]["steam_appid"]),
}
for name, df in checks.items():
    st.write(f"{name}: {len(df)} rows, {len(df.columns)} columns")