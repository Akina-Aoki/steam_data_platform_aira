"""One sentence per tab, worked out from the data. Nothing is typed by hand.

A missing value never becomes a 0 in a sentence. A percent always has its count next to it.
"""

import pandas as pd

from fmt import count_text, pct_text


def most_played_headline(summary):
    """The sentence above the ranking. `summary` comes from data.player_summary()."""
    counted = summary.dropna(subset=["players_now"])
    if counted.empty:
        return "No game has a player count in the newest run."
    total = counted["players_now"].sum()
    if total == 0:
        return f"No one is playing now: all {len(counted)} games with a count show 0 players."
    top = counted.loc[counted["players_now"].idxmax()]
    share = 100 * top["players_now"] / total
    return (
        f"{top['name']} has the most players now: {count_text(top['players_now'])}, "
        f"{share:.0f}% of the {count_text(total)} players in the {len(counted)} games "
        "with a count."
    )


def highest_headline(summary, column, window):
    """The sentence when the ranking is by a window, not by now. `window` is in plain
    words, for example 'on 2026-12-13' or 'between hour 18 and 23'."""
    counted = summary.dropna(subset=[column])
    if counted.empty:
        return f"No game has a player count {window}."
    top = counted.loc[counted[column].idxmax()]
    return f"{top['name']} had the highest count {window}: {count_text(top[column])} players."


def game_headline(row):
    """The sentence above one game. `row` has the columns of data.player_summary()
    plus name, pct_positive, total_reviews, pct_positive_recent and recent_total.
    """
    name = row["name"]
    players = row["players_now"]
    if pd.isna(players):
        first = f"{name} has no player count in the newest run."
    else:
        first = f"{name} has {count_text(players)} players now"
        high = row["high_24h"]
        if pd.notna(high) and high > 0:
            drop = 100 * (high - players) / high
            first += ", at its 24 h high." if drop < 0.5 else f", {drop:.0f}% below its 24 h high."
        else:
            first += "."

    if pd.isna(row["pct_positive"]):
        second = "No review data."
    else:
        second = (
            f"Reviews: {pct_text(row['pct_positive'])} positive over all time "
            f"({count_text(row['total_reviews'])} reviews)"
        )
        if pd.notna(row["pct_positive_recent"]):
            second += (
                f", {pct_text(row['pct_positive_recent'])} in the last 30 days "
                f"({count_text(row['recent_total'])} reviews)"
            )
        second += "."
    return f"{first} {second}"