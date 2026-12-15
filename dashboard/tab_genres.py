"""The Genres tab (tickets A4, G6, G7 and onward, see scratch/docs/30).

The page answers three questions, each in its own box: how big is each genre, do players
like them (pick a genre in the roster, read its stat sheet), are they played. Small genres
(few games) are drawn lighter and are never named in a sentence. A "Sort by" choice orders
the genres, and small genres always come last.
"""

import pandas as pd
import streamlit as st

import data
import header
from charts import game_count_bars, value_bars
from fmt import (
    avg_text,
    blocks_filled,
    change_direction,
    change_range_text,
    change_text,
    count_text,
    games_text,
    genre_tip,
    good_to_know,
    pct_text,
    positive_text,
    review_columns,
)
from game_page import safe
from tab_games import filter_values
from theme import BLUE, HEALTH_BLOCKS, NO_DATA, SMALL_GENRE_GAMES, TRACKING_START

# The roster has this many genre buttons in a row.
ROSTER_COLUMNS = 4
# The lines of the tooltips (the numbers show when you hover a row, not as text on the chart).
SIZE_TIPS = ("Genre", "Released", "Coming soon")
AVERAGE_TIPS = ("Genre", "Average players per game", "Biggest game has")
NOW_TIPS = ("Genre", "Players now", "Games with a player count")

# "Sort by": the choice and the column it sorts. These are genres, not games.
SORT_BY = {"Games": "game_count", "% positive": "pct_positive", "Players now": "players_total"}


def genre_table(part):
    """Players sit next to the games they come from."""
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


def is_small(part):
    """True for a genre with fewer games than the threshold."""
    return part["game_count"] < SMALL_GENRE_GAMES


def sort_genres(part, sort_by):
    """The genres in the order of the page: the biggest value of the `sort_by` column first.

    Small genres always come last, so a genre with 2 games and 100% positive never comes
    first. A missing value comes last of its group. Ties are sorted by name.
    """
    column = SORT_BY[sort_by]
    ordered = part.assign(small=is_small(part)).sort_values(
        ["small", column, "genre"], ascending=[True, False, True], na_position="last"
    )
    return ordered.drop(columns="small").reset_index(drop=True)


def size_rows(part):
    """One row for each bar of the size box, in the order of `part`. The numbers are in the tooltip."""
    rows = []
    for row, few in zip(part.itertuples(), is_small(part)):
        soon = int(row.coming_soon_games)
        released = int(row.game_count) - soon
        tips = (
            genre_tip(row.genre, row.game_count, few),
            games_text(released),
            games_text(soon),
        )
        rows.append((str(row.genre), float(released), float(soon), "few" if few else "normal", tips))
    return rows


def tile_key(index, few):
    """The key of a roster button. A small genre has 'few_' in it, so the CSS draws it lighter."""
    return f"genre_tile_few_{index}" if few else f"genre_tile_{index}"


def roster_label(genre, game_count):
    """The text of a roster button: the genre and its game count (always visible)."""
    return f"{genre} \u00b7 {games_text(game_count)}"


def pick_genre(genre):
    st.session_state["genre_pick"] = genre


def picked_genre(part):
    """The genre that is open: the last one clicked, or the first of the page if there is none.

    The choice sits in the session. A genre that is not in the newest run any more, or a
    session that has no choice yet, opens the first genre, so the stat sheet is never empty.
    """
    picked = st.session_state.get("genre_pick")
    return picked if picked in set(part["genre"]) else part["genre"].iloc[0]


def render_roster(part, picked):
    """A grid of genre buttons (a character select). The open genre is the filled one."""
    small = list(is_small(part))
    rows = list(part.itertuples())
    for start in range(0, len(rows), ROSTER_COLUMNS):
        for column, index in zip(st.columns(ROSTER_COLUMNS), range(start, len(rows))):
            row = rows[index]
            column.button(
                roster_label(row.genre, row.game_count),
                key=tile_key(index, small[index]),
                type="primary" if row.genre == picked else "secondary",
                on_click=pick_genre,
                args=(row.genre,),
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
        f"{sheet_row('All time', 'all', all_time, row.total_reviews)}"
        f"{sheet_row('Last 30 days', 'recent', recent, row.recent_total)}"
        f"{change}</div>"
    )


