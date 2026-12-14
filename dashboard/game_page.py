"""The game section under the ranking (tickets B4 and B8). One game at a time."""

import pandas as pd
import streamlit as st

import data
from charts import line_chart
from fmt import (
    change_caption,
    change_text,
    count_text,
    discount_text,
    hour_text,
    pct_text,
    plain,
    price_text,
)
from theme import HIGHEST_ALL, STORE_URL, TRACKING_START


def store_url(appid):
    return f"{STORE_URL}{int(appid)}"


def info_lines(profile, genres_text, appid, load_id):
    """Label and value of the info card, in order. A missing value says 'no data'."""
    started = data.run_started(load_id)
    return [
        ("App ID", str(int(appid))),
        ("Genres", plain(genres_text)),
        ("Categories", plain(profile.get("categories_text"))),
        ("Last record update", f"{started:%Y-%m-%d %H:%M} (Stockholm time)"),
    ]


def render_info(profile, genres_text, appid, load_id):
    """The info card. `profile` is one row of mart_game_profile, or None if the game has none."""
    profile = {} if profile is None else profile
    left, right = st.columns([2, 1])
    left.write(plain(profile.get("short_description")))
    for label, value in info_lines(profile, genres_text, appid, load_id):
        right.markdown(f"**{label}:** {value}")
    right.link_button("Steam store page", store_url(appid))
    website = profile.get("website")
    if pd.notna(website):
        right.link_button("Website", website)


def player_cards(row):
    """Label, value and a short caption of the three cards. A missing count is 'no data'."""
    return [
        (
            "Players now",
            count_text(row["players_now"]),
            hour_text(row["now_hour"], row["players_now"]),
        ),
        ("Highest, last 24 h", count_text(row["high_24h"]), "highest of our hourly samples"),
        (
            HIGHEST_ALL,
            count_text(row["high_since"]),
            f"since {TRACKING_START:%d %b}, not Steam's all-time peak",
        ),
    ]


def render_players(row):
    """The three number cards, like the header of SteamDB's charts page."""
    for column, (label, value, caption) in zip(st.columns(3), player_cards(row)):
        column.metric(label, value)
        column.caption(caption)


def review_cards(row):
    """Label, value, change under the value (or None) and caption of the three review cards.

    A missing value is 'no data', never 0. A percent always has its review count next to it.
    """
    pct_change = row["pct_positive_change"]
    return [
        (
            "Price now",
            price_text(row["price_final"], row["is_free"]),
            None,
            (
                f"Regular price {price_text(row['price_initial'], row['is_free'])}, "
                f"discount {discount_text(row['discount_percent'])}"
            ),
        ),
        (
            "Positive reviews, all time",
            pct_text(row["pct_positive"]),
            change_text(pct_change, 1, " points"),
            f"of {count_text(row['total_reviews'])} reviews" + change_caption(pct_change, 1),
        ),
        (
            "Positive reviews, last 30 days",
            pct_text(row["pct_positive_recent"]),
            None,
            f"of {count_text(row['recent_total'])} reviews",
        ),
    ]


def render_reviews(row):
    """The price and review cards, right under the info card."""
    if bool(row["coming_soon"]):
        st.caption("Not released yet.")
    for column, (label, value, change, caption) in zip(st.columns(3), review_cards(row)):
        column.metric(label, value, delta=change, delta_color="off")
        column.caption(caption)
    st.caption("A change compares with the previous run, often one hour back, so 0 is common.")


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
    st.caption("Players are counted once an hour. The line breaks where an hour is missing.")