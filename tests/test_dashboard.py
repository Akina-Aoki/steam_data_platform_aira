"""Tests for dashboard/data.py with a fake connection (ticket A2)."""

from datetime import timedelta

import pandas as pd

import charts
import connection
import data
import fmt
import game_page
import scroll
import style
import tab_games
import tab_genres
from theme import (
    ACCENT,
    BAD,
    BLUE,
    DESCRIPTION,
    GOOD,
    HIGHEST_ALL,
    LAST_24H,
    PAGE_ID,
    SOFT,
)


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
    conn = FakeConn(pd.DataFrame({"GENRE": [], "GAME_COUNT": []}))
    data.genres(conn, "1796302825.2819839")
    data.games(conn, "1796302825.2819839")
    data.game_profile(conn, 281990)
    for sql, params, ttl in conn.calls:
        assert "1796302825" not in sql and "281990" not in sql
        assert params
        assert ttl == data.TTL
    assert conn.calls[0][1] == ["1796302825.2819839"]
    assert conn.calls[2][1] == [281990]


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


def test_price_text_separates_free_no_price_and_a_price():
    assert fmt.price_text(None, True) == "Free"
    assert fmt.price_text(None) == "no price"
    assert fmt.price_text(19.99) == "€19.99"


def test_release_text_gives_the_year_the_store_text_or_no_data():
    assert fmt.release_text(2017, "17 Jan, 2017") == "2017"
    assert fmt.release_text(2017.0, None) == "2017"  # pandas makes the year a float
    assert fmt.release_text(None, "Coming soon") == "Coming soon"
    assert fmt.release_text(float("nan"), "To be announced") == "To be announced"
    assert fmt.release_text(None, None) == "no data"
    assert fmt.release_text(float("nan"), float("nan")) == "no data"
    assert fmt.release_text(None, "  ") == "no data"  # an empty text is no data too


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


def test_value_options_lists_each_value_once_in_order():
    summary = pd.DataFrame({"genres_text": ["Simulation, Strategy", None, "RPG, Strategy"]})
    assert tab_games.value_options(summary, "genres_text") == ["RPG", "Simulation", "Strategy"]


def test_filter_values_keeps_a_game_once_and_nothing_chosen_keeps_all():
    summary = pd.DataFrame(
        {"name": ["A", "B", "C"], "genres_text": ["Simulation, Strategy", "RPG", None]}
    )
    both = tab_games.filter_values(summary, "genres_text", ["Simulation", "Strategy"])
    assert list(both["name"]) == ["A"]  # matches two chosen genres, still one row
    assert list(tab_games.filter_values(summary, "genres_text", ["RPG"])["name"]) == ["B"]
    assert list(tab_games.filter_values(summary, "genres_text", [])["name"]) == ["A", "B", "C"]


def test_genre_and_category_filters_work_together_and_a_game_must_match_both():
    summary = pd.DataFrame(
        {
            "name": ["A", "B", "C"],
            "genres_text": ["Strategy", "Strategy", "RPG"],
            "categories_text": ["Single-player, Co-op", "Single-player", "Co-op"],
        }
    )
    strategy = tab_games.filter_values(summary, "genres_text", ["Strategy"])
    both = tab_games.filter_values(strategy, "categories_text", ["Co-op"])
    assert list(both["name"]) == ["A"]
    only_coop = tab_games.filter_values(summary, "categories_text", ["Co-op"])
    assert list(only_coop["name"]) == ["A", "C"]


def test_ranking_table_can_rank_by_the_highest_and_keeps_missing_numbers_missing():
    summary = pd.DataFrame(
        {
            "name": ["A", "B", "C"],
            "genres_text": ["X", "Y", "Z"],
            "players_now": [10, None, 5],
            "high_24h": [20, 50, None],
            "high_since": [30, 60, None],
            "now_hour": [8, None, 8],
        }
    )
    table = tab_games.ranking_table(summary, "high_since")
    assert list(table["Game"]) == ["B", "A"]  # C has no count at all
    assert list(table[HIGHEST_ALL]) == ["60", "30"]
    assert list(table[LAST_24H]) == ["50", "20"]
    assert table.loc[table["Game"] == "B", "Players now"].iloc[0] == "no data"  # not 0
    assert "Highest in window" not in table.columns


