"""The game section under the ranking (tickets B4, B8 and the polish of file 29).

One game at a time: players (bars and a line chart), reviews, and an About block.
"""

import pandas as pd
import streamlit as st

import data
from charts import line_chart, number_bars, sentiment_bar
from fmt import count_text, pct_text, plain, price_text
from theme import HIGHEST_ALL, LAST_24H, STORE_URL, TRACKING_START


def store_url(appid):
    return f"{STORE_URL}{int(appid)}"


def info_lines(profile, genres_text, appid):
    """Label and value of the About block, in order. A missing value says 'no data'."""
    return [
        ("App ID", str(int(appid))),
        ("Genres", plain(genres_text)),
        ("Categories", plain(profile.get("categories_text"))),
    ]


def render_about(profile, genres_text, appid):
    """The About block. `profile` is one row of mart_game_profile, or None if the game has none."""
    profile = {} if profile is None else profile
    st.subheader("About this game")
    left, right = st.columns([3, 2])
    left.write(plain(profile.get("short_description")))
    for label, value in info_lines(profile, genres_text, appid):
        right.markdown(f"#### {label}: {value}")
    right.link_button(
        "Steam store page",
        store_url(appid),
        icon=":material/open_in_new:",
        type="primary",
        use_container_width=True,
    )
    website = profile.get("website")
    if pd.notna(website):
        right.link_button(
            "Website", website, icon=":material/open_in_new:", use_container_width=True
        )


def player_cards(row):
    """Label, value and a hover text of the three cards. A missing count is 'no data'."""
    return [
        ("Players now", count_text(row["players_now"]), None),
        (LAST_24H, count_text(row["high_24h"]), "The highest of our hourly samples."),
        (
            HIGHEST_ALL,
            count_text(row["high_since"]),
            (
                f"The highest of our hourly samples since {TRACKING_START:%d %b}, "
                "when the tracking started. It is not Steam's all-time peak."
            ),
        ),
    ]


def render_players(row):
    """Three number cards (the total players at the top of the page)."""
    for column, (label, value, hover) in zip(st.columns(3), player_cards(row)):
        column.metric(label, value, help=hover)


def player_bars(row):
    """The rows of the game's player bars: (label, bar length, text). Missing is 'no data'."""
    rows = []
    for label, column in (
        ("Playing now", "players_now"),
        (LAST_24H, "high_24h"),
        (HIGHEST_ALL, "high_since"),
    ):
        value = row[column]
        rows.append((label, 0 if pd.isna(value) else float(value), count_text(value)))
    return rows


def render_players_panel(row, history, appid, load_id, key):
    """The players of one game: three bars to compare, then the line chart."""
    st.subheader("Players")
    st.altair_chart(number_bars(player_bars(row)))
    render_chart(history, appid, load_id, key)


def review_rows(row):
    """The review rows: (label, % positive, text with the count). The count sits next to the
    percent. A missing percent stays missing (no bar and 'no data'), never 0."""
    return [
        ("All time", row["pct_positive"], f"{count_text(row['total_reviews'])} reviews"),
        ("Last 30 days", row["pct_positive_recent"], f"{count_text(row['recent_total'])} reviews"),
    ]


def render_reviews(row):
    """Each period is one bar (positive and negative), the percent and the review count."""
    st.subheader("Reviews")
    for label, pct, count in review_rows(row):
        name, bar, numbers = st.columns([2, 5, 3], vertical_alignment="center")
        name.markdown(f"#### {label}")
        if pd.notna(pct):
            bar.altair_chart(sentiment_bar(pct))
        numbers.markdown(f"### {pct_text(pct)} positive")
        numbers.markdown(f"#### {count}")


def render_price(row):
    """The price, big. 'Free' or 'no price' when there is none."""
    st.markdown("#### Price")
    st.markdown(f"### {price_text(row['price_final'], row['is_free'])}")


ZOOM = {"48 h": 48, "7 days": 7 * 24, f"Since {TRACKING_START:%d %b}": None}


def zoom_window(df, load_id, hours):
    """The runs of the last `hours` hours before now. hours=None keeps all runs up to now."""
    seconds = data.run_seconds(df["load_id"])
    now = data.now_seconds(load_id)
    keep = seconds <= now
    if hours is not None:
        keep &= seconds > now - hours * 3600
    return df[keep]


def render_chart(history, appid, load_id, key):
    """The players of one game over time, with zoom buttons like SteamDB's.

    `key` is needed because the page has two of these charts (the total and one game).
    """
    mine = history[history["steam_appid"] == appid]
    choice = st.radio("Zoom", list(ZOOM), horizontal=True, key=key)
    window = zoom_window(mine, load_id, ZOOM[choice])
    if window["player_count"].notna().any():
        st.altair_chart(line_chart(data.add_run_time(window), "player_count", "Players"))
    else:
        st.info("No player count in this window.")
