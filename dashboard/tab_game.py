"""The Game tab (ticket A5). One game at a time, no ranking."""

import streamlit as st

import data
from charts import history_chart
from fmt import (
    change_caption,
    change_text,
    count_text,
    discount_text,
    hour_text,
    pct_text,
    price_text,
)


def render(conn, load_id):
    games = data.games(conn, load_id)
    ids = [int(a) for a in games["steam_appid"]]
    names = dict(zip(ids, games["name"]))
    appid = st.selectbox("Game", ids, format_func=names.get)
    game = games[games["steam_appid"] == appid].iloc[0]

    if bool(game["coming_soon"]):
        st.caption("Not released yet.")

    pct_change = game["pct_positive_change"]
    players_change = game["player_count_change"]
    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Price now", price_text(game["price_final"], game["is_free"]))
    c1.caption(
        f"Regular price {price_text(game['price_initial'], game['is_free'])}, "
        f"discount {discount_text(game['discount_percent'])}"
    )

    c2.metric(
        "Positive reviews, all time",
        pct_text(game["pct_positive"]),
        delta=change_text(pct_change, 1, " points"),
        delta_color="off",
    )
    c2.caption(f"of {count_text(game['total_reviews'])} reviews" + change_caption(pct_change, 1))

    c3.metric("Positive reviews, last 30 days", pct_text(game["pct_positive_recent"]))
    c3.caption(f"of {count_text(game['recent_total'])} reviews")

    c4.metric(
        "Players",
        count_text(game["player_count"]),
        delta=change_text(players_change),
        delta_color="off",
    )
    c4.caption(
        hour_text(game["collected_hour_local"], game["player_count"])
        + change_caption(players_change)
    )
    
    st.caption("A change compares with the previous run, often one hour back, so 0 is common.")

    st.subheader("History over all runs")
    st.caption(
        "One dot is one run. The dots are not joined, because some hours have no run. "
        "The dashed line is 2026-11-02, when the review totals started to count all languages."
    )
    history = data.add_run_time(data.game_history(conn, appid))
    a, b, c = st.columns(3)
    a.altair_chart(history_chart(history, "total_reviews", "Reviews, all time", mark_jump=True))
    b.altair_chart(
        history_chart(history, "pct_positive", "% positive, all time", mark_jump=True, zero=False)
    )
    c.altair_chart(history_chart(history, "player_count", "Players"))