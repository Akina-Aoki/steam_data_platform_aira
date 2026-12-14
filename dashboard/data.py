"""All SQL of the dashboard in one place.

Every function takes the Streamlit connection as its first argument and returns a
pandas data frame with lower case column names. "Now" is defined once, in
latest_run(). The other functions get the run they should show as a parameter.
"""

from datetime import timedelta

import pandas as pd

MARTS = "STEAM_DB.MARTS"  # fixed table names. Values always go in as bind parameters.
TTL = 300  # seconds. After 5 minutes a new run shows up without a restart.


def _query(conn, sql, params=None):
    """Run a query (cached for TTL seconds) and make the column names lower case."""
    df = conn.query(sql, params=params, ttl=TTL)
    return df.rename(columns=str.lower)


def latest_run(conn):
    """THE definition of 'now': the newest run in the marts.

    load_id is text (Unix seconds with decimals), so it is sorted as a number.
    Never sort by snapshot_hour_local, the hour repeats when the clocks go back.
    """
    sql = f"""
        select load_id, snapshot_date, snapshot_hour_local
        from {MARTS}.MART_GAME_DETAIL
        group by load_id, snapshot_date, snapshot_hour_local
        order by try_to_double(load_id) desc
        limit 1
    """
    return _query(conn, sql)


def genres(conn, load_id):
    """One row per genre in one run, the biggest genre first."""
    sql = f"""
        select load_id, snapshot_date, snapshot_hour_local, genre, game_count,
               coming_soon_games, total_positive, total_negative, total_reviews,
               pct_positive, counts_all_languages, recent_positive, recent_negative,
               recent_total, pct_positive_recent, players_total,
               games_with_player_data, avg_player_count, games_with_price,
               avg_price_final
        from {MARTS}.MART_GENRE_COMPARISON
        where load_id = ?
        order by game_count desc, genre
    """
    return _query(conn, sql, [load_id])


def games(conn, load_id):
    """One row per game in one run, by name (the list for the selector)."""
    sql = f"""
        select steam_appid, load_id, snapshot_date, snapshot_hour_local, name,
               genres_text, coming_soon, is_free, price_initial, price_final,
               discount_percent, total_reviews, pct_positive, recent_total,
               pct_positive_recent, counts_all_languages, player_count,
               collected_hour_local, pct_positive_change, player_count_change
        from {MARTS}.MART_GAME_DETAIL
        where load_id = ?
        order by name
    """
    return _query(conn, sql, [load_id])


def player_history(conn, since, load_id):
    """Player counts of all games, every run from the day `since` (a Timestamp) up to `load_id`.

    load_id is "now". It is a parameter on purpose: it is part of the cache key, so this
    result always belongs to the same run as the rest of the page.
    Never add these rows up across runs. A total is made inside one run.
    """
    sql = f"""
        select steam_appid, name, genres_text, load_id, snapshot_date,
               snapshot_hour_local, player_count, collected_hour_local
        from {MARTS}.MART_GAME_DETAIL
        where snapshot_date >= to_date(?)
          and try_to_double(load_id) <= try_to_double(?)
        order by try_to_double(load_id), steam_appid
    """
    return _query(conn, sql, [since.strftime("%Y-%m-%d"), load_id])


def game_profile(conn, steam_appid):
    """The info card of one game (website, description, categories) from mart_game_profile."""
    sql = f"""
        select steam_appid, name, website, short_description, categories_text
        from {MARTS}.MART_GAME_PROFILE
        where steam_appid = ?
    """
    return _query(conn, sql, [int(steam_appid)])


def game_categories(conn):
    """The categories of every game (one row per game) from mart_game_profile.

    Used by the category filter. categories_text looks like 'Single-player, Co-op',
    and it is NULL for a game with no category. No values go into this SQL, so it has no `?`.
    """
    sql = f"""
        select steam_appid, categories_text
        from {MARTS}.MART_GAME_PROFILE
        order by steam_appid
    """
    return _query(conn, sql)


def run_started(load_id):
    """A load_id is Unix seconds: the start of the run, in Stockholm time."""
    stamp = pd.Timestamp(float(load_id), unit="s", tz="UTC")
    return stamp.tz_convert("Europe/Stockholm")


