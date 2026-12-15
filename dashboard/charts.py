"""All charts of the dashboard, used by every tab."""

from datetime import timedelta

import altair as alt
import pandas as pd

from theme import (
    ACCENT,
    BAD,
    BAR_COLOR,
    BLUE,
    CHART_HEIGHT,
    DARK,
    GAP_MINUTES,
    GOOD,
)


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


# The dots on a line. A run alone after a gap has no line to join, so it is only a dot:
# big enough to see, and the x axis has a little room, so the newest dot is not on the edge.
POINT_SIZE = 70
X_PADDING = 10
# The dashed line that joins the runs across a gap (the data is missing there, not zero).
GAP_DASH = [6, 6]
GAP_OPACITY = 0.5

# Text of the chart axes: big, bold and pink-red, so it is easy to see on a projector.
AXIS_FONT = 18
AXIS_TITLE_FONT = 20
# The x axis shows the hour. The date shows only on the first label and at midnight,
# so '13 Dec' is not repeated beside every hour.
X_LABELS = (
    "(datum.index == 0 && hours(datum.value) != 0) ? timeFormat(datum.value, '%d %b %H:%M') : "
    "hours(datum.value) == 0 ? timeFormat(datum.value, '%d %b') : "
    "timeFormat(datum.value, '%H:%M')"
)


# Short numbers on the y axis: 20k, 1.5M. A zero is just 0.
Y_LABELS = "datum.value == 0 ? '0' : format(datum.value, '~s')"


def span_hours(df):
    """Hours between the first and the last run of a frame with run_time."""
    return (df["run_time"].max() - df["run_time"].min()).total_seconds() / 3600


def tick_values(df):
    """Where the x axis has a label: every whole hour whose hour number divides by the step.

    The step comes from tick_step (about 12 labels at most), so a 48 h chart has a label every
    6 hours at 00:00, 06:00, 12:00, 18:00, and a week has one label a day at midnight.
    The positions are listed one by one: the setting tickCount={"interval": "hour",
    "step": n} makes Vega stop with an error and the whole chart stays blank (found by
    drawing the chart on its own, 2026-12-14).
    """
    step = tick_step(span_hours(df))
    last = df["run_time"].max()
    tick = df["run_time"].min().ceil("h")
    values = []
    while tick <= last:
        if tick.hour % step == 0:
            values.append(
                alt.DateTime(year=tick.year, month=tick.month, date=tick.day, hours=tick.hour)
            )
        tick += timedelta(hours=1)
    return values


def line_chart(df, column, title, *, by=None, zero=True, whole=True):
    """A line over the runs, broken where runs are missing. One line per `by` value.

    A row with no value is left out, so it is a gap and never a 0. The dots stay,
    so a segment of one single run is still visible. A faint dashed line runs under the
    solid one through every run: it only shows across a gap, to join what is on both sides.
    It has no dots and no tooltip, so it adds no numbers.
    """
    df = df.assign(**{column: pd.to_numeric(df[column], errors="coerce")})
    df = add_segments(df.dropna(subset=[column]), by)
    look = {
        "labelFontSize": AXIS_FONT,
        "labelFontWeight": "bold",
        "labelColor": ACCENT,
        "titleFontSize": AXIS_TITLE_FONT,
        "titleColor": ACCENT,
        "tickColor": ACCENT,
        "domainColor": ACCENT,
        "labelPadding": 8,
    }
    x_axis = alt.Axis(
        labelExpr=X_LABELS,
        values=tick_values(df),
        labelOverlap="parity",
        **look,
    )
    y_options = {"labelExpr": Y_LABELS, "titlePadding": 12, **look}
    if whole:
        y_options["tickMinStep"] = 1
    y_axis = alt.Axis(**y_options)
    encode = {
        "x": alt.X("run_time:T", title=None, scale=alt.Scale(padding=X_PADDING), axis=x_axis),
        "y": alt.Y(f"{column}:Q", title=title, scale=alt.Scale(zero=zero), axis=y_axis),
        "tooltip": [
            alt.Tooltip("run_time:T", title="Run start", format="%Y-%m-%d %H:%M"),
            alt.Tooltip(f"{column}:Q", title=title),
        ],
    }
    # The same x and y objects on both layers: an axis set on one layer only can hide the other.
    bridge = {"x": encode["x"], "y": encode["y"]}
    dash = {"strokeDash": GAP_DASH, "opacity": GAP_OPACITY}
    if by is None:
        encode["detail"] = "segment:N"
        mark = alt.Chart(df).mark_line(
            color=BAR_COLOR, point=alt.OverlayMarkDef(color=BAR_COLOR, size=POINT_SIZE)
        )
        dashed = alt.Chart(df).mark_line(color=BAR_COLOR, **dash)
    else:
        encode["detail"] = [f"{by}:N", "segment:N"]
        encode["color"] = alt.Color(f"{by}:N", title=None)
        bridge.update(detail=f"{by}:N", color=encode["color"])
        mark = alt.Chart(df).mark_line(point=alt.OverlayMarkDef(size=POINT_SIZE))
        dashed = alt.Chart(df).mark_line(**dash)
    # The dashed layer is first, so the solid line is drawn on top of it.
    layers = alt.layer(dashed.encode(**bridge), mark.encode(**encode))
    return layers.properties(height=CHART_HEIGHT)


