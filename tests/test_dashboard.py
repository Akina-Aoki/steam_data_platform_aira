"""Tests for dashboard/data.py with a fake connection (ticket A2)."""

from datetime import timedelta

import pandas as pd

import data
import fmt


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
    assert fmt.change_text(0.0, 1, " points") == "+0.0 points"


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