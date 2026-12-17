"""The game section under the ranking (tickets B4, B8 and the polish of file 29).

One game at a time: players (bars and a line chart), reviews, and an About block.
"""

import html

import pandas as pd
import streamlit as st

import data
from charts import has_gap, line_chart, number_bars, sentiment_bar
from fmt import count_text, pct_text, plain, release_text
from theme import (
    ACCENT,
    BAD,
    DARK,
    GOOD,
    HIGHEST_ALL,
    LAST_24H,
    NO_DATA,
    SAND,
    STORE_URL,
    TRACKING_START,
)


def store_url(appid):
    return f"{STORE_URL}{int(appid)}"


def split_values(text):
    """'Single-player, Co-op' becomes ['Single-player', 'Co-op']. A missing text gives []."""
    if pd.isna(text):
        return []
    return [value.strip() for value in str(text).split(",") if value.strip()]


def fact_tiles(price, appid, profile):
    """Label and value of the three fact tiles of the About block.

    `profile` is one row of mart_game_profile (or {} if the game has none). A game that is
    not out shows its store text ('Coming soon'), a game with no date shows 'no data'.
    """
    released = release_text(profile.get("release_year"), profile.get("release_date_text"))
    return [("Price", price), ("Released", released), ("App ID", str(int(appid)))]


def value_lists(profile, genres_text):
    """Genres and categories as lists of single values, for the pills."""
    return [
        ("Genres", split_values(genres_text)),
        ("Categories", split_values(profile.get("categories_text"))),
    ]


def safe(text):
    """Text for inside our own HTML: no tags, and no $ (Streamlit would read it as a formula)."""
    return html.escape(str(text)).replace("$", "&#36;")


def picture_html(link, name):
    """The big header picture of a game as an <img>, or "" when there is no usable link.

    A missing link (None, NaN, an empty text) or a link that is not https gives "", so the page
    shows no picture and no empty space. The link and the name are escaped, so neither can
    break the page. The picture fills the width of the column it is in and keeps its shape.
    """
    if pd.isna(link) or not str(link).strip().startswith("https://"):
        return ""
    return (
        f"<img src='{safe(str(link).strip())}' alt='{safe(name)}' "
        f"style='display:block;width:100%;height:auto;"
        # object-fit:cover makes the picture fill its whole box. Without it the page's
        # CSS drew the picture at its natural size in the middle, with blank space around.
        f"object-fit:cover;"
        f"border-radius:14px;margin:0.2rem 0 1rem 0;'>"
    )


def render_picture(link, name):
    """Show the header picture of the game under its title. No link: nothing is shown."""
    picture = picture_html(link, name)
    if picture:
        st.markdown(picture, unsafe_allow_html=True)


def tile_html(label, value, color):
    """A fact tile: a small label over a big value, on a light panel."""
    return (
        # margin-bottom keeps the buttons under the tiles from touching them (Streamlit pulls
        # an HTML block up by about one line, so without it the gap is only a few pixels).
        f"<div style='background:{SAND}66;border-radius:14px;padding:0.5rem 0.8rem;"
        f"margin-bottom:1.1rem;'>"
        f"<div style='font-size:0.8rem;font-weight:700;letter-spacing:0.08em;"
        f"text-transform:uppercase;color:{DARK};'>{safe(label)}</div>"
        f"<div style='font-size:1.6rem;font-weight:800;line-height:1.2;color:{color};'>"
        f"{safe(value)}</div></div>"
    )


def pills_html(label, values, background, color):
    """A label and the values as round pills. No values says 'no data'."""
    head = (
        f"<div style='font-size:1rem;font-weight:700;color:{DARK};"
        f"margin:0.2rem 0 0.3rem 0;'>{safe(label)}</div>"
    )
    if not values:
        return head + f"<div style='font-size:1rem;color:{DARK};'>{NO_DATA}</div>"
    pills = "".join(
        f"<span class='pill' style='display:inline-block;background:{background};color:{color};"
        f"font-size:0.9rem;font-weight:600;padding:0.2rem 0.65rem;border-radius:999px;"
        f"margin:0 0.35rem 0.35rem 0;'>{safe(value)}</span>"
        for value in values
    )
    return head + pills


