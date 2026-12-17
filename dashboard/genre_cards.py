"""The genre block of the Games page: choose a genre, see how its players like it.

A grid of buttons (a character select) replaces the genre drop-down. The picked genre filters
the whole Games page, and a stat sheet shows how players like it: the share of positive reviews
all time and in the last 30 days (with the review counts), and the change in points.
'All games' is the card of no filter. Small genres (few games) are drawn lighter.
Below the cards, 'All genres in numbers' is a table in a box that opens and closes.
"""

import pandas as pd
import streamlit as st

import data
from fmt import (
    avg_text,
    blocks_filled,
    change_direction,
    change_range_text,
    change_text,
    games_text,
    genre_tip,
    pct_text,
    positive_text,
    review_columns,
)
from game_page import safe
from theme import HEALTH_BLOCKS, SHEET_HEADING, SHEET_NOTE, SMALL_GENRE_GAMES

ALL_GAMES = "All games"  # the card of no filter: the whole portfolio
ROSTER_COLUMNS = 4  # genre buttons in a row


def is_small(part):
    """True for a genre with fewer games than the threshold."""
    return part["game_count"] < SMALL_GENRE_GAMES


def order_genres(part):
    """The genres of the roster: the biggest first, small genres last, ties by name."""
    ordered = part.assign(small=is_small(part)).sort_values(
        ["small", "game_count", "genre"], ascending=[True, False, True]
    )
    return ordered.drop(columns="small").reset_index(drop=True)


def roster_label(genre, game_count):
    """The text of a card: the genre and its game count (always visible)."""
    return f"{genre} · {games_text(game_count)}"


def roster_items(part, all_count):
    """(name, label, few) of each card: 'All games' first, then the genres of `part`."""
    items = [(ALL_GAMES, roster_label(ALL_GAMES, all_count), False)]
    for row, few in zip(part.itertuples(), is_small(part)):
        items.append((str(row.genre), roster_label(row.genre, row.game_count), bool(few)))
    return items


def tile_key(index, few):
    """The key of a card. A small genre has 'few_' in it, so the CSS draws it lighter."""
    return f"genre_tile_few_{index}" if few else f"genre_tile_{index}"


def pick_genre(name):
    st.session_state["genre_pick"] = name


def picked_genre(part):
    """The card that is open: the last one clicked, or 'All games' if there is none.

    The choice sits in the session. A genre that is not in the newest run any more falls
    back to 'All games', so the page is never filtered by a genre that is gone.
    """
    picked = st.session_state.get("genre_pick")
    return picked if picked in set(part["genre"]) else ALL_GAMES


def render_roster(items, picked):
    """A grid of cards. The open card is the filled one (a primary button)."""
    for start in range(0, len(items), ROSTER_COLUMNS):
        for column, index in zip(st.columns(ROSTER_COLUMNS), range(start, len(items))):
            name, label, few = items[index]
            column.button(
                label,
                key=tile_key(index, few),
                type="primary" if name == picked else "secondary",
                on_click=pick_genre,
                args=(name,),
            )


def blocks_html(pct, kind):
    """The health bar: HEALTH_BLOCKS blocks, some full. The exact percent is written beside it."""
    full = blocks_filled(pct, HEALTH_BLOCKS)
    cells = "".join("<i class='on'></i>" if n < full else "<i></i>" for n in range(HEALTH_BLOCKS))
    label = safe(pct_text(pct))
    return f"<div class='sheet-blocks sheet-{kind}' role='img' aria-label='{label}'>{cells}</div>"


def sheet_row(label, kind, pct, reviews):
    """One row of the stat sheet: its name, its health bar, and 'x% positive (n reviews)'."""
    return (
        f"<div class='sheet-row'><div class='sheet-name'>{safe(label)}</div>"
        f"{blocks_html(pct, kind)}"
        f"<div class='sheet-value'>{safe(positive_text(pct, reviews))}</div></div>"
    )


def stat_sheet_html(row, few):
    """The stat sheet of one genre: all time, the last 30 days, and the change between them.

    `row` is one row of the genre table. The change says 'from % to %' and how many points
    lower or higher, nothing about why. No data on either side says 'no data' (never 0).
    """
    all_time, recent = row.pct_positive, row.pct_positive_recent
    direction = change_direction(all_time, recent)
    points = "" if direction == "none" else f"<span>{safe(change_text(all_time, recent))}</span>"
    change = (
        f"<div class='sheet-change sheet-{direction}'>Change: "
        f"{safe(change_range_text(all_time, recent))}{points}</div>"
    )
    return (
        f"<div class='sheet'><div class='sheet-title'>"
        f"{safe(genre_tip(row.genre, row.game_count, few))}</div>"
        f"<div class='sheet-note'>{safe(SHEET_NOTE)}</div>"
        f"{sheet_row('All time', 'all', all_time, row.total_reviews)}"
        f"{sheet_row('Last 30 days', 'recent', recent, row.recent_total)}"
        f"{change}</div>"
    )


def genre_table(part):
    """Every genre in numbers. Players sit next to the games they come from."""
    return pd.DataFrame(
        {
            "Genre": part["genre"],
            "Games": part["game_count"],
            "Coming soon": part["coming_soon_games"],
            **review_columns(part),
            "Games with player data": part["games_with_player_data"],
            "Average players": part["avg_player_count"].map(avg_text),
        }
    )


def render_table(part):
    """'All genres in numbers' in a box that opens and closes (closed at first)."""
    with st.container(key="genre_table_box"), st.expander("All genres in numbers", expanded=False):
        # Tall enough for every genre (35 px a row and the header), so the table does not
        # scroll. A number works in old and new Streamlit, height="content" does not.
        st.dataframe(genre_table(part), hide_index=True, height=(len(part) + 1) * 35 + 3)


def render(conn, load_id, all_count):
    """The 'Choose your genre' box and the table under it. Returns the picked genre, or None.

    `all_count` is the number of games shown on the 'All games' card.
    """
    part = order_genres(data.genres(conn, load_id))
    if part.empty:
        return None
    picked = picked_genre(part)
    with st.container(key="genre_box_pick"):
        st.subheader("Choose your genre")
        render_roster(roster_items(part, all_count), picked)
        if picked != ALL_GAMES:
            row = part[part["genre"] == picked]
            st.subheader(SHEET_HEADING)
            st.markdown(
                stat_sheet_html(next(row.itertuples()), bool(is_small(row).iloc[0])),
                unsafe_allow_html=True,
            )
    render_table(part)
    return None if picked == ALL_GAMES else picked