def has_gap(df, column, gap_minutes=GAP_MINUTES):
    """True if the runs that have a value break into more than one segment (a gap in the line)."""
    runs = df[pd.to_numeric(df[column], errors="coerce").notna()]
    return bool(not runs.empty and add_segments(runs, gap_minutes=gap_minutes)["segment"].max() > 0)


def label_y(order):
    """The labels on the left of a bar chart: big, dark, and wide enough for a long name."""
    return alt.Y(
        "label:N",
        sort=order,
        title=None,
        axis=alt.Axis(labelFontSize=18, labelColor=DARK, labelLimit=340, ticks=False, domain=False),
    )


def number_bars(rows):
    """Horizontal bars with the number written at the end of each bar.

    rows: a list of (label, value, text). A missing value has value 0 and the text 'no data',
    so the bar is empty and the words say why (a missing value is never shown as a 0).
    The top row is drawn first.
    """
    df = pd.DataFrame(rows, columns=["label", "value", "text"])
    order = list(df["label"])
    top = max(float(df["value"].max()), 1.0)
    base = alt.Chart(df).encode(y=label_y(order))
    bars = base.mark_bar(size=28).encode(
        x=alt.X("value:Q", title=None, axis=None, scale=alt.Scale(domain=[0, top * 1.3])),
        color=alt.Color(
            "label:N",
            legend=None,
            scale=alt.Scale(domain=order, range=[ACCENT, BLUE, DARK][: len(order)]),
        ),
    )
    text = base.mark_text(align="left", dx=8, fontSize=18, fontWeight="bold", color=DARK).encode(
        x="value:Q", text="text:N"
    )
    return (bars + text).properties(height=48 * len(order))


def sentiment_bar(pct_positive):
    """One bar split in positive and negative (negative is 100 minus positive)."""
    df = pd.DataFrame(
        {
            "part": ["Positive", "Negative"],
            "share": [float(pct_positive), 100 - float(pct_positive)],
            "order": [0, 1],
        }
    )
    return (
        alt.Chart(df)
        .mark_bar()
        .encode(
            x=alt.X("share:Q", stack="zero", axis=None, scale=alt.Scale(domain=[0, 100])),
            color=alt.Color(
                "part:N",
                legend=None,
                scale=alt.Scale(domain=["Positive", "Negative"], range=[GOOD, BAD]),
            ),
            order=alt.Order("order:Q"),
            tooltip=[alt.Tooltip("part:N", title=""), alt.Tooltip("share:Q", title="%", format=".1f")],
        )
        .properties(height=36)
    )
