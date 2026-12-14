"""The Games tab: the games ranked by players, like SteamDB's most played."""

import pandas as pd
import streamlit as st

import data
import story
from theme import NO_DATA, TRACKING_START


def ranking_table(summary):
    """Games ranked by players now. A game with no count is not ranked and not shown as 0.

    A real 0 is ranked (last). The numbers stay numbers, so a click on a header sorts them.
    """
    ranked = summary.dropna(subset=["players_now"]).sort_values(
        ["players_now", "name"], ascending=[False, True]
    )
    return pd.DataFrame(
        {
            "Rank": range(1, len(ranked) + 1),
            "Game": ranked["name"],
            "Players now": ranked["players_now"].astype(int),
            "Highest, last 24 h": ranked["high_24h"].astype(int),
            f"Highest since {TRACKING_START:%d %b}": ranked["high_since"].astype(int),
            "Counted at hour": ranked["now_hour"].astype(int),
            "Genres": ranked["genres_text"].fillna(NO_DATA),
        }
    )


def render(conn, load_id):
    history = data.player_history(conn, TRACKING_START)
    if history.empty:
        st.warning(f"No runs since {TRACKING_START:%Y-%m-%d}.")
        return
    summary = data.player_summary(history, load_id)
    table = ranking_table(summary)

    st.subheader(story.most_played_headline(summary))
    st.dataframe(table, hide_index=True)

    no_count = len(summary) - len(table)
    if no_count:
        st.caption(f"{no_count} games have no player count in the newest run and are not ranked.")
    st.caption(
        "Players are counted once an hour. 'Highest' is the highest of our hourly samples, "
        "not Steam's real peak, which can fall between two runs."
    )
    st.caption(
        f"Based on {history['load_id'].nunique()} runs since {TRACKING_START:%Y-%m-%d}. "
        "Before that the runs were too far apart."
    )