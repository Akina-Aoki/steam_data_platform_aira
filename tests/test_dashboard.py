"""Tests for dashboard/data.py with a fake connection (ticket A2)."""

from datetime import timedelta

import pandas as pd

import charts
import connection
import data
import fmt
import game_page
import story
import tab_games


class FakeConn:
    """Looks like st.connection: query() returns a fixed frame and remembers the call."""

    def __init__(self, df):
        self.df = df
        self.calls = []

    def query(self, sql, params=None, ttl=None):
        self.calls.append((sql, params, ttl))
        return self.df


def test_latest_run_has_lower_case_columns_and_sorts_as_number():
    conn = FakeConn(
        pd.DataFrame(
            {"LOAD_ID": ["1.5"], "SNAPSHOT_DATE": ["2026-12-09"], "SNAPSHOT_HOUR_LOCAL": [8]}
        )
    )
    df = data.latest_run(conn)
    assert list(df.columns) == ["load_id", "snapshot_date", "snapshot_hour_local"]
    assert "try_to_double(load_id) desc" in conn.calls[0][0]


def test_values_go_in_as_bind_parameters_and_results_are_cached():
    conn = FakeConn(pd.DataFrame({"GROUP_TYPE": [], "GROUP_VALUE": []}))
    data.portfolio(conn, "1796302825.2819839")
    data.genres(conn, "1796302825.2819839")
    data.games(conn, "1796302825.2819839")
    data.game_history(conn, 281990)
    for sql, params, ttl in conn.calls:
        assert "1796302825" not in sql and "281990" not in sql
        assert params
        assert ttl == data.TTL
    assert conn.calls[0][1] == ["1796302825.2819839"]
    assert conn.calls[3][1] == [281990]


def test_portfolio_price_bands_are_in_the_fixed_order():
    bands = ["Free", "40 and above", "No price", "Under 10", "20 to 39.99", "10 to 19.99"]
    conn = FakeConn(
        pd.DataFrame({"GROUP_TYPE": ["price_level"] * 6, "GROUP_VALUE": bands})
    )
    df = data.portfolio(conn, "1.0")
    assert list(df["group_value"]) == data.PRICE_ORDER


def test_portfolio_years_are_numbers_and_text_years_come_last():
    years = ["To be announced", "2021", "Coming soon", "2008", "2019"]
    conn = FakeConn(
        pd.DataFrame({"GROUP_TYPE": ["release_year"] * 5, "GROUP_VALUE": years})
    )
    df = data.portfolio(conn, "1.0")
    assert list(df["group_value"]) == [
        "2008", "2019", "2021", "Coming soon", "To be announced",
    ]


def test_run_started_is_the_stockholm_time_of_the_load_id():
    # The 14:00 scheduled run of 2026-12-03 (tracker, ticket O7).
    start = data.run_started("1796302825.2819839")
    assert (start.day, start.hour, start.minute) == (3, 14, 0)
    assert str(start.tz) == "Europe/Stockholm"



def test_add_run_time_gives_stockholm_wall_clock_time_per_run():
    df = pd.DataFrame({"load_id": ["1796299999.5", "1796302825.2819839"]})
    out = data.add_run_time(df)
    assert out["run_time"].iloc[1].hour == 14
    assert out["run_time"].iloc[1].tzinfo is None
    assert out["run_time"].is_monotonic_increasing


def test_a_missing_value_is_no_data_and_a_real_zero_stays_zero():
    assert fmt.pct_text(None) == "no data"
    assert fmt.pct_text(float("nan")) == "no data"
    assert fmt.pct_text(0.0) == "0.0%"
    assert fmt.count_text(None) == "no data"
    assert fmt.count_text(0) == "0"
    assert fmt.avg_text(0.0) == "0"
    assert fmt.discount_text(0) == "0%"


def test_price_text_separates_free_no_price_and_a_price():
    assert fmt.price_text(None, True) == "Free"
    assert fmt.price_text(None) == "no price"
    assert fmt.price_text(19.99) == "€19.99"


def test_change_text_is_none_when_missing_and_keeps_the_sign():
    assert fmt.change_text(None) is None
    assert fmt.change_text(-2984) == "-2,984"
    assert fmt.change_text(0.0, 1, " points") is None

