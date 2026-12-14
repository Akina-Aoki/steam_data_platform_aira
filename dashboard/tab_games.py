"""The Games tab, the landing page (tickets B5 to B8).

Top to bottom, like SteamDB's charts page: title and filters, the total players (cards and
chart), the most played games, and one game under the table.
"""

import pandas as pd
import streamlit as st

import data
import game_page
import header
import story
from fmt import count_text
from theme import DESCRIPTION, HIGHEST_ALL, NO_DATA, PAGE_TITLE, TRACKING_START

# What the table can be ranked by: the label on the button and the column behind it.
RANK_BY = {
    "Players now": "players_now",
    "Highest, last 24 h": "high_24h",
    HIGHEST_ALL: "high_since",
    "Highest in chosen hours": "high_window",
}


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
        "Highest, last 24 h": text("high_24h"),
        HIGHEST_ALL: text("high_since"),
    }
    if "high_window" in ranked.columns:
        columns["Highest in window"] = text("high_window")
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
        "price_initial", "price_final", "discount_percent", "is_free", "coming_soon",
        "pct_positive", "pct_positive_change", "total_reviews",
        "pct_positive_recent", "recent_total",
    ]
    return pd.concat([mine, detail[columns]])


def render_total(history, shown, all_games, load_id):
    """Three cards and a chart: the players of all shown games added up inside each run."""
    st.subheader("Total players")
    total = data.total_history(history, shown["steam_appid"])
    game_page.render_players(data.player_summary(total, load_id).iloc[0])
    counted = int(shown["players_now"].notna().sum())
    note = f"Added up over {counted} games with a player count in the newest run"
    if len(shown) < all_games:
        note += f", {len(shown)} of {all_games} games shown"
    st.caption(note + ".")
    game_page.render_chart(total, 0, load_id, key="zoom_total")


def render_ranking(history, shown, load_id):
    """'Rank by', the table of the most played games. Returns the table, the games and the click."""
    st.subheader("Most played games")
    choice = st.radio("Rank by", list(RANK_BY), horizontal=True, key="rank_by")
    rank_by = RANK_BY[choice]
    if rank_by == "high_window":
        first, last = st.slider("Hours of the day (Stockholm time)", 0, 23, (18, 23), key="hours")
        high = data.window_high(history, load_id, hours=(first, last))
        shown = shown.assign(high_window=shown["steam_appid"].map(high))

    table = ranking_table(shown, rank_by)
    event = st.dataframe(
        table, hide_index=True, on_select="rerun", selection_mode="single-row", key="ranking"
    )
    no_count = len(shown) - len(table)
    if no_count:
        st.caption(f"{no_count} games have no player count for this ranking and are not ranked.")
    st.caption(
        "Players are counted once an hour. 'Highest' is the highest of our hourly samples, "
        f"not Steam's real peak. '{HIGHEST_ALL}' counts from {TRACKING_START:%d %b}, "
        "when the hourly tracking started."
    )
    return table, shown, event


def pick_game(shown, table, event):
    """The App ID of the game to show: a click on a row wins, otherwise the search box."""
    names = dict(zip(shown["steam_appid"].astype(int), shown["name"]))
    by_name = sorted(names, key=names.get)
    picked = event.selection.rows
    if picked and picked[0] < len(table):
        return int(shown.loc[table.index[picked[0]], "steam_appid"])
    top = int(shown.loc[table.index[0], "steam_appid"]) if len(table) else by_name[0]
    return st.selectbox(
        "Open a game (or click a row in the table)",
        by_name,
        index=by_name.index(top),
        format_func=names.get,
    )


def render_game(conn, history, shown, appid, load_id):
    """One game: headline, info card, review cards, player cards and the players chart."""
    st.divider()
    row = game_row(shown, data.games(conn, load_id), appid)
    st.subheader(story.game_headline(row))
    profile = data.game_profile(conn, appid)
    game_page.render_info(
        profile.iloc[0] if not profile.empty else None, row["genres_text"], appid, load_id
    )
    game_page.render_reviews(row)
    game_page.render_players(row)
    game_page.render_chart(history, appid, load_id, key="zoom_game")


def render(conn, load_id):
    title, genre_box, category_box = st.columns([3, 2, 2], vertical_alignment="center")
    title.title(PAGE_TITLE)
    st.write(DESCRIPTION)
    header.freshness(load_id)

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

    render_total(history, shown, len(summary), load_id)
    table, ranked, event = render_ranking(history, shown, load_id)
    render_game(conn, history, shown, pick_game(ranked, table, event), load_id)