def test_game_row_joins_the_player_numbers_and_the_review_numbers_of_one_game():
    summary = pd.DataFrame(
        {"steam_appid": [1, 2], "name": ["A", "B"], "players_now": [10, 20], "high_24h": [30, 40]}
    )
    games = pd.DataFrame(
        {
            "steam_appid": [1, 2],
            "price_initial": [10.0, 20.0],
            "price_final": [10.0, 15.0],
            "discount_percent": [0, 25],
            "is_free": [False, False],
            "coming_soon": [False, False],
            "pct_positive": [80.0, 90.0],
            "pct_positive_change": [0.0, 0.5],
            "total_reviews": [100, 200],
            "pct_positive_recent": [70.0, None],
            "recent_total": [5, 6],
        }
    )
    row = tab_games.game_row(summary, games, 2)
    assert row["name"] == "B"
    assert row["price_final"] == 15.0
    assert pd.isna(row["pct_positive_recent"])
    assert row["players_now"] == 20
    assert row["pct_positive"] == 90.0
    assert row["total_reviews"] == 200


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


def test_about_lists_values_as_pills_and_says_no_data_for_what_is_missing():
    assert game_page.split_values("Single-player, Co-op") == ["Single-player", "Co-op"]
    assert game_page.split_values(None) == []
    assert game_page.split_values("") == []
    lists = game_page.value_lists({"categories_text": None}, "Strategy")
    assert lists == [("Genres", ["Strategy"]), ("Categories", [])]
    assert game_page.store_url(281990) == "https://store.steampowered.com/app/281990"
    assert "no data" in game_page.pills_html("Categories", [], "#000", "#fff")


def test_fact_tiles_show_price_released_and_app_id():
    year = {"release_year": 2016.0, "release_date_text": "9 May, 2016"}
    assert game_page.fact_tiles("€49.99", 281990, year) == [
        ("Price", "€49.99"),
        ("Released", "2016"),
        ("App ID", "281990"),
    ]
    # A game that is not out shows the store text, never a year.
    soon = {"release_year": float("nan"), "release_date_text": "Coming soon"}
    assert game_page.fact_tiles("no price", 1, soon)[1] == ("Released", "Coming soon")
    # No date at all, or a game with no profile row: no data, never 0.
    nothing = {"release_year": None, "release_date_text": None}
    assert game_page.fact_tiles("no price", 1, nothing)[1] == ("Released", "no data")
    assert game_page.fact_tiles("no price", 1, {})[1] == ("Released", "no data")
    # The tile text is HTML-safe like the other tiles.
    tile = game_page.tile_html("Released", "<b>2016</b>", "#000")
    assert "<b>2016</b>" not in tile
    assert "&lt;b&gt;2016&lt;/b&gt;" in tile


def test_game_profile_reads_the_release_columns():
    conn = FakeConn(pd.DataFrame({"STEAM_APPID": [281990]}))
    data.game_profile(conn, 281990)
    sql, _params, _ttl = conn.calls[0]
    assert "release_year" in sql
    assert "release_date_text" in sql


def test_html_text_is_escaped_so_a_game_name_cannot_break_the_page():
    assert game_page.safe("<b>A & B</b> costs $5") == "&lt;b&gt;A &amp; B&lt;/b&gt; costs &#36;5"
    pills = game_page.pills_html("Genres", ["<i>x</i>"], "#000", "#fff")
    assert "<i>x</i>" not in pills
    assert "&lt;i&gt;x&lt;/i&gt;" in pills


def test_description_is_four_bullets_one_sentence_each():
    assert len(DESCRIPTION) == 4
    assert all(sentence.endswith((".", "?")) for sentence in DESCRIPTION)