def test_review_columns_keep_the_count_next_to_the_percent():
    df = pd.DataFrame(
        {
            "total_reviews": [3, None],
            "pct_positive": [100.0, None],
            "recent_total": [0, None],
            "pct_positive_recent": [None, None],
        }
    )
    cols = fmt.review_columns(df)
    assert list(cols) == ["Reviews", "% positive", "Reviews, 30 days", "% positive, 30 days"]
    assert list(cols["% positive"]) == ["100.0%", "no data"]
    assert list(cols["% positive, 30 days"]) == ["no data", "no data"]

    
def test_a_run_older_than_two_hours_is_stale():
    run = "1796302825.2819839"  # started 2026-12-03 14:00:25, Stockholm
    late = pd.Timestamp("2026-12-03 16:30", tz="Europe/Stockholm")
    soon = pd.Timestamp("2026-12-03 15:00", tz="Europe/Stockholm")
    assert data.is_stale(run, now=late)
    assert not data.is_stale(run, now=soon)


def test_age_text_is_plain_words():
    assert fmt.age_text(timedelta(minutes=45)) == "45 min"
    assert fmt.age_text(timedelta(hours=2, minutes=5)) == "2 h 5 min"
    assert fmt.age_text(timedelta(days=2, hours=3)) == "2 d 3 h"


def test_player_history_asks_from_a_day_up_to_now_with_bind_values():
    conn = FakeConn(pd.DataFrame({"STEAM_APPID": [1], "PLAYER_COUNT": [None]}))
    df = data.player_history(conn, pd.Timestamp("2026-12-13"), "1797246015.7436213")
    sql, params, ttl = conn.calls[0]
    assert params == ["2026-12-13", "1797246015.7436213"]
    assert "2026-12-13" not in sql and "1797246015" not in sql
    assert "try_to_double(load_id)" in sql
    assert ttl == data.TTL
    assert list(df.columns) == ["steam_appid", "player_count"]


def test_player_summary_has_now_24h_and_since_start_and_keeps_no_data_and_zero_apart():
    now = 1_800_000_000
    hour = 3600
    rows = [
        # (game, name, genres, seconds, players, hour of the count)
        (1, "A", "Strategy", now - 48 * hour, 500, 5),   # old high, outside the 24 hours
        (1, "A", "Strategy", now - 10 * hour, 300, 14),  # the high of the last 24 hours
        (1, "A", "Strategy", now, 100, 8),               # now
        (1, "A", "Strategy", now + hour, 999, 9),        # newer than now, ignored
        (2, "B", None, now - 5 * hour, 0, 9),            # a real zero
        (2, "B", None, now, None, None),                 # no count now
        (3, "C", None, now, None, None),                 # never a count
    ]
    df = pd.DataFrame(
        rows,
        columns=["steam_appid", "name", "genres_text", "seconds", "player_count",
                 "collected_hour_local"],
    )
    df["load_id"] = df["seconds"].astype(str) + ".5"
    df = df.drop(columns="seconds")

    out = data.player_summary(df, f"{now}.5").set_index("steam_appid")

    assert out.loc[1, "players_now"] == 100
    assert out.loc[1, "high_24h"] == 300
    assert out.loc[1, "high_since"] == 500
    assert out.loc[1, "now_hour"] == 8
    assert pd.isna(out.loc[2, "players_now"])  # no data stays no data
    assert out.loc[2, "high_24h"] == 0  # a real zero stays 0
    assert out.loc[2, "high_since"] == 0
    assert pd.isna(out.loc[3, "high_since"])


def test_add_segments_breaks_where_two_runs_are_more_than_90_minutes_apart():
    start = pd.Timestamp("2026-12-14 08:00")
    df = pd.DataFrame({"run_time": [start + timedelta(hours=h) for h in [0, 1, 2, 4, 5]]})
    out = charts.add_segments(df)
    assert list(out["segment"]) == [0, 0, 0, 1, 1]


