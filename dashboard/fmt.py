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


def size_line(genres, small_below):
    """The 'what this means' line under the size bars. It is worked out from the data.

    Only genres with at least `small_below` games are named. A small genre is never named,
    it is only counted ("3 of the 12 genres have fewer than 4 games").
    """
    big = genres[genres["game_count"] >= small_below]
    total = len(genres)
    few = total - len(big)
    parts = []
    if not big.empty:
        most = big["game_count"].max()
        names = big.loc[big["game_count"] == most, "genre"].tolist()
        games = int(most)
        if len(names) == 1:
            parts.append(f"{names[0]} has {games} games, the most of any genre.")
        else:
            parts.append(f"{', '.join(names)} have {games} games each, the most of any genre.")
    if few:
        verb = "has" if few == 1 else "have"
        parts.append(f"{few} of the {total} genres {verb} fewer than {small_below} games.")
    return " ".join(parts)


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