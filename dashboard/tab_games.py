"""The Games tab, the landing page (tickets B5 to B8).

Top to bottom, like SteamDB's charts page: title and filters, the total players (cards and
chart), the most played games, and one game under the table.
"""

import pandas as pd
import streamlit as st

import data
import game_page
import header
import scroll
from fmt import count_text, plain, price_text
from theme import (
    DESCRIPTION,
    HIGHEST_ALL,
    LAST_24H,
    NO_DATA,
    PAGE_ID,
    PAGE_TITLE,
    TRACKING_START,
)

# What the table can be ranked by: the label on the button and the column behind it.
RANK_BY = {
    "Players now": "players_now",
    LAST_24H: "high_24h",
    HIGHEST_ALL: "high_since",
}
GAME_ANCHOR = "selected-game"  # the id of the game title, the page scrolls to it


def ranking_table(summary, rank_by="players_now"):
    """Games ranked by the column `rank_by`, the highest first.

    A game with no count in that column is not ranked and not shown as 0. A real 0 is
    ranked (last). The numbers are shown as text, so a missing number says `no data`
    (a number column would show None). The order is set here, not by a click on a header.
    """
    ranked = summary.dropna(subset=[rank_by]).sort_values(
        [rank_by, "name"], ascending=[False, True]
    )

    def text(column):
        return ranked[column].map(count_text)

    columns = {
        "Rank": range(1, len(ranked) + 1),
        "Game": ranked["name"],
        "Players now": text("players_now"),
        LAST_24H: text("high_24h"),
        HIGHEST_ALL: text("high_since"),
    }
    columns["Counted at hour"] = text("now_hour")
    columns["Genres"] = ranked["genres_text"].fillna(NO_DATA)
    return pd.DataFrame(columns)


def value_options(summary, column):
    """Every value once, in alphabetical order. The column looks like 'Simulation, Strategy'."""
    texts = summary[column].dropna()
    return sorted({value.strip() for text in texts for value in text.split(",")})


def filter_values(summary, column, chosen):
    """Keep the games that have at least one chosen value in `column`. Each game stays one row.

    Nothing chosen keeps all games. A game with no value only shows when nothing is chosen.
    """
    if not chosen:
        return summary
    has_one = summary[column].fillna("").map(
        lambda text: any(value.strip() in chosen for value in text.split(","))
    )
    return summary[has_one]


def game_row(summary, games, appid):
    """One game: the player numbers from `summary` and the price and review numbers of the
    newest run (from `games`)."""
    mine = summary[summary["steam_appid"] == appid].iloc[0]
    detail = games[games["steam_appid"] == appid].iloc[0]
    columns = [
        "price_final", "is_free", "coming_soon", "pct_positive", "total_reviews",
        "pct_positive_recent", "recent_total",
    ]
    return pd.concat([mine, detail[columns]])


def render_total(history, shown, load_id):
    """Three cards and a chart: the players of all shown games added up inside each run."""
    st.subheader("Total players")
    total = data.total_history(history, shown["steam_appid"])
    game_page.render_players(data.player_summary(total, load_id).iloc[0])
    game_page.render_chart(total, 0, load_id, key="zoom_total")


def render_ranking(shown):
    """'Rank by' and the table of the most played games. Returns the table and the click."""
    st.subheader("Most played games")
    st.markdown("#### Rank by")
    choice = st.radio(
        "Rank by", list(RANK_BY), horizontal=True, label_visibility="collapsed", key="rank_by"
    )
    table = ranking_table(shown, RANK_BY[choice])
    note = "The highest of our hourly samples"
    event = st.dataframe(
        table,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key="ranking",
        column_config={
            LAST_24H: st.column_config.TextColumn(LAST_24H, help=note + "."),
            HIGHEST_ALL: st.column_config.TextColumn(
                HIGHEST_ALL,
                help=f"{note} since {TRACKING_START:%d %b}, when the tracking started. "
                "It is not Steam's all-time peak.",
            ),
        },
    )
    return table, event


def pick_game(shown, table, event):
    """The App ID of the game to show, or None.

    A click on a row wins, and then there is no drop-down. With no click, the drop-down
    "Open a game" is shown, and nothing is shown below until a game is chosen.
    """
    picked = event.selection.rows
    if picked and picked[0] < len(table):
        return int(shown.loc[table.index[picked[0]], "steam_appid"])
    names = dict(zip(shown["steam_appid"].astype(int), shown["name"]))
    st.subheader("Open a game")
    return st.selectbox(
        "Open a game",
        sorted(names, key=names.get),
        index=None,
        placeholder="Choose a game",
        format_func=names.get,
        label_visibility="collapsed",
    )


def render_game(conn, history, shown, appid, load_id):
    """One game in a box: name, players, reviews, About (with the price)."""
    row = game_row(shown, data.games(conn, load_id), appid)
    profile = data.game_profile(conn, appid)
    with st.container(key="game_box"):
        st.title(plain(row["name"]), anchor=GAME_ANCHOR)
        if bool(row["coming_soon"]):
            st.caption("Not released yet.")
        game_page.render_players_panel(row, history, appid, load_id, key="zoom_game")
        game_page.render_reviews(row)
        game_page.render_about(
            profile.iloc[0] if not profile.empty else None,
            row["genres_text"],
            appid,
            price_text(row["price_final"], row["is_free"]),
        )
    # Scroll to the game once, when it is a new pick (not again on every rerun).
    if st.session_state.get("scrolled_to") != appid:
        st.session_state["scrolled_to"] = appid
        scroll.to_anchor(GAME_ANCHOR)


def render(conn, load_id):
    # The hero: title, filters and the bullets. The CSS draws the moving scene behind it.
    with st.container(key="hero"):
        title, genre_box, category_box = st.columns([5, 2, 2], vertical_alignment="center")
        title.title(PAGE_TITLE, anchor=PAGE_ID)
        with st.container(key="description"):
            st.markdown("\n".join(f"- {sentence}" for sentence in DESCRIPTION))
    header.stale_warning(load_id)

    history = data.player_history(conn, TRACKING_START, load_id)
    if history.empty:
        st.warning(f"No runs since {TRACKING_START:%Y-%m-%d}.")
        return
    summary = data.with_categories(
        data.player_summary(history, load_id), data.game_categories(conn)
    )

    genres = genre_box.multiselect(
        "Genre",
        value_options(summary, "genres_text"),
        placeholder="Filter by genre",
        label_visibility="collapsed",
        key="filter_genre",
    )
    categories = category_box.multiselect(
        "Category",
        value_options(summary, "categories_text"),
        placeholder="Filter by category",
        label_visibility="collapsed",
        key="filter_category",
    )
    # Both filters together: a game must match both. Inside one filter, one match is enough.
    shown = filter_values(summary, "genres_text", genres)
    shown = filter_values(shown, "categories_text", categories)
    if shown.empty:
        st.info("No game matches these filters.")
        return

    render_total(history, shown, load_id)
    table, event = render_ranking(shown)
    appid = pick_game(shown, table, event)
    if appid is None:
        st.session_state["scrolled_to"] = None  # the next pick scrolls again
        return
    render_game(conn, history, shown, appid, load_id)