def test_add_segments_counts_each_game_on_its_own():
    start = pd.Timestamp("2026-12-14 08:00")
    df = pd.DataFrame(
        {
            "game": ["A", "A", "A", "B", "B", "B"],
            "run_time": [start + timedelta(hours=h) for h in [0, 1, 3, 0, 1, 2]],
        }
    )
    out = charts.add_segments(df, by="game").sort_values(["game", "run_time"])
    assert list(out["segment"]) == [0, 0, 1, 0, 0, 0]


def test_line_chart_leaves_a_missing_value_out_as_a_gap_and_never_draws_a_zero():
    start = pd.Timestamp("2026-12-14 08:00")
    df = pd.DataFrame(
        {
            "run_time": [start + timedelta(hours=h) for h in range(4)],
            "player_count": [10, None, 30, 40],
        }
    )
    spec = charts.line_chart(df, "player_count", "Players").to_dict()
    rows = next(iter(spec["datasets"].values()))
    assert [r["player_count"] for r in rows] == [10, 30, 40]
    assert [r["segment"] for r in rows] == [0, 1, 1]


def test_most_played_headline_names_the_top_game_and_its_share_and_skips_no_data():
    summary = pd.DataFrame(
        {"name": ["A", "B", "C"], "players_now": [100, 300, None]}
    )
    assert story.most_played_headline(summary) == (
        "B has the most players now: 300, 75% of the 400 players in the 2 games with a count."
    )


def test_most_played_headline_with_no_count_or_only_zeros_never_invents_a_number():
    none = pd.DataFrame({"name": ["A"], "players_now": [None]})
    zeros = pd.DataFrame({"name": ["A", "B"], "players_now": [0, 0]})
    assert story.most_played_headline(none) == "No game has a player count in the newest run."
    assert "show 0 players" in story.most_played_headline(zeros)


def test_game_headline_has_players_against_the_24h_high_and_counts_next_to_percents():
    row = {
        "name": "Stellaris", "players_now": 7677, "high_24h": 8725,
        "pct_positive": 85.2, "total_reviews": 140998,
        "pct_positive_recent": 45.5, "recent_total": 1152,
    }
    assert story.game_headline(row) == (
        "Stellaris has 7,677 players now, 12% below its 24 h high. "
        "Reviews: 85.2% positive over all time (140,998 reviews), "
        "45.5% in the last 30 days (1,152 reviews)."
    )


def test_game_headline_says_no_data_and_does_not_show_a_zero_for_missing_values():
    row = {
        "name": "Afterworld", "players_now": None, "high_24h": None,
        "pct_positive": None, "total_reviews": None,
        "pct_positive_recent": None, "recent_total": None,
    }
    assert story.game_headline(row) == (
        "Afterworld has no player count in the newest run. No review data."
    )


def test_game_headline_at_the_high_and_without_recent_reviews():
    row = {
        "name": "A", "players_now": 50, "high_24h": 50,
        "pct_positive": 90.0, "total_reviews": 10,
        "pct_positive_recent": None, "recent_total": None,
    }
    assert story.game_headline(row) == (
        "A has 50 players now, at its 24 h high. "
        "Reviews: 90.0% positive over all time (10 reviews)."
    )


def test_a_change_of_zero_shows_no_arrow_and_the_caption_says_so():
    assert fmt.change_text(0) is None
    assert fmt.change_text(0.04, 1) is None  # rounds to 0.0
    assert fmt.change_caption(0.0, 1) == " (no change since the previous run)"
    assert fmt.change_caption(None) == " (no change data)"
    assert fmt.change_caption(-373) == " (change since the previous run)"


def test_hour_text_needs_a_player_count():
    assert fmt.hour_text(8, 7677) == "counted at hour 8"
    assert fmt.hour_text(8, None) == "no player data"
    assert fmt.hour_text(None, 5) == "no player data"
    assert fmt.hour_text(8, 0) == "counted at hour 8"  # a real zero still has an hour