def test_css_draws_the_hero_with_css_only_and_respects_reduced_motion():
    css = style.css()
    assert ".st-key-hero" in css and ".st-key-game_box" in css
    assert css.count("data:image/svg+xml") == 4  # invaders and a heart, no image file
    assert "prefers-reduced-motion" in css
    assert "<script" not in css
    assert "url(http" not in css and 'url("http' not in css  # no picture is loaded from a server


def test_sprite_has_one_square_per_pixel():
    url = style.sprite(["#.#", ".#."], "#fff")
    assert url.startswith('url("data:image/svg+xml,')
    assert url.count("%3Crect") == 3  # three '#' in the art
    assert "%23fff" in url  # the colour is encoded, a raw # would end the url


def test_css_colours_the_title_and_each_number_card():
    css = style.css()
    assert f"h1#{PAGE_ID}" in css
    assert ACCENT in css
    for key in game_page.CARD_KEYS:  # the container keys of the cards have a rule
        assert f".st-key-{key}" in css
    assert "__" not in css  # every placeholder is filled


def test_player_cards_show_the_numbers_and_say_no_data_for_a_missing_count():
    row = {"players_now": 7984, "now_hour": 11, "high_24h": 15229, "high_since": 15229}
    cards = game_page.player_cards(row)
    assert [card[0] for card in cards] == ["Players now", LAST_24H, HIGHEST_ALL]
    assert cards[0][1] == "7,984"
    assert cards[1][1] == "15,229"
    assert "not Steam's all-time peak" in cards[2][2]  # the honest note is a hover text
    none = {"players_now": None, "now_hour": None, "high_24h": None, "high_since": None}
    cards = game_page.player_cards(none)
    assert cards[0][1] == "no data"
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


def test_game_categories_reads_every_game_and_lower_cases_the_columns():
    conn = FakeConn(
        pd.DataFrame({"STEAM_APPID": [1, 2], "CATEGORIES_TEXT": ["Single-player, Co-op", None]})
    )
    df = data.game_categories(conn)
    sql, params, ttl = conn.calls[0]
    assert "MART_GAME_PROFILE" in sql
    assert params is None
    assert ttl == data.TTL
    assert list(df.columns) == ["steam_appid", "categories_text"]
    assert df["categories_text"].isna().tolist() == [False, True]


def test_with_categories_adds_the_text_and_keeps_a_game_that_has_none():
    summary = pd.DataFrame({"steam_appid": [1, 2, 3], "name": ["A", "B", "C"]})
    categories = pd.DataFrame({"steam_appid": [1, 2], "categories_text": ["Co-op", None]})
    out = data.with_categories(summary, categories)
    assert list(out["name"]) == ["A", "B", "C"]
    assert out["categories_text"].iloc[0] == "Co-op"
    assert out["categories_text"].iloc[1:].isna().all()


def _history(rows):
    return pd.DataFrame(
        rows, columns=["steam_appid", "load_id", "player_count", "collected_hour_local"]
    )


def test_total_history_adds_up_inside_one_run_and_never_across_runs():
    history = _history(
        [
            (1, "100.5", 10, 8), (2, "100.5", 5, 8),
            (1, "200.5", 20, 9), (2, "200.5", 7, 9),
        ]
    )
    out = data.total_history(history, [1, 2])
    assert list(out["player_count"]) == [15, 27]
    assert list(out["games_counted"]) == [2, 2]
    assert set(out["steam_appid"]) == {0}


def test_total_history_missing_is_no_data_a_zero_stays_and_the_filter_is_respected():
    history = _history(
        [
            (1, "100.5", None, 8), (2, "100.5", None, 8),  # no game has a count: a gap
            (1, "200.5", 0, 9), (2, "200.5", None, 9),     # a real zero
            (3, "200.5", 50, 9),                           # not in the filter
        ]
    )
    out = data.total_history(history, [1, 2])
    assert pd.isna(out["player_count"].iloc[0])  # a gap, not 0
    assert out["player_count"].iloc[1] == 0
    assert list(out["games_counted"]) == [0, 1]


