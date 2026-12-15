"""Text helpers: the one place that decides how a number or a missing value is shown."""

import pandas as pd

from theme import NO_DATA


def pct_text(value):
    """A missing percent is 'no data', never 0%."""
    return NO_DATA if pd.isna(value) else f"{float(value):.1f}%"


def count_text(value):
    return NO_DATA if pd.isna(value) else f"{int(value):,}"


def games_text(count):
    """'1 game', '65 games'. A real 0 stays '0 games'. A missing count is 'no data'."""
    if pd.isna(count):
        return NO_DATA
    games = int(count)
    return f"{games} game" if games == 1 else f"{games} games"


def genre_tip(genre, game_count, few):
    """The first line of a tooltip: the genre, its game count, and a warning if it is small."""
    text = f"{genre} · {games_text(game_count)}"
    return f"{text} · few games, read with care" if few else text


def positive_text(pct, reviews):
    """'86.3% positive (1,167,089 reviews)'. The count always sits next to the percent."""
    if pd.isna(pct):
        return f"{NO_DATA} ({count_text(reviews)} reviews)"
    return f"{pct_text(pct)} positive ({count_text(reviews)} reviews)"


def change_direction(all_time, recent):
    """'lower', 'higher', 'same' or 'none' (no data): the last 30 days against all time.

    It rounds to one decimal like the text, so 'same' and the text always agree.
    """
    if pd.isna(all_time) or pd.isna(recent):
        return "none"
    points = round(float(recent) - float(all_time), 1)
    if points == 0:
        return "same"
    return "higher" if points > 0 else "lower"


def change_text(all_time, recent):
    """How far the last 30 days are from all time, in points. No data if one is missing."""
    direction = change_direction(all_time, recent)
    if direction == "none":
        return NO_DATA
    if direction == "same":
        return "no change"
    points = abs(round(float(recent) - float(all_time), 1))
    return f"{points:.1f} points {direction}"


def change_range_text(all_time, recent):
    """'86.3% \u2192 62.7%': from the all-time share to the last 30 days (with an arrow)."""
    if pd.isna(all_time) or pd.isna(recent):
        return NO_DATA
    return f"{pct_text(all_time)} \u2192 {pct_text(recent)}"


def blocks_filled(pct, blocks):
    """How many of the `blocks` blocks of a health bar are full. No data is an empty bar.

    One block is 100 / blocks points, and a part of a block rounds half up (86.3% is 9 of 10).
    The exact percent is always written next to the bar.
    """
    if pd.isna(pct):
        return 0
    return min(blocks, int(float(pct) / (100 / blocks) + 0.5))


def good_to_know(tracking_start, small_below):
    """The few lines at the bottom of the Genres page: what the numbers are and are not."""
    return [
        f"Players means players now (the newest run). The history starts on {tracking_start:%Y-%m-%d}.",
        "A game with several genres counts in each of them, so genres overlap and never add up.",
        (
            f"A lighter bar is a genre with fewer than {small_below} games: it is noisy. "
            "Early Access and Free To Play are Steam tags, not genres in the usual sense."
        ),
        "This shows reviews and players as they are. It does not show sales, and it does not show why.",
    ]


def avg_text(value):
    """An average of 0 is a real zero. A missing average is 'no data'."""
    return NO_DATA if pd.isna(value) else f"{float(value):,.0f}"


def price_text(value, is_free=False):
    if bool(is_free):
        return "Free"
    return "no price" if pd.isna(value) else f"€{float(value):.2f}"


def release_text(release_year, release_date_text):
    """The text of the 'Released' tile. Same order as the SQL coalesce of the portfolio mart.

    1. The year, for example '2017'. It may arrive as 2017.0 from pandas.
    2. The store text of a game that is not out: 'Coming soon' or 'To be announced'.
    3. 'no data' when both are missing.
    """
    if not pd.isna(release_year):
        return str(int(release_year))
    if not pd.isna(release_date_text) and str(release_date_text).strip():
        return str(release_date_text).strip()
    return NO_DATA


def review_columns(df):
    """The four review columns of every table. A count always sits next to its percent."""
    return {
        "Reviews": df["total_reviews"].map(count_text),
        "% positive": df["pct_positive"].map(pct_text),
        "Reviews, 30 days": df["recent_total"].map(count_text),
        "% positive, 30 days": df["pct_positive_recent"].map(pct_text),
    }


def age_text(age):
    """A time difference in plain words, for example '2 d 3 h' or '45 min'."""
    minutes = int(age.total_seconds() // 60)
    days, rest = divmod(minutes, 24 * 60)
    hours, mins = divmod(rest, 60)
    if days:
        return f"{days} d {hours} h"
    if hours:
        return f"{hours} h {mins} min"
    return f"{mins} min"


def plain(value):
    """Text from the data for the page. A missing value is 'no data'.

    A dollar sign is escaped, because Streamlit would read $...$ as a formula.
    """
    return NO_DATA if pd.isna(value) else str(value).replace("$", "\\$")