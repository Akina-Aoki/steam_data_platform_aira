"""The Games tab, the landing page (tickets B5 to B8).

Top to bottom, like SteamDB's charts page: title, the genre cards (they filter the whole
page), the total players (cards and chart), the most played games, and one game under the table.
"""

import pandas as pd
import streamlit as st

import data
import game_page
import genre_cards
import header
import scroll
from fmt import count_text, plain, price_text
from theme import (
    COVER,
    DESCRIPTION,
    GAME_COLUMNS,
    HIGHEST_ALL,
    IMAGE_ROW_HEIGHT,
    LAST_24H,
    NO_DATA,
    NO_PICTURE,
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

    If `summary` has the picture links (data.with_images), the small capsule picture of the
    game comes right after the rank. A game with no link gets a transparent picture, so the
    cell looks empty (a missing link would show the text "None").
    """
    ranked = summary.dropna(subset=[rank_by]).sort_values(
        [rank_by, "name"], ascending=[False, True]
    )

    def text(column):
        return ranked[column].map(count_text)

    columns = {"Rank": range(1, len(ranked) + 1)}
    if "capsule_image_url" in ranked.columns:
        columns[COVER] = ranked["capsule_image_url"].map(lambda link: link or NO_PICTURE)
    columns.update(
        {
            "Game": ranked["name"],
            "Players now": text("players_now"),
            LAST_24H: text("high_24h"),
            HIGHEST_ALL: text("high_since"),
        }
    )
    columns["Counted at hour"] = text("now_hour")
    columns["Genres"] = ranked["genres_text"].fillna(NO_DATA)
    return pd.DataFrame(columns)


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


def genre_title(base, genre):
    """A heading that says which games it is about: 'all games' or the picked genre."""
    if genre is None:
        return f"{base} · all games"
    return f"{base} · {plain(genre)} genre"


def total_title(genre):
    return genre_title("Total players", genre)


def ranking_title(genre):
    return genre_title("Most played games", genre)


def open_title(genre):
    return genre_title("Open a game", genre)


def render_total(history, shown, load_id, genre=None):
    """The period buttons, three cards and a chart for the same period.

    The players of all shown games are added up inside each run (never across runs). The
    cards and the chart use the one period that was picked above them. `genre` is the picked
    genre card (None is all games); it only changes the heading.
    """
    st.subheader(total_title(genre))
    total = data.total_history(history, shown["steam_appid"])
    period = game_page.pick_period("zoom_total")
    window = game_page.zoom_window(total, load_id, game_page.ZOOM[period])
    game_page.render_players(data.period_summary(total, window, load_id), period)
    game_page.draw_chart(window)


def render_ranking(shown, genre=None):
    """'Rank by' and the table of the most played games. Returns the table and the click.

    `genre` is the picked genre card (None is all games); it only changes the heading.
    """
    st.subheader(ranking_title(genre))
    st.markdown("#### Rank by")
    choice = st.radio(
        "Rank by", list(RANK_BY), horizontal=True, label_visibility="collapsed", key="rank_by"
    )
    table = ranking_table(shown, RANK_BY[choice])
    note = "The highest of our hourly samples"
    column_config = {
        LAST_24H: st.column_config.TextColumn(LAST_24H, help=note + "."),
        HIGHEST_ALL: st.column_config.TextColumn(
            HIGHEST_ALL,
            help=f"{note} since {TRACKING_START:%d %b}, when the tracking started. "
            "It is not Steam's all-time peak.",
        ),
    }
    if COVER in table.columns:
        column_config[COVER] = st.column_config.ImageColumn(COVER, width="medium")
    settings = {
        "hide_index": True,
        "on_select": "rerun",
        "selection_mode": "single-row",
        "key": "ranking",
        "column_config": column_config,
    }
    try:
        # A taller row, so the picture can be seen (it works in Streamlit 1.66 and, in the
        # Snowflake check of A11, in 1.52.2).
        event = st.dataframe(table, row_height=IMAGE_ROW_HEIGHT, **settings)
    except TypeError:  # a Streamlit without row_height: the table still works, only smaller
        event = st.dataframe(table, **settings)
    return table, event


def pick_game(shown, table, event, genre=None):
    """The App ID of the game to show, or None.

    A click on a row wins, and then there is no drop-down. With no click, the drop-down
    "Open a game" is shown, and nothing is shown below until a game is chosen. `genre` is the
    picked genre card (None is all games); it only changes the heading, because the
    drop-down lists the same games as the table.
    """
    picked = event.selection.rows
    if picked and picked[0] < len(table):
        return int(shown.loc[table.index[picked[0]], "steam_appid"])
    names = dict(zip(shown["steam_appid"].astype(int), shown["name"]))
    st.subheader(open_title(genre))
    return st.selectbox(
        "Open a game",
        sorted(names, key=names.get),
        index=None,
        placeholder="Choose a game",
        format_func=names.get,
        label_visibility="collapsed",
    )


def render_game(conn, history, shown, appid, load_id):
    """One game in a box: name, then the picture with About (the price too) beside it, then
    players and reviews."""
    row = game_row(shown, data.games(conn, load_id), appid)
    profile = data.game_profile(conn, appid)

    def about():
        game_page.render_about(
            profile.iloc[0] if not profile.empty else None,
            row["genres_text"],
            appid,
            price_text(row["price_final"], row["is_free"]),
        )

    with st.container(key="game_box"):
        st.title(plain(row["name"]), anchor=GAME_ANCHOR)
        if bool(row["coming_soon"]):
            st.caption("Not released yet.")
        # The picture link is already in the row (it came with the table, no second query).
        link = row.get("header_image_url")
        if game_page.picture_html(link, row["name"]):
            # The picture on the left (60%) and About on the right (40%), side by side.
            picture_column, about_column = st.columns(GAME_COLUMNS, gap="medium")
            with picture_column:
                game_page.render_picture(link, row["name"])
            with about_column:
                about()
        else:
            about()  # a game with no picture: About alone, with no empty column beside it
        game_page.render_players_panel(row, history, appid, load_id, key="zoom_game")
        game_page.render_reviews(row)
    # Scroll to the game once, when it is a new pick (not again on every rerun).
    if st.session_state.get("scrolled_to") != appid:
        st.session_state["scrolled_to"] = appid
        scroll.to_anchor(GAME_ANCHOR)


def render(conn, load_id):
    # The hero: title and the bullets. The CSS draws the moving scene behind it.
    with st.container(key="hero"):
        st.title(PAGE_TITLE, anchor=PAGE_ID)
        with st.container(key="description"):
            st.markdown("\n".join(f"- {sentence}" for sentence in DESCRIPTION))
    header.stale_warning(load_id)

    history = data.player_history(conn, TRACKING_START, load_id)
    if history.empty:
        st.warning(f"No runs since {TRACKING_START:%Y-%m-%d}.")
        return
    # One row per game, with the picture links added (the same rows, the same order).
    summary = data.with_images(data.player_summary(history, load_id), data.game_images(conn))

    # The picked genre card is the one filter of the page (None is all games).
    genre = genre_cards.render(conn, load_id, len(data.games(conn, load_id)))
    shown = summary if genre is None else filter_values(summary, "genres_text", [genre])
    if shown.empty:
        st.info("No game matches this genre.")
        return

    render_total(history, shown, load_id, genre)
    table, event = render_ranking(shown, genre)
    appid = pick_game(shown, table, event, genre)
    if appid is None:
        st.session_state["scrolled_to"] = None  # the next pick scrolls again
        return
    render_game(conn, history, shown, appid, load_id)