def test_total_history_works_with_player_summary_for_the_cards():
    now = 1_800_000_000
    hour = 3600
    history = _history(
        [
            (1, f"{now - 2 * hour}.5", 100, 8), (2, f"{now - 2 * hour}.5", 50, 8),
            (1, f"{now}.5", 10, 10), (2, f"{now}.5", 20, 10),
        ]
    )
    total = data.total_history(history, [1, 2])
    row = data.player_summary(total, f"{now}.5").iloc[0]
    assert row["players_now"] == 30
    assert row["high_24h"] == 150  # the highest hourly total, not the sum of single highs
    assert row["high_since"] == 150


def test_total_history_with_the_real_id_is_found_as_now():
    load_id = "1797246015.7436213"
    history = _history([(1, load_id, 8500, 12), (2, load_id, 500, 12)])
    row = data.player_summary(data.total_history(history, [1, 2]), load_id).iloc[0]
    assert row["players_now"] == 9000


def test_the_names_of_the_highs_are_the_same_on_the_cards_and_in_the_table():
    row = {"players_now": 1, "now_hour": 1, "high_24h": 1, "high_since": 1}
    cards = game_page.player_cards(row)
    assert (cards[1][0], cards[2][0]) == (LAST_24H, HIGHEST_ALL)
    summary = pd.DataFrame(
        {
            "name": ["A"], "genres_text": ["X"], "players_now": [1], "high_24h": [1],
            "high_since": [1], "now_hour": [1],
        }
    )
    table = tab_games.ranking_table(summary)
    assert LAST_24H in table.columns and HIGHEST_ALL in table.columns
    assert list(tab_games.RANK_BY) == ["Players now", LAST_24H, HIGHEST_ALL]


def test_player_bars_say_no_data_and_never_draw_a_zero_for_a_missing_count():
    row = {"players_now": None, "high_24h": 36864, "high_since": 46254}
    rows = game_page.player_bars(row)
    assert rows[0] == ("Playing now", 0, "no data")  # empty bar, the words say why
    assert rows[1] == (LAST_24H, 36864.0, "36,864")
    assert rows[2][2] == "46,254"


def test_number_bars_has_one_bar_and_one_number_per_row_in_the_given_order():
    spec = charts.number_bars([("A", 10.0, "10"), ("B", 0, "no data")]).to_dict()
    rows = next(iter(spec["datasets"].values()))
    assert [r["text"] for r in rows] == ["10", "no data"]
    assert spec["layer"][0]["encoding"]["y"]["sort"] == ["A", "B"]


def test_game_count_bars_stack_released_and_coming_soon_with_a_legend_and_a_hover_band():
    tips = ("Strategy · 65 games", "63 games", "2 games")
    rows = [
        ("Strategy", 63.0, 2.0, "normal", tips),
        ("Racing", 1.0, 0.0, "few", ("Racing · 1 game", "1 game", "0 games")),
    ]
    spec = charts.game_count_bars(rows, ("Genre", "Released", "Coming soon")).to_dict()
    bars, hover = spec["layer"]  # no text layer: the numbers are in the tooltip
    assert bars["encoding"]["y"]["sort"] == ["Strategy", "Racing"]
    assert bars["encoding"]["x"].get("axis") is None  # no axis, so no tick every 2 games
    assert bars["encoding"]["opacity"]["scale"]["domain"] == ["normal", "few"]
    assert bars["encoding"]["color"]["scale"]["range"] == [BLUE, SOFT]
    assert bars["encoding"]["color"]["legend"]["orient"] == "top"
    datasets = list(spec["datasets"].values())
    parts = next(d for d in datasets if d and "part" in d[0])
    assert len(parts) == 4  # two parts for each genre
    band = next(d for d in datasets if d and "hit_end" in d[0])
    assert band[1]["tip_2"] == "0 games"  # Racing can be hovered, it has no coming soon games
    assert [t["title"] for t in hover["encoding"]["tooltip"]] == ["Genre", "Released", "Coming soon"]

def test_games_text_says_one_game_and_keeps_a_real_zero():
    assert fmt.games_text(1) == "1 game"
    assert fmt.games_text(65) == "65 games"
    assert fmt.games_text(0) == "0 games"
    assert fmt.games_text(None) == "no data"


