"""Constants of the dashboard: colors, labels and fixed dates. Nothing else."""

import pandas as pd

# Palette: https://www.figma.com/color-palette-generator/?colors=E4396E-23669A-144F7E-EC9EBA-DBD1C8
DARK = "#144F7E"  # text
BLUE = "#23669A"  # bars and dots
ACCENT = "#E4396E"  # accent, the 2026-11-02 line
SOFT = "#EC9EBA"  # fills only
SAND = "#DBD1C8"  # panels

BAR_COLOR = BLUE
CHART_HEIGHT = 250
NO_DATA = "no data"  # shown for a missing value, never 0
JUMP = pd.Timestamp("2026-11-02")  # review totals start to count all languages
TRACKING_START = pd.Timestamp("2026-12-13")  # Dagster runs 24/7 from this Stockholm day
GAP_MINUTES = 90  # a line breaks where two runs are further apart than this
PAGE_TITLE = "Paradox games on Steam"
STORE_URL = "https://store.steampowered.com/app/"  # plus the App ID

# (group_type in mart_portfolio_overview, title, note under the chart)
SPLITS = [
    ("release_year", "Release year",
     "Many years hold only 2 or 3 games, so a percent per year is noisy."),
    ("price_level", "Price level",
     "Regular price in euros, so a sale does not move a game to another band."),
    ("free_or_paid", "Free or paid", "Paid includes the games with no price."),
    ("status", "Released or coming soon", None),
    ("has_discount", "Discount", "No data means a free game or a game with no price."),
]