def run_seconds(load_ids):
    """Unix seconds of load_ids (text). One reader for the whole column.

    Never compare a column read here with float(load_id): the last digit can differ,
    and then a run is not equal to itself.
    """
    return pd.to_numeric(pd.Series(load_ids, dtype="object"))


def now_seconds(load_id):
    """The same reader, for one load_id (the run that is 'now')."""
    return run_seconds([load_id]).iloc[0]


def add_run_time(df):
    """Add run_time: the start of each run as Stockholm wall-clock time.

    It comes from the load_id (Unix seconds), so there is one point per run
    and the order is right even when the clocks change.
    """
    out = df.copy()
    seconds = pd.to_numeric(out["load_id"])
    stamps = pd.to_datetime(seconds, unit="s", utc=True)
    out["run_time"] = stamps.dt.tz_convert("Europe/Stockholm").dt.tz_localize(None)
    return out


def player_summary(df, load_id):
    """One row per game: players now, highest in the last 24 hours, highest since the start.

    df comes from player_history(). load_id is "now" (from latest_run()), so runs newer
    than now are ignored. Time is the load_id as a number, never snapshot_hour_local.
    "Highest" is the highest of our hourly samples, not Steam's real peak.
    A missing count stays NaN (no data). A real 0 stays 0.
    """
    now = now_seconds(load_id)
    work = df.copy()
    work["seconds"] = run_seconds(work["load_id"])
    work = work[work["seconds"] <= now]
    last_day = work[work["seconds"] > now - 24 * 3600]
    current = work[work["seconds"] == now].set_index("steam_appid")

    out = work.groupby("steam_appid").agg(
        name=("name", "last"),
        genres_text=("genres_text", "last"),
        high_since=("player_count", "max"),
    )
    out["players_now"] = current["player_count"]
    out["now_hour"] = current["collected_hour_local"]
    out["high_24h"] = last_day.groupby("steam_appid")["player_count"].max()
    return out.reset_index()


def window_high(df, load_id, hours):
    """The highest player count per game among the counts taken in the hours (first, last).

    df comes from player_history(). Both hours are included: it is the Stockholm hour in
    which the count was taken. Runs newer than load_id are left out. A game with no count
    in the window is missing from the result, or NaN: that is no data, never 0.
    """
    first, last = hours
    work = df[run_seconds(df["load_id"]) <= now_seconds(load_id)]
    work = work[work["collected_hour_local"].between(first, last)]
    return work.groupby("steam_appid")["player_count"].max().rename("high_window")


def with_categories(summary, categories):
    """Add categories_text to the player summary. A game with no row keeps no data (NaN)."""
    cats = categories[["steam_appid", "categories_text"]].astype({"steam_appid": int})
    return summary.astype({"steam_appid": int}).merge(cats, on="steam_appid", how="left")


def total_history(history, appids):
    """Total players per run for the games in `appids`, as one pseudo game "All games".

    The total is made inside one run (the sum of that run), never across runs. A game with
    no count adds nothing, and a run where no game has a count is NaN: a gap, never 0.
    The columns are those of player_history(), so player_summary() and the chart of one
    game work on it too. games_counted is the number of games with a count in the run.
    """
    work = history[history["steam_appid"].isin(appids)]
    work = work.assign(player_count=pd.to_numeric(work["player_count"], errors="coerce"))
    by_run = work.groupby("load_id", sort=False)
    out = pd.DataFrame(
        {
            "player_count": by_run["player_count"].sum(min_count=1),
            "games_counted": by_run["player_count"].count(),
            "collected_hour_local": by_run["collected_hour_local"].min(),
        }
    ).reset_index()
    out["steam_appid"] = 0
    out["name"] = "All games"
    out["genres_text"] = None
    return out


STALE_HOURS = 2  # the page warns when the newest run is older than this


def run_age(load_id, now=None):
    """How old the newest run is. 'now' is a parameter so a test can fix the time."""
    now = now if now is not None else pd.Timestamp.now(tz="Europe/Stockholm")
    return now - run_started(load_id)


def is_stale(load_id, now=None, hours=STALE_HOURS):
    return run_age(load_id, now) > timedelta(hours=hours)