def genres_frame():
    """Four genres: a big one, a medium one with the best %, a small one with 100%, no data."""
    return pd.DataFrame(
        {
            "genre": ["Strategy", "RPG", "Casual", "Racing"],
            "game_count": [65, 25, 3, 1],
            "coming_soon_games": [2, 0, 0, 0],
            "pct_positive": [86.3, 90.0, 100.0, None],
            "players_total": [68341, 12811, 2771, 0],
        }
    )


def test_size_rows_split_coming_soon_and_put_the_counts_in_the_tooltip():
    rows = tab_genres.size_rows(genres_frame())
    few = " · few games, read with care"
    assert rows[0] == (
        "Strategy", 63.0, 2.0, "normal", ("Strategy · 65 games", "63 games", "2 games")
    )
    assert rows[1][3:] == ("normal", ("RPG · 25 games", "25 games", "0 games"))
    assert rows[2] == ("Casual", 3.0, 0.0, "few", (f"Casual · 3 games{few}", "3 games", "0 games"))
    assert rows[3][4][0] == f"Racing · 1 game{few}"  # a game, not a total

def test_sort_genres_puts_small_genres_last_whatever_the_sort():
    part = genres_frame()
    assert list(tab_genres.sort_genres(part, "Games")["genre"]) == [
        "Strategy", "RPG", "Casual", "Racing",
    ]
    # RPG has the best % among the big genres. Casual has 100% but is small, so it stays last.
    by_pct = tab_genres.sort_genres(part, "% positive")
    assert list(by_pct["genre"]) == ["RPG", "Strategy", "Casual", "Racing"]
    # A real 0 is sorted as 0, and a missing value comes last of its group.
    by_players = tab_genres.sort_genres(part, "Players now")
    assert list(by_players["genre"]) == ["Strategy", "RPG", "Casual", "Racing"]


def test_sort_genres_sorts_a_missing_value_last_inside_its_group_and_ties_by_name():
    part = pd.DataFrame(
        {
            "genre": ["B", "A", "C"],
            "game_count": [10, 10, 10],
            "pct_positive": [None, 80.0, 80.0],
            "players_total": [1, 1, 1],
        }
    )
    by_pct = tab_genres.sort_genres(part, "% positive")
    assert list(by_pct["genre"]) == ["A", "C", "B"]  # tie by name, the missing value last


def test_genre_table_says_no_data_for_a_missing_value_and_keeps_a_real_zero():
    part = pd.DataFrame(
        {
            "genre": ["Racing", "Massively Multiplayer"],
            "game_count": [2, 1],
            "coming_soon_games": [0, 0],
            "total_reviews": [100, 0],
            "pct_positive": [80.0, None],
            "recent_total": [10, 0],
            "pct_positive_recent": [70.0, None],
            "games_with_player_data": [2, 0],
            "avg_player_count": [0.0, None],
        }
    )
    table = tab_genres.genre_table(part)
    assert list(table["Genre"]) == ["Racing", "Massively Multiplayer"]
    assert list(table["Average players"]) == ["0", "no data"]  # a real 0, then no data
    assert list(table["% positive"]) == ["80.0%", "no data"]
    assert list(table["Reviews"]) == ["100", "0"]


def player_genres_frame():
    """A big genre with one game that carries it, a small genre with a real 0, one with no data."""
    return pd.DataFrame(
        {
            "genre": ["RPG", "Racing", "Massively Multiplayer"],
            "game_count": [25, 1, 1],
            "games_with_player_data": [24, 1, 0],
            "avg_player_count": [534.0, 0.0, None],
            "players_total": [12811.0, 0.0, None],
        }
    )


