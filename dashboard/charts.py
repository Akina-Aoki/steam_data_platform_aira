"""All charts of the dashboard. Two builders, used by every tab."""

import altair as alt
import pandas as pd

from theme import ACCENT, BAR_COLOR, CHART_HEIGHT, JUMP


def bar_chart(df, category, value, *, horizontal=False, tooltip=None):
    """Bars in the order of the rows. The order is set here, not by the chart."""
    order = list(df[category])
    if horizontal:
        x = alt.X(f"{value}:Q", title="Games")
        y = alt.Y(f"{category}:N", sort=order, title=None)
    else:
        x = alt.X(f"{category}:N", sort=order, title=None)
        y = alt.Y(f"{value}:Q", title="Games")
    return (
        alt.Chart(df)
        .mark_bar(color=BAR_COLOR)
        .encode(x=x, y=y, tooltip=tooltip or [category, value])
    )


def history_chart(history, column, title, *, mark_jump=False, zero=True):
    """One dot per run. The dots are not joined, so a gap is not read as a trend."""
    history = history.assign(**{column: pd.to_numeric(history[column], errors="coerce")})
    chart = (
        alt.Chart(history)
        .mark_circle(size=45, color=BAR_COLOR)
        .encode(
            x=alt.X("run_time:T", title=None),
            y=alt.Y(f"{column}:Q", title=title, scale=alt.Scale(zero=zero)),
            tooltip=[
                alt.Tooltip("run_time:T", title="Run start"),
                alt.Tooltip(f"{column}:Q", title=title),
                alt.Tooltip("collected_hour_local:Q", title="Count hour"),
            ],
        )
    )
    if mark_jump:
        rule = (
            alt.Chart(pd.DataFrame({"run_time": [JUMP]}))
            .mark_rule(strokeDash=[4, 4], color=ACCENT)
            .encode(x="run_time:T")
        )
        chart = chart + rule
    return chart.properties(height=CHART_HEIGHT)