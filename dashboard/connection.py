"""The connection every tab uses.

Streamlit 1.52.2 (the version in Snowflake) caches conn.query() by the SQL text only. The
`?` values are not part of the cache key, so two games share one result (the info card of
the first game showed for every game). This wrapper runs the query itself and caches it
with the values in the key.
"""

import streamlit as st

from data import TTL


@st.cache_data(ttl=TTL, show_spinner=False)
def _run(_raw, sql, params):
    """Run one query. _raw is left out of the cache key, sql and params are in it."""
    cursor = _raw.cursor()
    cursor.execute(sql, params=params)
    return cursor.fetch_pandas_all()


class Connection:
    """Looks like st.connection: query(sql, params, ttl). The cache time is data.TTL."""

    def __init__(self, raw):
        self._raw = raw

    def query(self, sql, params=None, ttl=None):
        return _run(self._raw, sql, params)