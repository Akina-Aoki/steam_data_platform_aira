"""Text helpers: the one place that decides how a number or a missing value is shown."""

import pandas as pd

from theme import NO_DATA


def pct_text(value):
    """A missing percent is 'no data', never 0%."""
    return NO_DATA if pd.isna(value) else f"{float(value):.1f}%"


def count_text(value):
    return NO_DATA if pd.isna(value) else f"{int(value):,}"


def avg_text(value):
    """An average of 0 is a real zero. A missing average is 'no data'."""
    return NO_DATA if pd.isna(value) else f"{float(value):,.0f}"


def price_text(value, is_free=False):
    if bool(is_free):
        return "Free"
    return "no price" if pd.isna(value) else f"€{float(value):.2f}"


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