def test_ranking_table_ranks_by_players_now_and_leaves_out_games_with_no_count():
    summary = pd.DataFrame(
        {
            "name": ["B", "A", "C", "D"],
            "genres_text": ["X", None, "Y", "Z"],
            "players_now": [10, 300, None, 0],
            "high_24h": [20, 300, None, 5],
            "high_since": [50, 400, None, 5],
            "now_hour": [8, 8, None, 8],
        }
    )
    table = tab_games.ranking_table(summary)
    assert list(table["Game"]) == ["A", "B", "D"]  # C has no count and is not ranked
    assert list(table["Rank"]) == [1, 2, 3]
    assert list(table["Players now"]) == ["300", "10", "0"]  # a real 0 is ranked, last
    assert table.loc[table["Game"] == "A", "Genres"].iloc[0] == "no data"


def test_genre_options_lists_each_genre_once_in_order():
    summary = pd.DataFrame({"genres_text": ["Simulation, Strategy", None, "RPG, Strategy"]})
    assert tab_games.genre_options(summary) == ["RPG", "Simulation", "Strategy"]


def test_filter_genres_keeps_a_game_once_and_nothing_chosen_keeps_all():
    summary = pd.DataFrame(
        {"name": ["A", "B", "C"], "genres_text": ["Simulation, Strategy", "RPG", None]}
    )
    both = tab_games.filter_genres(summary, ["Simulation", "Strategy"])
    assert list(both["name"]) == ["A"]  # matches two chosen genres, still one row
    assert list(tab_games.filter_genres(summary, ["RPG"])["name"]) == ["B"]
    assert list(tab_games.filter_genres(summary, [])["name"]) == ["A", "B", "C"]


def test_window_high_looks_only_at_the_window_and_ignores_newer_runs():
    rows = [
        # (game, load_id, day, hour of the count, players)
        (1, "1000.5", "2026-12-13", 9, 100),
        (1, "2000.5", "2026-12-13", 20, 300),
        (1, "3000.5", "2026-12-14", 20, 200),
        (1, "9000.5", "2026-12-14", 21, 999),  # newer than now
        (2, "3000.5", "2026-12-14", 20, None),
    ]
    df = pd.DataFrame(
        rows,
        columns=["steam_appid", "load_id", "snapshot_date", "collected_hour_local",
                 "player_count"],
    )
    on_day = data.window_high(df, "3000.5", day="2026-12-13")
    assert on_day[1] == 300
    assert 2 not in on_day.index  # no run that day: no data, not 0
    evening = data.window_high(df, "3000.5", hours=(18, 23))
    assert evening[1] == 300  # 999 is a newer run and is left out
    assert pd.isna(evening[2])  # a run exists, but with no count
    assert data.window_high(df, "3000.5", hours=(0, 12))[1] == 100


def test_highest_headline_names_the_top_game_in_the_window():
    summary = pd.DataFrame({"name": ["A", "B"], "high_window": [300, None]})
    assert story.highest_headline(summary, "high_window", "on 2026-12-13") == (
        "A had the highest count on 2026-12-13: 300 players."
    )
    none = pd.DataFrame({"name": ["A"], "high_window": [None]})
    assert story.highest_headline(none, "high_window", "on 2026-12-13") == (
        "No game has a player count on 2026-12-13."
    )


def test_ranking_table_can_rank_by_a_window_and_keeps_missing_numbers_missing():
    summary = pd.DataFrame(
        {
            "name": ["A", "B", "C"],
            "genres_text": ["X", "Y", "Z"],
            "players_now": [10, None, 5],
            "high_24h": [20, 50, None],
            "high_since": [30, 60, None],
            "now_hour": [8, None, 8],
            "high_window": [100, 400, None],
        }
    )
    table = tab_games.ranking_table(summary, "high_window")
    assert list(table["Game"]) == ["B", "A"]  # C has no count in the window
    assert list(table["Highest in window"]) == ["400", "100"]
    assert table.loc[table["Game"] == "B", "Players now"].iloc[0] == "no data"  # not 0


def test_game_row_joins_the_player_numbers_and_the_review_numbers_of_one_game():
    summary = pd.DataFrame(
        {"steam_appid": [1, 2], "name": ["A", "B"], "players_now": [10, 20], "high_24h": [30, 40]}
    )
    games = pd.DataFrame(
        {
            "steam_appid": [1, 2],
            "pct_positive": [80.0, 90.0],
            "total_reviews": [100, 200],
            "pct_positive_recent": [70.0, None],
            "recent_total": [5, 6],
        }
    )
    row = tab_games.game_row(summary, games, 2)
    assert row["name"] == "B"
    assert pd.isna(row["pct_positive_recent"])
    assert story.game_headline(row) == (
        "B has 20 players now, 50% below its 24 h high. "
        "Reviews: 90.0% positive over all time (200 reviews)."
    )


