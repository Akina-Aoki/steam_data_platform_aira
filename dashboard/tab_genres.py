"""The Genres tab (ticket A4)."""

import pandas as pd
import streamlit as st

import data
import header
from charts import bar_chart
from fmt import avg_text, review_columns


def genre_table(part):
    """Players sit next to the games they come from."""
    return pd.DataFrame(
        {
            "Genre": part["genre"],
            "Games": part["game_count"],
            "Coming soon": part["coming_soon_games"],
            **review_columns(part),
            "Games with player data": part["games_with_player_data"],
            "Average players": part["avg_player_count"].map(avg_text),
        }
    )


def render(conn, load_id):
    st.title("Genres")
    header.stale_warning(load_id)
    table = data.genres(conn, load_id)
    if table.empty:
        st.warning("No genre rows in the newest run.")
        return
    st.caption(
        "A game with several genres counts once in each of them, so the rows add up "
        "to more than the games. That is why there is no total. Genres with only 1 to "
        "3 games are noisy: look at the Games column first."
    )
    chart = bar_chart(
        table, "genre", "game_count", horizontal=True,
        tooltip=["genre", "game_count", "coming_soon_games"],
    )
    st.altair_chart(chart)
    st.dataframe(genre_table(table), hide_index=True)