def test_top_game_shares_count_a_game_once_in_each_genre_and_never_make_a_zero_share():
    games = pd.DataFrame(
        {
            "name": ["A", "B", "C", "D", "E"],
            "genres_text": ["RPG, Strategy", "RPG", "Strategy", "Racing", "Casual"],
            "player_count": [900, 100, 100, 0, None],
        }
    )
    part = pd.DataFrame({"genre": ["RPG", "Strategy", "Racing", "Casual", "Other"]})
    shares = tab_genres.top_game_shares(games, part)
    assert shares["RPG"] == 90.0 and shares["Strategy"] == 90.0  # A is in both genres
    assert shares["Racing"] is None  # 0 players: no share, not 0%
    assert shares["Casual"] is None  # no player count at all
    assert shares["Other"] is None  # no game


def test_average_rows_put_the_numbers_in_the_tooltip_and_no_data_is_not_0():
    shares = {"RPG": 82.3, "Racing": None, "Massively Multiplayer": None}
    rows = tab_genres.average_rows(player_genres_frame(), shares)
    assert rows[0] == (
        "RPG", 534.0, "normal", ("RPG · 25 games", "534", "82% of the genre's players")
    )
    few = " · few games, read with care"
    assert rows[1] == (  # a real 0 stays 0, and a small genre shows no top game
        "Racing", 0.0, "few", (f"Racing · 1 game{few}", "0", "not shown for few games")
    )
    assert rows[2] == (
        "Massively Multiplayer",
        0.0,
        "few",
        (f"Massively Multiplayer · 1 game{few}", "no data", "no data"),
    )
    # A big genre with 0 players has no share (never 0%).
    big_zero = player_genres_frame().assign(game_count=[25, 10, 1])
    assert tab_genres.average_rows(big_zero, {"Racing": None})[1][3][2] == "no players now"


def test_players_now_rows_put_the_games_with_a_count_in_the_tooltip():
    rows = tab_genres.players_now_rows(player_genres_frame())
    few = " · few games, read with care"
    assert rows[0] == ("RPG", 12811.0, "normal", ("RPG · 25 games", "12,811", "24 of 25 games"))
    assert rows[1] == ("Racing", 0.0, "few", (f"Racing · 1 game{few}", "0", "1 of 1 game"))
    assert rows[2] == (
        "Massively Multiplayer",
        0.0,
        "few",
        (f"Massively Multiplayer · 1 game{few}", "no data", "0 of 1 game"),
    )


def test_tooltip_texts_keep_the_count_next_to_the_percent_and_say_no_data():
    assert fmt.positive_text(86.3, 1167077) == "86.3% positive (1,167,077 reviews)"
    assert fmt.positive_text(None, 0) == "no data (0 reviews)"
    assert fmt.change_text(84.6, 47.0) == "37.6 points lower"
    assert fmt.change_text(70.0, 80.0) == "10.0 points higher"
    assert fmt.change_text(70.0, 70.0) == "no change"
    assert fmt.change_text(70.0, None) == "no data"
    assert fmt.genre_tip("RPG", 25, False) == "RPG · 25 games"
    assert fmt.genre_tip("Casual", 3, True) == "Casual · 3 games · few games, read with care"


def test_good_to_know_has_four_short_lines_with_the_date_and_the_small_genre_rule():
    lines = fmt.good_to_know(pd.Timestamp("2026-12-13"), 4)
    assert len(lines) == 4
    assert "2026-12-13" in lines[0]
    assert "fewer than 4 games" in lines[2]
    assert "sales" in lines[3]


def test_value_bars_have_one_colour_no_text_and_a_hover_band_over_every_row():
    rows = [("A", 534.0, "normal", ("t0", "t1")), ("B", 0.0, "few", ("u0", "u1"))]
    spec = charts.value_bars(rows, BLUE, ("Genre", "Number")).to_dict()
    bars, hover = spec["layer"]  # two layers: no text layer any more
    end = 534.0 * 1.05
    assert bars["mark"]["color"] == BLUE
    assert bars["encoding"]["x"]["scale"]["domain"] == [0, end]
    assert bars["encoding"]["y"]["sort"] == ["A", "B"]
    assert bars["encoding"]["opacity"]["scale"]["domain"] == ["normal", "few"]
    tooltip = hover["encoding"]["tooltip"]
    assert [t["title"] for t in tooltip] == ["Genre", "Number"]
    assert [t["field"] for t in tooltip] == ["tip_0", "tip_1"]
    band = next(d for d in spec["datasets"].values() if "hit_end" in d[0])
    assert len(band) == 2  # the empty bar of B can be hovered too
    assert band[1]["tip_1"] == "u1" and band[0]["hit_end"] == end


