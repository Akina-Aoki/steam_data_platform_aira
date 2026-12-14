"""The Games tab (ticket B3): the games ranked by players, like SteamDB's most played."""

import pandas as pd
import streamlit as st

import data
import game_page
import story
from fmt import count_text
from theme import NO_DATA, TRACKING_START

# What the table can be ranked by: the label on the button and the column behind it.
SINCE = f"Highest since {TRACKING_START:%d %b}"
RANK_BY = {
    "Players now": "players_now",
    "Highest, last 24 h": "high_24h",
    SINCE: "high_since",
    "Highest on one day": "high_window",
    "Highest in chosen hours": "high_window",
}
WINDOW_TEXT = {"high_24h": "in the last 24 hours", "high_since": f"since {TRACKING_START:%d %b}"}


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
        SINCE: text("high_since"),
    }
    if "high_window" in ranked.columns:
        columns["Highest in window"] = text("high_window")
    columns["Counted at hour"] = text("now_hour")
    columns["Genres"] = ranked["genres_text"].fillna(NO_DATA)
    return pd.DataFrame(columns)


def genre_options(summary):
    """Every genre once, in alphabetical order. genres_text looks like 'Simulation, Strategy'."""
    texts = summary["genres_text"].dropna()
    return sorted({genre.strip() for text in texts for genre in text.split(",")})


def filter_genres(summary, chosen):
    """Keep the games that have at least one chosen genre. Each game stays one row.

    Nothing chosen keeps all games. A game with no genre only shows when nothing is chosen.
    """
    if not chosen:
        return summary
    has_one = summary["genres_text"].fillna("").map(
        lambda text: any(genre.strip() in chosen for genre in text.split(","))
    )
    return summary[has_one]


def game_row(summary, games, appid):
    """One game: the player numbers from `summary` and the review numbers of the newest run."""
    mine = summary[summary["steam_appid"] == appid].iloc[0]
    detail = games[games["steam_appid"] == appid].iloc[0]
    reviews = ["pct_positive", "total_reviews", "pct_positive_recent", "recent_total"]
    return pd.concat([mine, detail[reviews]])


def render(conn, load_id):
    history = data.player_history(conn, TRACKING_START, load_id)
    if history.empty:
        st.warning(f"No runs since {TRACKING_START:%Y-%m-%d}.")
        return
    summary = data.player_summary(history, load_id)

    choice = st.radio("Rank by", list(RANK_BY), horizontal=True)
    rank_by = RANK_BY[choice]
    window = WINDOW_TEXT.get(rank_by)
    if choice == "Highest on one day":
        days = sorted({str(day) for day in history["snapshot_date"]}, reverse=True)
        day = st.selectbox("Day (Stockholm time)", days)
        high = data.window_high(history, load_id, day=day)
        summary = summary.assign(high_window=summary["steam_appid"].map(high))
        window = f"on {day}"
    elif choice == "Highest in chosen hours":
        first, last = st.slider("Hours of the day (Stockholm time)", 0, 23, (18, 23))
        high = data.window_high(history, load_id, hours=(first, last))
        summary = summary.assign(high_window=summary["steam_appid"].map(high))
        window = f"between hour {first} and {last}"

    chosen = st.multiselect("Genre", genre_options(summary), placeholder="All genres")
    shown = filter_genres(summary, chosen)
    table = ranking_table(shown, rank_by)

    if rank_by == "players_now":
        st.subheader(story.most_played_headline(shown))
    else:
        st.subheader(story.highest_headline(shown, rank_by, window))
    event = st.dataframe(
        table, hide_index=True, on_select="rerun", selection_mode="single-row", key="ranking"
    )

    no_count = len(shown) - len(table)
    if no_count:
        st.caption(f"{no_count} games have no player count for this ranking and are not ranked.")
    if chosen:
        st.caption(
            f"Only games with {' or '.join(chosen)}. A game with several genres shows once, "
            "and the genres overlap, so the share in the headline is of these games only."
        )
    st.caption(
        "Players are counted once an hour. 'Highest' is the highest of our hourly samples, "
        "not Steam's real peak, which can fall between two runs."
    )
    st.caption(
        f"Based on {history['load_id'].nunique()} runs since {TRACKING_START:%Y-%m-%d}. "
        "Before that the runs were too far apart."
    )

    # The game page starts here. A click on a row wins, otherwise the search box is used.
    names = dict(zip(summary["steam_appid"].astype(int), summary["name"]))
    by_name = sorted(names, key=names.get)
    picked = event.selection.rows
    if picked and picked[0] < len(table):
        appid = int(shown.loc[table.index[picked[0]], "steam_appid"])
    else:
        top = int(shown.loc[table.index[0], "steam_appid"]) if len(table) else by_name[0]
        appid = st.selectbox(
            "Open a game (or click a row in the table)",
            by_name,
            index=by_name.index(top),
            format_func=names.get,
        )
    st.divider()
    row = game_row(summary, data.games(conn, load_id), appid)
    st.subheader(story.game_headline(row))

    profile = data.game_profile(conn, appid)
    game_page.render_info(
        profile.iloc[0] if not profile.empty else None, row["genres_text"], appid, load_id
    )

    game_page.render_players(row)
    game_page.render_chart(history, appid, load_id)