def render_sentiment(part):
    with st.container(key="genre_box_sentiment"):
        st.subheader("Do players like them?")
        picked = picked_genre(part)
        render_roster(part, picked)
        row = part[part["genre"] == picked]
        st.markdown(
            stat_sheet_html(next(row.itertuples()), bool(is_small(row).iloc[0])),
            unsafe_allow_html=True,
        )


def has_players(part):
    """True for a genre where at least one game has a player count. A real 0 counts."""
    return part["games_with_player_data"].fillna(0) > 0


def top_game_shares(games, part):
    """For each genre of `part`: the share (percent) of its players that its biggest game has.

    `games` is one run (one row per game). A game with several genres counts in each of them,
    once. A genre with no player count, or with 0 players, has no share (None, not 0).
    """
    shares = {}
    for genre in part["genre"]:
        players = filter_values(games, "genres_text", [genre])["player_count"].dropna()
        total = players.sum()
        shares[genre] = None if players.empty or total == 0 else 100 * players.max() / total
    return shares


def average_rows(part, shares):
    """Bars of the average players per game. A genre with no player count says 'no data'.

    The tooltip of a genre that is not small also has the share of its biggest game, because
    one big game can carry the average (check C21).
    """
    rows = []
    for row, few, has in zip(part.itertuples(), is_small(part), has_players(part)):
        share = shares.get(row.genre)
        if not has:
            top = NO_DATA
        elif few:
            top = "not shown for few games"
        elif share is None:
            top = "no players now"
        else:
            top = f"{share:.0f}% of the genre's players"
        tips = (
            genre_tip(row.genre, row.game_count, few),
            avg_text(row.avg_player_count) if has else NO_DATA,
            top,
        )
        value = float(row.avg_player_count) if has else 0.0
        rows.append((str(row.genre), value, "few" if few else "normal", tips))
    return rows


def players_now_rows(part):
    """Bars of the players now in the genre. The tooltip says how many games have a count."""
    rows = []
    for row, few, has in zip(part.itertuples(), is_small(part), has_players(part)):
        with_data = 0 if pd.isna(row.games_with_player_data) else int(row.games_with_player_data)
        tips = (
            genre_tip(row.genre, row.game_count, few),
            count_text(row.players_total) if has else NO_DATA,
            f"{with_data} of {games_text(row.game_count)}",
        )
        value = float(row.players_total) if has else 0.0
        rows.append((str(row.genre), value, "few" if few else "normal", tips))
    return rows


def render_players(part, games):
    shares = top_game_shares(games, part)
    with st.container(key="genre_box_players"):
        st.subheader("Are they played?")
        left, right = st.columns(2)
        left.markdown("#### Average players per game")
        left.altair_chart(value_bars(average_rows(part, shares), BLUE, AVERAGE_TIPS))
        right.markdown("#### Players now in the genre")
        right.altair_chart(value_bars(players_now_rows(part), BLUE, NOW_TIPS))


def render_notes():
    """A few short lines at the bottom: what the numbers are and are not."""
    st.subheader("Good to know")
    with st.container(key="genre_notes"):
        st.markdown("\n".join(f"- {line}" for line in good_to_know(TRACKING_START, SMALL_GENRE_GAMES)))


def render_size(part):
    with st.container(key="genre_box_size"):
        st.subheader("How big is each genre?")
        st.altair_chart(game_count_bars(size_rows(part), SIZE_TIPS))


def render(conn, load_id):
    st.title("Genres")
    header.stale_warning(load_id)
    table = data.genres(conn, load_id)
    if table.empty:
        st.warning("No genre rows in the newest run.")
        return
    st.markdown("#### Sort by")
    choice = st.radio(
        "Sort by", list(SORT_BY), horizontal=True, label_visibility="collapsed", key="genre_sort"
    )
    ordered = sort_genres(table, choice)
    render_size(ordered)
    render_sentiment(ordered)
    render_players(ordered, data.games(conn, load_id))
    st.subheader("All genres in numbers")
    # Tall enough for every genre (35 px a row and the header), so the table does not scroll.
    # A number works in old and new Streamlit, height="content" does not in every version.
    st.dataframe(genre_table(ordered), hide_index=True, height=(len(table) + 1) * 35 + 3)
    render_notes()