def render_about(profile, genres_text, appid, price):
    """The About block. `profile` is one row of mart_game_profile, or None if the game has none.

    It sits in a narrow column, to the right of the game's picture, so it is built from top to
    bottom: the description, then Price, Released and App ID as three small tiles, then the
    two buttons (Steam and the game's website, right under the tiles so they are not pushed
    down by the long lists), then the genres and the categories as pills.
    """
    profile = {} if profile is None else profile
    st.subheader("About this game")
    with st.container(key="about_text"):
        st.write(plain(profile.get("short_description")))
    # Released is wider than the others: 'To be announced' must fit on one or two lines.
    price_tile, released_tile, id_tile = st.columns([1, 1.3, 1])
    (_, price_value), (_, released_value), (_, id_value) = fact_tiles(price, appid, profile)
    price_tile.markdown(tile_html("Price", price_value, ACCENT), unsafe_allow_html=True)
    released_tile.markdown(tile_html("Released", released_value, DARK), unsafe_allow_html=True)
    id_tile.markdown(tile_html("App ID", id_value, DARK), unsafe_allow_html=True)
    store, site = st.columns(2)
    store.link_button(
        "Steam store page",
        store_url(appid),
        icon=":material/open_in_new:",
        type="primary",
        use_container_width=True,
    )
    website = profile.get("website")
    if pd.notna(website):
        site.link_button(
            "Website", website, icon=":material/open_in_new:", use_container_width=True
        )
    (genres, genre_values), (categories, category_values) = value_lists(profile, genres_text)
    st.markdown(pills_html(genres, genre_values, ACCENT, "white"), unsafe_allow_html=True)
    st.markdown(pills_html(categories, category_values, DARK, "white"), unsafe_allow_html=True)


CARD_KEYS = ["kpi_now", "kpi_high", "kpi_low"]  # the CSS in style.py colours these


def when_text(seconds):
    """'at 16 Dec 21:00' for a run (Unix seconds), or '' when there is no such run."""
    return "" if pd.isna(seconds) else f"at {run_label(seconds)}"


def period_cards(summary, period):
    """Label, value, a hover text and a 'when' line of the three cards for the chosen period.

    `summary` comes from data.period_summary(), `period` is a key of ZOOM or CUSTOM. Players
    now is the newest sample whatever the period; the other two are the highest and the
    lowest of our hourly samples inside the period. A missing count is 'no data'. The 'when'
    line says which run the number comes from (Stockholm time), so it can be found on the
    chart.
    """
    text = PERIOD_TEXT[period]
    return [
        (
            "Players now",
            count_text(summary["players_now"]),
            "The newest hourly sample.",
            when_text(summary["now_at"]),
        ),
        (
            f"Highest, {text}",
            count_text(summary["high"]),
            "The highest of our hourly samples in this period. It is not Steam's all-time peak.",
            when_text(summary["high_at"]),
        ),
        (
            f"Lowest, {text}",
            count_text(summary["low"]),
            "The lowest of our hourly samples in this period.",
            when_text(summary["low_at"]),
        ),
    ]


def render_players(summary, period):
    """Three number cards (the total players at the top of the page).

    Each card is a container with a key, so the CSS can give it a colour (the colours of
    the player bars of a game). Without the CSS they are plain number cards. Under the value
    a small line says when it happened (a no-break space keeps the three cards equally high).
    """
    cards = period_cards(summary, period)
    for column, key, (label, value, hover, when) in zip(st.columns(3), CARD_KEYS, cards):
        with column.container(key=key):
            st.metric(label, value, help=hover)
            st.caption(when or "\u00a0")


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


def review_legend():
    """What the two colours of the review bars mean."""
    return (
        f"<span style='font-size:1.15rem;font-weight:700;color:{GOOD};margin-right:1.5rem;'>"
        f"&#9632; Positive</span>"
        f"<span style='font-size:1.15rem;font-weight:700;color:{BAD};'>&#9632; Negative</span>"
    )


def render_reviews(row):
    """Each period is one bar (positive and negative), the percent and the review count."""
    st.subheader("Reviews")
    st.markdown(review_legend(), unsafe_allow_html=True)
    for label, pct, count in review_rows(row):
        name, bar, numbers = st.columns([2, 5, 3], vertical_alignment="center")
        name.markdown(f"#### {label}")
        if pd.isna(pct):
            numbers.markdown(f"### {NO_DATA}")
        else:
            bar.altair_chart(sentiment_bar(pct))
            numbers.markdown(
                f"<div style='font-size:2rem;font-weight:800;color:{GOOD};'>"
                f"{pct_text(pct)} positive</div>"
                f"<div style='font-size:1.15rem;font-weight:700;color:{BAD};'>"
                f"{pct_text(100 - float(pct))} negative</div>",
                unsafe_allow_html=True,
            )
        numbers.markdown(f"#### {count}")


