"""The Genres tab (tickets A4, G6, G7 and onward, see scratch/docs/30).

The page answers three questions, each in its own box: how big is each genre, do players
like them, are they played. Small genres (few games) are drawn lighter and are never named
in a sentence. A "Sort by" choice orders the genres, and small genres always come last.
"""

import pandas as pd
import streamlit as st

import data
import header
from charts import game_count_bars
from fmt import avg_text, games_text, review_columns, size_line
from theme import SMALL_GENRE_GAMES

# "Sort by": the choice and the column it sorts. These are genres, not games.
SORT_BY = {"Games": "game_count", "% positive": "pct_positive", "Players now": "players_total"}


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


def is_small(part):
    """True for a genre with fewer games than the threshold."""
    return part["game_count"] < SMALL_GENRE_GAMES


def sort_genres(part, sort_by):
    """The genres in the order of the page: the biggest value of the `sort_by` column first.

    Small genres always come last, so a genre with 2 games and 100% positive never comes
    first. A missing value comes last of its group. Ties are sorted by name.
    """
    column = SORT_BY[sort_by]
    ordered = part.assign(small=is_small(part)).sort_values(
        ["small", column, "genre"], ascending=[True, False, True], na_position="last"
    )
    return ordered.drop(columns="small").reset_index(drop=True)


def size_rows(part):
    """One row for each bar of the size box, in the order of `part`."""
    small = is_small(part)
    rows = []
    for row, few in zip(part.itertuples(), small):
        soon = int(row.coming_soon_games)
        text = games_text(row.game_count)
        if soon:
            text += f" ({soon} coming soon)"
        if few:
            text += " · few games"
        rows.append(
            (
                str(row.genre),
                float(row.game_count - soon),
                float(soon),
                "few" if few else "normal",
                text,
            )
        )
    return rows


def render_size(part):
    with st.container(key="genre_box_size"):
        st.subheader("How big is each genre?")
        st.altair_chart(game_count_bars(size_rows(part)))
        with st.container(key="genre_line_size"):
            st.write(size_line(part, SMALL_GENRE_GAMES))
        st.caption(
            "A game with several genres counts once in each of them, so the bars add up "
            "to more than the games. That is why there is no total. The pink part of a "
            "bar is games that are not out yet. A lighter bar is a genre with few games, "
            "which is noisy: look at the game count first."
        )


def render(conn, load_id):
    st.title("Genres")
    header.stale_warning(load_id)
    table = data.genres(conn, load_id)
    if table.empty:
        st.warning("No genre rows in the newest run.")
        return
    st.markdown("#### Sort by")
    choice = st.radio(
        "Sort by", list(SORT_BY), horizontal=True, label_visibility="collapsed", key="genre_sort"
    )
    ordered = sort_genres(table, choice)
    render_size(ordered)
    st.subheader("All genres in numbers")
    # Tall enough for every genre (35 px a row and the header), so the table does not scroll.
    # A number works in old and new Streamlit, height="content" does not in every version.
    st.dataframe(genre_table(ordered), hide_index=True, height=(len(table) + 1) * 35 + 3)
