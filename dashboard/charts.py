"""All charts of the dashboard, used by every tab."""

from datetime import timedelta

import altair as alt
import pandas as pd

from theme import ACCENT, BAR_COLOR, CHART_HEIGHT, GAP_MINUTES, JUMP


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


def add_segments(df, by=None, gap_minutes=GAP_MINUTES):
    """Add `segment`: a number that goes up when two runs are further apart than gap_minutes.

    A line is drawn per segment, so a missing hour is a gap and not a straight line.
    With `by` (a column such as the game name) every game is counted on its own.
    df needs the column run_time.
    """
    out = df.sort_values("run_time").copy()
    limit = timedelta(minutes=gap_minutes)
    if by is None:
        out["segment"] = (out["run_time"].diff() > limit).cumsum()
    else:
        gap = out.groupby(by)["run_time"].diff() > limit
        out["segment"] = gap.groupby(out[by]).cumsum()
    return out


def tick_step(hours):
    """Hours between two labels on the time axis, so the axis has about 12 labels at most."""
    for step in (1, 2, 3, 6, 12):
        if hours / step <= 12:
            return step
    return 24


def line_chart(df, column, title, *, by=None, zero=True, whole=True):
    """A line over the runs, broken where runs are missing. One line per `by` value.

    A row with no value is left out, so it is a gap and never a 0. The dots stay,
    so a segment of one single run is still visible.
    """
    df = df.assign(**{column: pd.to_numeric(df[column], errors="coerce")})
    df = add_segments(df.dropna(subset=[column]), by)
    y_axis = alt.Axis(format=",d", tickMinStep=1) if whole else alt.Axis()
    encode = {
        "x": alt.X("run_time:T", title=None, axis=alt.Axis(format="%d %b %H:%M")),
        "y": alt.Y(f"{column}:Q", title=title, scale=alt.Scale(zero=zero), axis=y_axis),
        "tooltip": [
            alt.Tooltip("run_time:T", title="Run start", format="%Y-%m-%d %H:%M"),
            alt.Tooltip(f"{column}:Q", title=title),
        ],
    }
    if by is None:
        encode["detail"] = "segment:N"
        mark = alt.Chart(df).mark_line(
            color=BAR_COLOR, point=alt.OverlayMarkDef(color=BAR_COLOR, size=20)
        )
    else:
        encode["detail"] = [f"{by}:N", "segment:N"]
        encode["color"] = alt.Color(f"{by}:N", title=None)
        mark = alt.Chart(df).mark_line(point=alt.OverlayMarkDef(size=20))
    return mark.encode(**encode).properties(height=CHART_HEIGHT)