# The period buttons: the total and the chart of one game use this one list, so the names
# can never differ. None means every run since the tracking started.
MAX_PERIOD = f"Max (since {TRACKING_START:%d %b})"
ZOOM = {"24 h": 24, "7 days": 7 * 24, MAX_PERIOD: None}
# The words on the cards for each button: "Highest, last 24 hours", "Highest, since 13 Dec".
PERIOD_TEXT = {
    "24 h": "last 24 hours",
    "7 days": "last 7 days",
    MAX_PERIOD: f"since {TRACKING_START:%d %b}",
}
# The fourth button of the total: a range of two times chosen on a slider (ticket F4).
CUSTOM = "Custom"
PERIOD_TEXT[CUSTOM] = "custom range"


def zoom_window(df, load_id, hours):
    """The runs of the last `hours` hours before now. hours=None keeps all runs up to now."""
    seconds = data.run_seconds(df["load_id"])
    now = data.now_seconds(load_id)
    keep = seconds <= now
    if hours is not None:
        keep &= seconds > now - hours * 3600
    return df[keep]


def pick_period(key, custom=False):
    """The period buttons. Returns the picked name (a key of ZOOM, or CUSTOM).

    `key` is needed because the page has two sets of them (the total and one game).
    `custom` adds the fourth button, Custom (only the total has it).
    """
    names = list(ZOOM) + ([CUSTOM] if custom else [])
    return st.radio("Zoom", names, horizontal=True, key=key, label_visibility="collapsed")


def run_label(seconds):
    """'15 Dec 08:00': a run (Unix seconds) as Stockholm time, for the slider and its caption."""
    return data.run_started(seconds).strftime("%d %b %H:%M")


def run_options(df, load_id):
    """The runs of the series up to now, oldest first, as Unix seconds. The slider steps
    through these, so a chosen time is always a real run (no time zone arithmetic)."""
    seconds = data.run_seconds(df["load_id"])
    now = data.now_seconds(load_id)
    return sorted({float(value) for value in seconds[seconds <= now]})


def default_range(runs, load_id):
    """The range the slider starts on: the last 24 hours (or all runs if there are fewer)."""
    now = data.now_seconds(load_id)
    start = next((run for run in runs if run > now - 24 * 3600), runs[0])
    return start, runs[-1]


def range_window(df, start, end):
    """The runs from `start` to `end` (Unix seconds), both included."""
    seconds = data.run_seconds(df["load_id"])
    return df[(seconds >= start) & (seconds <= end)]


def custom_window(df, load_id):
    """The slider for a custom range, and the runs inside it.

    Two handles on the runs of the series, one step per run. Fewer than two different runs
    gives an empty window and a plain sentence, never an error.
    """
    runs = run_options(df, load_id)
    if len(runs) < 2:
        st.caption("Not enough runs for a custom range yet.")
        return df.iloc[0:0]
    start, end = st.select_slider(
        "Custom range",
        options=runs,
        value=default_range(runs, load_id),
        format_func=run_label,
        label_visibility="collapsed",
    )
    if start == end:
        st.caption("Drag the two handles apart to choose a longer period.")
        return df.iloc[0:0]
    st.caption(f"From {run_label(start)} to {run_label(end)} (Stockholm time).")
    return range_window(df, start, end)


def period_window(df, load_id, period):
    """The runs of the picked period: a button of ZOOM, or the custom range."""
    if period == CUSTOM:
        return custom_window(df, load_id)
    return zoom_window(df, load_id, ZOOM[period])


def render_chart(history, appid, load_id, key):
    """The players of one game over time, with the period buttons above (like SteamDB's)."""
    mine = history[history["steam_appid"] == appid]
    choice = pick_period(key)
    draw_chart(zoom_window(mine, load_id, ZOOM[choice]))


def draw_chart(window):
    """The line chart of the runs in `window`, or a note when there is no count in it."""
    if window["player_count"].notna().any():
        runs = data.add_run_time(window)
        st.altair_chart(line_chart(runs, "player_count", "Players"))
        if has_gap(runs, "player_count"):
            st.caption("Dashed line: no data for the hours in between.")
    else:
        st.info("No player count in this window.")
