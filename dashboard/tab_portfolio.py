"""The Portfolio tab (ticket A3)."""

import pandas as pd
import streamlit as st

import data
from charts import bar_chart
from fmt import review_columns
from theme import SPLITS


def split_table(part):
    return pd.DataFrame(
        {"Group": part["group_value"], "Games": part["game_count"], **review_columns(part)}
    )


def render(conn, load_id):
    st.caption(
        "Each split below sorts all games of the newest run into groups. "
        "The splits are never added together."
    )
    table = data.portfolio(conn, load_id)
    n_games = len(data.games(conn, load_id))

    for group_type, title, note in SPLITS:
        part = table[table["group_type"] == group_type]
        st.subheader(title)
        if part.empty:
            st.warning("No rows for this split in the newest run.")
            continue

        left, right = st.columns(2)
        left.altair_chart(bar_chart(part, "group_value", "game_count"))
        right.dataframe(split_table(part), hide_index=True)

        total = int(part["game_count"].sum())
        if total == n_games:
            st.caption(f"{total} games in this split. " + (note or ""))
        else:
            st.warning(f"This split has {total} games, but the run has {n_games}.")