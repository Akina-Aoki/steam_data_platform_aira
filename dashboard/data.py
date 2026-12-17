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
    """The info card of one game from mart_game_profile (text, categories, release)."""
    sql = f"""
        select steam_appid, name, website, short_description, categories_text,
               release_year, release_date_text
        from {MARTS}.MART_GAME_PROFILE
        where steam_appid = ?
    """
    return _query(conn, sql, [int(steam_appid)])


IMAGE_COLUMNS = ["header_image_url", "capsule_image_url"]  # big picture, small picture


def game_images(conn):
    """The two picture links of every game (one row per game, 81 rows), from mart_game_profile.

    The header (460x215) is for the game page, the capsule (231x87) for the ranking table.
    A game with no link has NULL. The query has no value to bind, so there is no `?`.
    """
    sql = f"""
        select steam_appid, header_image_url, capsule_image_url
        from {MARTS}.MART_GAME_PROFILE
        order by steam_appid
    """
    return _query(conn, sql)


def _link_or_none(value):
    """A picture link as text. NULL, NaN and an empty text are all None (no picture)."""
    if pd.isna(value) or not str(value).strip():
        return None
    return str(value)


def with_images(summary, images):
    """Add the two picture links to a table with one row per game (by steam_appid).

    Every game of `summary` is kept, in the same order and with the same index, so a row
    click still finds its game. A game with no link gets None, never an empty text and
    never the text "None". `images` comes from game_images().
    """
    links = images[["steam_appid", *IMAGE_COLUMNS]].drop_duplicates("steam_appid")
    base = summary.drop(columns=[c for c in IMAGE_COLUMNS if c in summary.columns])
    out = base.merge(links, on="steam_appid", how="left")
    out.index = summary.index  # a left merge keeps the row order, but resets the index
    for column in IMAGE_COLUMNS:
        # A list and dtype=object, so pandas keeps real None values (it could turn an
        # all-None column into NaN).
        out[column] = pd.Series(
            [_link_or_none(value) for value in out[column]], index=out.index, dtype=object
        )
    return out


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


def period_summary(full, window, load_id):
    """The three numbers of the Total players cards for one chosen period.

    `full` is the series (total_history() or the history of one game), `window` is the part of
    it inside the chosen period (game_page.zoom_window()). players_now is always the newest
    run (it is now, so the period does not change it). high and low are the highest and the
    lowest of our hourly samples inside the window: the same points the chart draws, never
    Steam's real peak. A missing count is NaN (shown as 'no data'), a real 0 stays 0.
    """
    now = now_seconds(load_id)
    newest = full.loc[run_seconds(full["load_id"]) == now, "player_count"]
    counts = pd.to_numeric(window["player_count"], errors="coerce")
    nothing = float("nan")
    seconds = run_seconds(window["load_id"])
    has_count = counts.notna().any()
    return {
        "players_now": newest.iloc[0] if len(newest) else nothing,
        "now_at": now if len(newest) else nothing,
        "high": counts.max() if has_count else nothing,
        # the run of the highest and of the lowest (the first one if two runs are equal),
        # so a card can say when it happened and be checked against the chart
        "high_at": seconds[counts.idxmax()] if has_count else nothing,
        "low": counts.min() if has_count else nothing,
        "low_at": seconds[counts.idxmin()] if has_count else nothing,
    }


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