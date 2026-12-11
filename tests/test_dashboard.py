"""Tests for dashboard/data.py with a fake connection (ticket A2)."""

import pandas as pd

import data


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