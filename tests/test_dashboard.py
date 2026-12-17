"""Tests for dashboard/data.py with a fake connection (ticket A2)."""

import pathlib
from datetime import timedelta

import pandas as pd

import charts
import connection
import data
import fmt
import game_page
import genre_cards
import scroll
import style
import tab_games
from theme import (
    ACCENT,
    BAD,
    COVER,
    DESCRIPTION,
    GOOD,
    HIGHEST_ALL,
    LAST_24H,
    NO_PICTURE,
    PAGE_ID,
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


def test_a_run_alone_after_a_gap_is_a_dot_big_enough_to_see_with_room_at_the_edge():
    start = pd.Timestamp("2026-12-15 12:00")
    hours = [0, 1, 2, 8]  # the runs of 14:00 to 19:00 are missing, then one run
    df = pd.DataFrame(
        {
            "run_time": [start + timedelta(hours=h) for h in hours],
            "player_count": [10, 20, 30, 40],
        }
    )
    spec = charts.line_chart(df, "player_count", "Players").to_dict()
    rows = next(iter(spec["datasets"].values()))
    assert [row["segment"] for row in rows] == [0, 0, 0, 1]  # the last run is a segment alone
    solid = spec["layer"][1]
    assert solid["mark"]["point"]["size"] == charts.POINT_SIZE >= 50  # a dot, not a speck
    assert solid["encoding"]["x"]["scale"]["padding"] == charts.X_PADDING > 0


def test_a_dashed_line_runs_under_the_solid_one_through_every_run_with_no_dots_and_no_tooltip():
    start = pd.Timestamp("2026-12-15 12:00")
    df = pd.DataFrame(
        {
            "run_time": [start + timedelta(hours=h) for h in [0, 1, 8]],
            "player_count": [10, 20, 40],
        }
    )
    dashed, solid = charts.line_chart(df, "player_count", "Players").to_dict()["layer"]
    assert dashed["mark"]["strokeDash"] == charts.GAP_DASH and dashed["mark"]["opacity"] < 1
    assert "point" not in dashed["mark"]  # no dots: the numbers are on the solid line
    assert "tooltip" not in dashed["encoding"]
    assert "detail" not in dashed["encoding"]  # one line through all runs, so it joins the gap
    assert solid["encoding"]["detail"]["field"] == "segment"  # the solid line breaks
    assert dashed["encoding"]["x"] == solid["encoding"]["x"]  # the axis is not hidden


def test_has_gap_is_true_only_when_runs_are_more_than_90_minutes_apart():
    start = pd.Timestamp("2026-12-15 12:00")

    def runs(hours, counts):
        return pd.DataFrame(
            {"run_time": [start + timedelta(hours=h) for h in hours], "player_count": counts}
        )

    assert charts.has_gap(runs([0, 1, 2], [1, 2, 3]), "player_count") is False
    assert charts.has_gap(runs([0, 1, 8], [1, 2, 3]), "player_count") is True
    assert charts.has_gap(runs([0, 1, 2], [1, None, 3]), "player_count") is True  # a missing hour
    assert charts.has_gap(runs([0], [None]), "player_count") is False  # nothing to draw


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


def test_filter_values_keeps_a_game_once_and_nothing_chosen_keeps_all():
    summary = pd.DataFrame(
        {"name": ["A", "B", "C"], "genres_text": ["Simulation, Strategy", "RPG", None]}
    )
    both = tab_games.filter_values(summary, "genres_text", ["Simulation", "Strategy"])
    assert list(both["name"]) == ["A"]  # matches two chosen genres, still one row
    assert list(tab_games.filter_values(summary, "genres_text", ["RPG"])["name"]) == ["B"]
    assert list(tab_games.filter_values(summary, "genres_text", [])["name"]) == ["A", "B", "C"]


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


def picture_summary():
    """Three games with their picture links, as data.with_images() gives them."""
    return pd.DataFrame(
        {
            "steam_appid": [11, 22, 33],
            "name": ["A", "B", "C"],
            "genres_text": ["X", "Y", "Z"],
            "players_now": [10, 300, 50],
            "high_24h": [20, 300, 60],
            "high_since": [30, 400, 70],
            "now_hour": [8, 8, 8],
            "header_image_url": ["https://x/a-h.jpg", "https://x/b-h.jpg", None],
            "capsule_image_url": ["https://x/a-c.jpg", "https://x/b-c.jpg", None],
        },
        index=[5, 6, 7],
    )


def test_ranking_table_shows_the_capsule_of_each_game_right_after_the_rank():
    table = tab_games.ranking_table(picture_summary())
    assert list(table.columns)[:3] == ["Rank", COVER, "Game"]
    assert list(table["Game"]) == ["B", "C", "A"]  # ranked by players now
    # The picture stays on the row of its game, whatever the order.
    assert table.loc[table["Game"] == "A", COVER].iloc[0] == "https://x/a-c.jpg"
    assert table.loc[table["Game"] == "B", COVER].iloc[0] == "https://x/b-c.jpg"


def test_ranking_table_gives_a_game_with_no_link_a_transparent_picture_never_none():
    table = tab_games.ranking_table(picture_summary())
    cover = table.loc[table["Game"] == "C", COVER].iloc[0]
    assert cover == NO_PICTURE
    assert cover is not None
    assert NO_PICTURE.startswith("data:image/png;base64,")
    assert not table[COVER].isna().any()


def test_ranking_table_without_picture_links_has_no_cover_column():
    summary = picture_summary().drop(columns=["header_image_url", "capsule_image_url"])
    table = tab_games.ranking_table(summary)
    assert COVER not in table.columns
    assert list(table["Game"]) == ["B", "C", "A"]


def test_ranking_table_keeps_the_index_so_a_row_click_finds_the_right_game():
    summary = picture_summary()
    table = tab_games.ranking_table(summary)
    # The first row of the table is game B. Its index points back to B in `summary`.
    assert summary.loc[table.index[0], "steam_appid"] == 22
    assert summary.loc[table.index[2], "steam_appid"] == 11


def test_picture_html_is_an_img_with_the_link_and_the_game_name_as_alt_text():
    html_text = game_page.picture_html("https://x/h.jpg?t=1", "Stellaris")
    assert html_text.startswith("<img ")
    assert "src='https://x/h.jpg?t=1'" in html_text
    assert "alt='Stellaris'" in html_text
    assert "width:100%" in html_text  # it fills the column it is in
    assert "object-fit:cover" in html_text  # the picture fills its box, no blank around it


def test_picture_html_is_empty_when_there_is_no_usable_link():
    for missing in (None, float("nan"), "", "   ", "http://x/not-https.jpg", "javascript:alert(1)"):
        assert game_page.picture_html(missing, "Stellaris") == ""


def test_picture_html_escapes_the_link_and_the_name_so_they_cannot_break_the_page():
    html_text = game_page.picture_html("https://x/a'b.jpg?x=1&y=2", "<b>Evil</b> & 'Co'")
    assert "a&#x27;b.jpg" in html_text  # the quote cannot close the src
    assert "&amp;y=2" in html_text
    assert "<b>" not in html_text
    assert "alt='&lt;b&gt;Evil&lt;/b&gt; &amp; &#x27;Co&#x27;'" in html_text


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


def test_game_images_reads_only_the_profile_mart_and_has_nothing_to_bind():
    conn = FakeConn(
        pd.DataFrame(
            {"STEAM_APPID": [1], "HEADER_IMAGE_URL": ["https://a/h.jpg"], "CAPSULE_IMAGE_URL": [None]}
        )
    )
    df = data.game_images(conn)
    sql, params, ttl = conn.calls[0]
    assert "MART_GAME_PROFILE" in sql
    assert "MART_GAME_DETAIL" not in sql  # one row per game, not one per run
    assert params is None
    assert ttl == data.TTL
    assert list(df.columns) == ["steam_appid", "header_image_url", "capsule_image_url"]


def test_with_images_keeps_every_game_in_the_same_order_and_adds_the_links():
    summary = pd.DataFrame({"steam_appid": [3, 1, 2], "name": ["C", "A", "B"]}, index=[7, 8, 9])
    images = pd.DataFrame(
        {
            "steam_appid": [1, 2],
            "header_image_url": ["https://x/1-h.jpg", "https://x/2-h.jpg"],
            "capsule_image_url": ["https://x/1-c.jpg", "https://x/2-c.jpg"],
        }
    )
    out = data.with_images(summary, images)
    assert list(out["name"]) == ["C", "A", "B"]  # same order, same number of rows
    assert list(out.index) == [7, 8, 9]  # the index is kept, a row click still finds its game
    assert out.loc[8, "capsule_image_url"] == "https://x/1-c.jpg"
    assert out.loc[9, "header_image_url"] == "https://x/2-h.jpg"
    assert out.loc[7, "header_image_url"] is None  # game 3 has no row in images


def test_with_images_turns_a_missing_or_empty_link_into_none_never_text():
    summary = pd.DataFrame({"steam_appid": [1, 2, 3]})
    images = pd.DataFrame(
        {
            "steam_appid": [1, 2, 3],
            "header_image_url": [None, "", float("nan")],
            "capsule_image_url": ["https://x/c.jpg", None, "  "],
        }
    )
    out = data.with_images(summary, images)
    assert all(link is None for link in out["header_image_url"])
    assert list(out["capsule_image_url"]) == ["https://x/c.jpg", None, None]
    assert out["header_image_url"].dtype == object  # real None values, not NaN and not "None"


def test_with_images_does_not_multiply_a_game_that_has_two_image_rows():
    summary = pd.DataFrame({"steam_appid": [1, 2]})
    images = pd.DataFrame(
        {
            "steam_appid": [1, 1, 2],
            "header_image_url": ["https://x/a.jpg", "https://x/b.jpg", None],
            "capsule_image_url": [None, None, None],
        }
    )
    out = data.with_images(summary, images)
    assert len(out) == 2
    assert list(out["steam_appid"]) == [1, 2]


def test_with_images_can_run_twice_without_duplicate_columns():
    summary = pd.DataFrame({"steam_appid": [1]})
    images = pd.DataFrame(
        {"steam_appid": [1], "header_image_url": ["https://x/h.jpg"], "capsule_image_url": [None]}
    )
    once = data.with_images(summary, images)
    twice = data.with_images(once, images)
    assert list(twice.columns) == ["steam_appid", "header_image_url", "capsule_image_url"]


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


def period_series(counts, hours_ago):
    """A series of runs: the load_id of each is `hours_ago` hours before now (1_800_000_000.5)."""
    now = 1_800_000_000
    return pd.DataFrame(
        {"load_id": [f"{now - h * 3600}.5" for h in hours_ago], "player_count": counts}
    )


NOW_ID = "1800000000.5"


def test_period_summary_takes_high_and_low_from_the_window_and_now_from_the_newest_run():
    full = period_series([500, 100, 300, 200], [200, 30, 5, 0])
    window = game_page.zoom_window(full, NOW_ID, 24)  # the runs 5 and 0 hours ago
    summary = data.period_summary(full, window, NOW_ID)
    assert (summary["players_now"], summary["high"], summary["low"]) == (200, 300, 200)
    # Each number says which run it comes from (Unix seconds): now, 5 hours ago, now.
    assert summary["now_at"] == 1_800_000_000.5
    assert summary["high_at"] == 1_800_000_000.5 - 5 * 3600
    assert summary["low_at"] == 1_800_000_000.5
    # The whole history: the high of 200 hours ago counts, and now does not change.
    every = data.period_summary(full, game_page.zoom_window(full, NOW_ID, None), NOW_ID)
    assert (every["players_now"], every["high"], every["low"]) == (200, 500, 100)
    assert every["high_at"] == 1_800_000_000.5 - 200 * 3600
    assert every["low_at"] == 1_800_000_000.5 - 30 * 3600


def test_period_summary_keeps_a_real_zero_and_says_nothing_for_a_missing_count():
    full = period_series([0, 40, None], [30, 5, 0])
    summary = data.period_summary(full, game_page.zoom_window(full, NOW_ID, None), NOW_ID)
    assert summary["low"] == 0 and summary["high"] == 40  # a real 0 is a number
    assert pd.isna(summary["players_now"])  # the newest run has no count: no data, not 0
    empty = full.iloc[0:0]
    nothing = data.period_summary(full, empty, NOW_ID)
    assert pd.isna(nothing["high"]) and pd.isna(nothing["low"])
    assert pd.isna(nothing["high_at"]) and pd.isna(nothing["low_at"])  # no run to name
    none = period_series([None, None], [5, 0])
    assert pd.isna(data.period_summary(none, none, NOW_ID)["high"])


def test_the_ranking_heading_says_which_games_it_lists_like_the_total_does():
    assert tab_games.ranking_title(None) == "Most played games · all games"
    assert tab_games.ranking_title("Strategy") == "Most played games · Strategy genre"
    assert tab_games.open_title(None) == "Open a game · all games"
    assert tab_games.open_title("RPG") == "Open a game · RPG genre"
    # One rule for both headings: only the first words differ.
    assert tab_games.genre_title("X", "RPG") == "X · RPG genre"


def test_the_total_heading_says_what_is_counted_all_games_or_the_picked_genre():
    assert tab_games.total_title(None) == "Total players · all games"
    assert tab_games.total_title("Strategy") == "Total players · Strategy genre"
    assert tab_games.total_title("Free To Play") == "Total players · Free To Play genre"
    assert tab_games.total_title("Cash $") == "Total players · Cash \\$ genre"  # $ escaped


def test_period_cards_name_the_period_and_say_no_data_for_a_missing_count():
    at = pd.Timestamp("2026-12-16 20:00", tz="UTC").timestamp()  # 21:00 in Stockholm
    summary = {
        "players_now": 7984, "now_at": at, "high": 15229, "high_at": at, "low": 3000,
        "low_at": float("nan"),
    }
    cards = game_page.period_cards(summary, "24 h")
    assert [card[0] for card in cards] == [
        "Players now", "Highest, last 24 hours", "Lowest, last 24 hours",
    ]
    assert [card[1] for card in cards] == ["7,984", "15,229", "3,000"]
    assert "not Steam's all-time peak" in cards[1][2]  # the honest note is a hover text
    # The last line of a card says when it happened, or nothing if there is no such run.
    assert [card[3] for card in cards] == ["at 16 Dec 21:00", "at 16 Dec 21:00", ""]
    labels = [game_page.period_cards(summary, name)[1][0] for name in game_page.ZOOM]
    assert labels == [
        "Highest, last 24 hours", "Highest, last 7 days", "Highest, since 13 Dec",
    ]
    nan = float("nan")
    none = {
        "players_now": None, "now_at": nan, "high": nan, "high_at": nan, "low": nan,
        "low_at": nan,
    }
    assert [card[1] for card in game_page.period_cards(none, "7 days")] == ["no data"] * 3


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


def test_the_names_of_the_highs_are_the_same_in_the_table_and_the_radio_buttons():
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


def test_games_text_says_one_game_and_keeps_a_real_zero():
    assert fmt.games_text(1) == "1 game"
    assert fmt.games_text(65) == "65 games"
    assert fmt.games_text(0) == "0 games"
    assert fmt.games_text(None) == "no data"


def test_tooltip_texts_keep_the_count_next_to_the_percent_and_say_no_data():
    assert fmt.positive_text(86.3, 1167077) == "86.3% positive (1,167,077 reviews)"
    assert fmt.positive_text(None, 0) == "no data (0 reviews)"
    assert fmt.change_text(84.6, 47.0) == "37.6 points lower"
    assert fmt.change_text(70.0, 80.0) == "10.0 points higher"
    assert fmt.change_text(70.0, 70.0) == "no change"
    assert fmt.change_text(70.0, None) == "no data"
    assert fmt.genre_tip("RPG", 25, False) == "RPG · 25 games"
    assert fmt.genre_tip("Casual", 3, True) == "Casual · 3 games · few games, read with care"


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
    return genre_cards.stat_sheet_html(next(sheet_frame().iloc[[index]].itertuples()), few)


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


def test_stat_sheet_says_its_numbers_are_the_reviews_of_the_whole_genre():
    note = "Reviews of the whole genre: all time and the last 30 days"
    for index, few in [(0, False), (1, True), (2, True)]:
        html = sheet_of(index, few)
        assert f"<div class='sheet-note'>{note}</div>" in html
        # The note sits right under the title and above the first row.
        assert html.index("sheet-title") < html.index("sheet-note") < html.index("sheet-row")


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
    table = genre_cards.genre_table(part)
    assert list(table["Genre"]) == ["Racing", "Massively Multiplayer"]
    assert list(table["Average players"]) == ["0", "no data"]  # a real 0, then no data
    assert list(table["% positive"]) == ["80.0%", "no data"]
    assert list(table["Reviews"]) == ["100", "0"]


def roster_frame():
    """Genres in a mixed order: small ones, a tie in size, and the biggest in the middle."""
    return pd.DataFrame(
        {
            "genre": ["Racing", "Casual", "Strategy", "Adventure", "RPG"],
            "game_count": [1, 3, 65, 3, 25],
        }
    )


def test_order_genres_puts_the_biggest_first_small_genres_last_and_ties_by_name():
    ordered = genre_cards.order_genres(roster_frame())
    assert list(ordered["genre"]) == ["Strategy", "RPG", "Adventure", "Casual", "Racing"]
    assert list(ordered.index) == [0, 1, 2, 3, 4]
    # 3 games is small, 4 is not: a genre with 3 games never sits above one with 4 or more.
    assert list(genre_cards.is_small(ordered)) == [False, False, True, True, True]


def test_the_roster_starts_with_all_games_and_marks_the_small_genres():
    items = genre_cards.roster_items(genre_cards.order_genres(roster_frame()), 81)
    assert items[0] == ("All games", "All games \u00b7 81 games", False)
    assert items[1] == ("Strategy", "Strategy \u00b7 65 games", False)
    assert items[-1] == ("Racing", "Racing \u00b7 1 game", True)  # a game, not a total
    assert [few for _, _, few in items] == [False, False, False, True, True, True]


def test_roster_buttons_have_a_key_and_the_small_ones_are_marked():
    assert genre_cards.tile_key(3, False) == "genre_tile_3"
    assert genre_cards.tile_key(9, True) == "genre_tile_few_9"


def test_the_open_card_is_the_last_click_and_all_games_is_the_start_and_the_fallback(monkeypatch):
    part = roster_frame()
    monkeypatch.setattr(genre_cards.st, "session_state", {})
    assert genre_cards.picked_genre(part) == "All games"  # nothing picked yet: no filter
    genre_cards.pick_genre("RPG")
    assert genre_cards.picked_genre(part) == "RPG"
    genre_cards.pick_genre("Not in this run")
    assert genre_cards.picked_genre(part) == "All games"  # a genre that is gone
    genre_cards.pick_genre("All games")
    assert genre_cards.picked_genre(part) == "All games"


def test_the_picked_genre_filters_the_games_and_all_games_keeps_every_game():
    summary = pd.DataFrame(
        {"name": ["A", "B", "C"], "genres_text": ["Simulation, Strategy", "RPG", None]}
    )
    shown = tab_games.filter_values(summary, "genres_text", ["Strategy"])
    assert list(shown["name"]) == ["A"]  # a game with two genres shows under each of them
    assert list(tab_games.filter_values(summary, "genres_text", [])["name"]) == ["A", "B", "C"]


def test_the_period_buttons_are_24_hours_7_days_and_max_and_every_one_has_card_words():
    assert list(game_page.ZOOM)[:2] == ["24 h", "7 days"]
    assert game_page.ZOOM["24 h"] == 24 and game_page.ZOOM["7 days"] == 7 * 24
    assert game_page.ZOOM[list(game_page.ZOOM)[2]] is None  # all runs since 2026-12-13
    assert list(game_page.ZOOM)[2] == game_page.MAX_PERIOD == "Max (since 13 Dec)"
    assert "48 h" not in game_page.ZOOM
    # One word set per button, and the fourth button of the total (Custom) has its own.
    assert list(game_page.PERIOD_TEXT) == list(game_page.ZOOM) + [game_page.CUSTOM]


def test_run_options_are_the_real_runs_up_to_now_oldest_first_and_without_repeats():
    df = period_series([1, 2, 3, 4, 5], [30, 5, 5, 0, -2])  # a repeat, and a run after now
    runs = game_page.run_options(df, NOW_ID)
    assert runs == sorted(set(runs)) and len(runs) == 3
    assert runs[-1] == 1_800_000_000.5  # the newest run up to now


def test_the_custom_range_starts_on_the_last_24_hours_and_keeps_both_ends():
    df = period_series([10, 20, 30, 40], [100, 20, 5, 0])
    runs = game_page.run_options(df, NOW_ID)
    start, end = game_page.default_range(runs, NOW_ID)
    assert (start, end) == (runs[1], runs[3])  # 20 hours ago to now
    assert list(game_page.range_window(df, start, end)["player_count"]) == [20, 30, 40]
    assert list(game_page.range_window(df, runs[0], runs[0])["player_count"]) == [10]
    # Fewer runs than a day: the range starts on the first run.
    short = period_series([1, 2], [3, 0])
    short_runs = game_page.run_options(short, NOW_ID)
    assert game_page.default_range(short_runs, NOW_ID)[0] == short_runs[0]


def test_a_run_label_is_the_stockholm_time_of_the_run_and_the_custom_cards_say_so():
    # 2026-12-16 07:00 UTC is 08:00 in Stockholm (winter time, UTC+1).
    stamp = pd.Timestamp("2026-12-16 07:00", tz="UTC").timestamp()
    assert game_page.run_label(stamp) == "16 Dec 08:00"
    nan = float("nan")
    summary = {"players_now": 1, "now_at": nan, "high": 3, "high_at": nan, "low": 2, "low_at": nan}
    assert game_page.period_cards(summary, game_page.CUSTOM)[1][0] == "Highest, custom range"


def test_the_genre_box_has_the_arcade_frame_and_the_cards_and_the_sheet_have_a_look_in_the_css():
    css = style.css()
    assert "st-key-genre_box_" in css
    assert "st-key-genre_table_box" in css and "stExpander" in css  # the drawer
    assert "st-key-genre_tile_" in css and "st-key-genre_tile_few_" in css  # the cards
    assert ".sheet-blocks" in css and ".sheet-lower" in css and ".sheet-higher" in css  # the sheet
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
    layers = charts.line_chart(df, "player_count", "Players").to_dict()["layer"]
    axis = layers[1]["encoding"]["x"]["axis"]
    assert layers[0]["encoding"]["x"]["axis"] == axis  # the same axis on both layers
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


def test_every_dashboard_file_is_in_the_deploy_list():
    """snowflake.yml lists the files the CLI uploads. A file missing there breaks the app in Snowflake."""
    folder = pathlib.Path(__file__).resolve().parents[1] / "dashboard"
    deploy = (folder / "snowflake.yml").read_text(encoding="utf-8")
    listed = {line.strip()[2:] for line in deploy.splitlines() if line.strip().startswith("- ")}
    on_disk = {path.name for path in folder.glob("*.py")} | {"environment.yml"}
    assert on_disk == listed