def test_blocks_filled_rounds_half_up_and_no_data_is_an_empty_bar():
    assert fmt.blocks_filled(86.3, 10) == 9
    assert fmt.blocks_filled(62.7, 10) == 6
    assert fmt.blocks_filled(4.2, 10) == 0
    assert fmt.blocks_filled(95.0, 10) == 10
    assert fmt.blocks_filled(100.0, 10) == 10
    assert fmt.blocks_filled(None, 10) == 0  # no data: an empty bar, the text says no data


def test_change_direction_and_range_text_follow_the_same_rounding_as_the_points():
    assert fmt.change_direction(86.3, 62.7) == "lower"
    assert fmt.change_direction(70.0, 80.0) == "higher"
    assert fmt.change_direction(70.0, 70.04) == "same"  # 0.0 points once rounded
    assert fmt.change_direction(70.0, None) == "none"
    assert fmt.change_text(70.0, 70.04) == "no change"
    assert fmt.change_range_text(86.3, 62.7) == "86.3% \u2192 62.7%"
    assert fmt.change_range_text(None, 62.7) == "no data"


def sheet_frame():
    return pd.DataFrame(
        {
            "genre": ["Strategy", "Racing", "Massively Multiplayer", "<b>X</b>"],
            "game_count": [65, 1, 1, 12],
            "pct_positive": [86.3, 61.0, None, 80.0],
            "pct_positive_recent": [62.7, 4.2, None, 85.0],
            "total_reviews": [1167077, 40, 0, 10],
            "recent_total": [14968, 24, 0, 5],
        }
    )


def sheet_of(index, few=False):
    return tab_genres.stat_sheet_html(next(sheet_frame().iloc[[index]].itertuples()), few)


def test_stat_sheet_has_a_health_bar_and_the_count_for_both_periods_and_the_change():
    html = sheet_of(0)
    assert "Strategy \u00b7 65 games" in html
    assert "86.3% positive (1,167,077 reviews)" in html
    assert "62.7% positive (14,968 reviews)" in html
    assert "Change: 86.3% \u2192 62.7%" in html and "23.6 points lower" in html
    assert "sheet-change sheet-lower" in html
    all_time, recent = html.split("sheet-blocks sheet-")[1:3]
    assert all_time.count("class='on'") == 9 and recent.count("class='on'") == 6
    assert all_time.count("<i") == 10  # ten blocks, full or empty


def test_stat_sheet_marks_a_small_genre_and_shows_a_higher_change_in_the_other_colour():
    html = sheet_of(1, few=True)
    assert "Racing \u00b7 1 game \u00b7 few games, read with care" in html
    assert recent_blocks(html) == 0  # 4.2% fills no block, and the number is still written
    assert "4.2% positive (24 reviews)" in html
    assert "sheet-change sheet-higher" in sheet_of(3)


def recent_blocks(html):
    return html.split("sheet-blocks sheet-")[2].count("class='on'")


def test_stat_sheet_says_no_data_and_draws_no_full_block_and_no_points():
    html = sheet_of(2, few=True)
    assert html.count("no data (0 reviews)") == 2
    assert "Change: no data</div>" in html and "sheet-change sheet-none" in html
    assert "<span>" not in html and "class='on'" not in html


def test_stat_sheet_escapes_a_genre_name_so_it_cannot_break_the_page():
    html = sheet_of(3)
    assert "&lt;b&gt;X&lt;/b&gt;" in html and "<b>" not in html