def test_plain_says_no_data_and_escapes_the_dollar_sign():
    assert fmt.plain(None) == "no data"
    assert fmt.plain("costs $5 or $10") == "costs \\$5 or \\$10"


def test_game_profile_asks_with_a_bind_value():
    conn = FakeConn(pd.DataFrame({"STEAM_APPID": [281990], "WEBSITE": [None]}))
    df = data.game_profile(conn, 281990)
    sql, params, _ttl = conn.calls[0]
    assert params == [281990]
    assert "281990" not in sql
    assert list(df.columns) == ["steam_appid", "website"]


def test_info_lines_have_the_app_id_and_say_no_data_for_what_is_missing():
    profile = {"categories_text": None}
    lines = game_page.info_lines(profile, "Strategy", 281990, "1797231642.6827362")
    assert lines == [
        ("App ID", "281990"),
        ("Genres", "Strategy"),
        ("Categories", "no data"),
        ("Last record update", "2026-12-14 08:00 (Stockholm time)"),
    ]
    assert game_page.store_url(281990) == "https://store.steampowered.com/app/281990"


def test_player_cards_show_the_numbers_and_say_no_data_for_a_missing_count():
    row = {"players_now": 7984, "now_hour": 11, "high_24h": 15229, "high_since": 15229}
    cards = game_page.player_cards(row)
    assert cards[0] == ("Players now", "7,984", "counted at hour 11")
    assert cards[1][1] == "15,229"
    none = {"players_now": None, "now_hour": None, "high_24h": None, "high_since": None}
    cards = game_page.player_cards(none)
    assert cards[0] == ("Players now", "no data", "no player data")
    assert cards[2][1] == "no data"


def test_zoom_window_keeps_the_last_hours_before_now_and_none_keeps_all_up_to_now():
    now = 1_800_000_000
    df = pd.DataFrame(
        {
            "load_id": [f"{now - h * 3600}.5" for h in (100, 10, 0, -1)],  # -1 is a newer run
            "player_count": [1, 2, 3, 4],
        }
    )
    assert list(game_page.zoom_window(df, f"{now}.5", 48)["player_count"]) == [2, 3]
    assert list(game_page.zoom_window(df, f"{now}.5", None)["player_count"]) == [1, 2, 3]


def test_the_newest_run_is_found_when_its_id_has_seven_decimals():
    """2026-12-14: float() and pd.to_numeric read this id with a different last digit,
    so the newest run was not equal to itself and 'players now' was empty."""
    load_id = "1797246015.7436213"
    df = pd.DataFrame(
        {
            "steam_appid": [1],
            "name": ["Stellaris"],
            "genres_text": ["Strategy"],
            "load_id": [load_id],
            "player_count": [8500],
            "collected_hour_local": [12],
        }
    )
    assert data.player_summary(df, load_id).loc[0, "players_now"] == 8500
    assert len(game_page.zoom_window(df, load_id, 48)) == 1
    assert len(data.window_high(df, load_id)) == 1


class FakeRaw:
    """Looks like the Snowflake connection: cursor().execute(...) then fetch_pandas_all()."""

    def __init__(self):
        self.calls = []

    def cursor(self):
        return self

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def fetch_pandas_all(self):
        return pd.DataFrame({"value": [self.calls[-1][1][0]]})


def test_connection_keeps_the_query_values_in_the_cache_key():
    """Streamlit 1.52.2 cached by the SQL text only: every game got the first game's card."""
    raw = FakeRaw()
    conn = connection.Connection(raw)
    sql = "select ? as value  -- test of the cache key"
    first = conn.query(sql, params=[1])
    second = conn.query(sql, params=[2])
    again = conn.query(sql, params=[1])
    assert list(first["value"]) == [1]
    assert list(second["value"]) == [2]  # not the first result again
    assert list(again["value"]) == [1]
    assert len(raw.calls) == 2  # the same sql and values are asked once