def test_roster_buttons_have_a_key_a_label_with_the_game_count_and_the_small_ones_are_marked():
    assert tab_genres.tile_key(3, False) == "genre_tile_3"
    assert tab_genres.tile_key(9, True) == "genre_tile_few_9"
    assert tab_genres.roster_label("Strategy", 65) == "Strategy \u00b7 65 games"
    assert tab_genres.roster_label("Racing", 1) == "Racing \u00b7 1 game"


def test_the_open_genre_is_the_last_click_and_falls_back_to_the_first_genre(monkeypatch):
    part = genres_frame()
    monkeypatch.setattr(tab_genres.st, "session_state", {})
    assert tab_genres.picked_genre(part) == "Strategy"  # nothing picked yet
    tab_genres.pick_genre("RPG")
    assert tab_genres.picked_genre(part) == "RPG"
    tab_genres.pick_genre("Not in this run")
    assert tab_genres.picked_genre(part) == "Strategy"  # a genre that is gone


def test_the_genre_boxes_have_the_arcade_frame_in_the_css():
    css = style.css()
    assert "st-key-genre_box_" in css
    assert ".st-key-genre_notes li" in css  # the "Good to know" lines
    assert "st-key-genre_tile_" in css and "st-key-genre_tile_few_" in css  # the roster
    assert ".sheet-blocks" in css and ".sheet-lower" in css and ".sheet-higher" in css  # the stat sheet
    assert ".st-key-genre_sort label p" in css  # the "Sort by" choices
    assert "__DARK__" not in css  # every colour word was filled in


def test_review_rows_keep_the_count_next_to_the_percent_and_a_missing_percent_stays_missing():
    row = {
        "pct_positive": 89.8, "total_reviews": 268065,
        "pct_positive_recent": None, "recent_total": 0,
    }
    rows = game_page.review_rows(row)
    assert rows[0] == ("All time", 89.8, "268,065 reviews")
    assert rows[1][0] == "Last 30 days"
    assert pd.isna(rows[1][1])  # no bar and 'no data', not 0%
    assert rows[1][2] == "0 reviews"  # a real zero count stays 0


def test_sentiment_bar_splits_100_into_positive_and_negative():
    spec = charts.sentiment_bar(80.6).to_dict()
    rows = next(iter(spec["datasets"].values()))
    assert [r["part"] for r in rows] == ["Positive", "Negative"]
    assert round(rows[1]["share"], 1) == 19.4
    scale = spec["encoding"]["color"]["scale"]
    assert scale["range"] == [GOOD, BAD]  # positive and negative have two clear colours
    assert GOOD != BAD


def test_line_chart_x_axis_shows_the_hour_and_the_date_only_at_midnight():
    start = pd.Timestamp("2026-12-13 20:00")
    df = pd.DataFrame(
        {
            "run_time": [start + timedelta(hours=h) for h in range(48)],
            "player_count": list(range(48)),
        }
    )
    axis = charts.line_chart(df, "player_count", "Players").to_dict()["encoding"]["x"]["axis"]
    # tickCount={"interval": "hour", "step": n} blanks the whole chart (Vega error), so the
    # label positions are listed: 48 hours gives a label every 6 hours, from midnight.
    assert "tickCount" not in axis
    assert [v["hours"] for v in axis["values"]] == [0, 6, 12, 18, 0, 6, 12, 18]
    assert "hours(datum.value) == 0" in axis["labelExpr"]
    assert axis["labelFontSize"] >= 18  # big enough to read in a presentation
    assert axis["labelColor"] == ACCENT


def test_tick_values_are_whole_hours_and_a_week_has_one_label_a_day():
    start = pd.Timestamp("2026-12-08 08:00")
    week = pd.DataFrame({"run_time": [start + timedelta(hours=h) for h in range(168)]})
    values = charts.tick_values(week)
    assert {v.hours for v in values} == {0}  # one label a day, at midnight
    assert len(values) == 7
    one = pd.DataFrame({"run_time": [start]})
    assert [v.hours for v in charts.tick_values(one)] == [8]  # a single run still has a label


def test_the_scroll_script_looks_for_the_anchor_of_the_game_title():
    assert "getElementById('selected-game')" in scroll.script("selected-game")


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