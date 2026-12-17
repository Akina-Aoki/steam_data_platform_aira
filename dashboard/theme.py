"""Constants of the dashboard: colors, labels and fixed dates. Nothing else."""

import pandas as pd

# Palette: https://www.figma.com/color-palette-generator/?colors=E4396E-23669A-144F7E-EC9EBA-DBD1C8
DARK = "#144F7E"  # text
BLUE = "#23669A"  # bars and dots
ACCENT = "#E4396E"  # accent, the 2026-11-02 line
SOFT = "#EC9EBA"  # fills only
SAND = "#DBD1C8"  # panels
GOOD = "#2A9D8F"  # positive reviews (teal)
BAD = ACCENT  # negative reviews

BAR_COLOR = BLUE
CHART_HEIGHT = 250
NO_DATA = "no data"  # shown for a missing value, never 0
TRACKING_START = pd.Timestamp("2026-12-13")  # Dagster runs 24/7 from this Stockholm day
GAP_MINUTES = 90  # a line breaks where two runs are further apart than this
PAGE_TITLE = "Paradox Performance"
PAGE_ID = "page-title"  # the id of the page title, the CSS makes it big
# One sentence a bullet, in the order of the page.
DESCRIPTION = [
    "Which games are people actually playing right now?",
    "Which ones do players love, and which ones are they quietly leaving?",
    (
        "This dashboard tracks 81 Steam games every hour: how many people are playing, "
        "what players think of them, and what they cost."
    ),
    (
        "Filter by genre or category, see how genres stack up, "
        "or open one game and watch its story unfold."
    ),
]
# A genre with fewer games than this is "small" (my decision 2026-12-15, file 30 G5): drawn
# lighter with a "few games" mark and never named in a sentence. 6 of the 12 genres are small.
SMALL_GENRE_GAMES = 4
# The health bar of a genre has this many blocks (one block is 10 points of positive reviews).
HEALTH_BLOCKS = 10
STORE_URL ="https://store.steampowered.com/app/"  # plus the App ID
LAST_24H = "Last 24 hours highest"  # one name for the table, the radio buttons and the game bars
HIGHEST_ALL = "Highest all history"  # the highest hourly sample since TRACKING_START
COVER = "Cover"  # the header of the picture column of the ranking table
# The top of the game box: the header picture on the left and the About block on the right.
# 3 to 2 gives the picture 60% of the box (my word 2026-12-17: "the sizing is great, keep it").
# Steam's header is only 460 pixels wide, so on a wide box it is enlarged and a little soft.
GAME_COLUMNS = [3, 2]

# The heading above the genre stat sheet: it names the section (my word 2026-12-17).
SHEET_HEADING = "Overall reviews"

# Under the title of the genre stat sheet: what its numbers are (the reviews of all the
# games of the genre added together), so nobody reads them as one game's reviews.
SHEET_NOTE = "Reviews of the whole genre: all time and the last 30 days"
IMAGE_ROW_HEIGHT = 60  # pixels. A table row must be taller than a text row to show a picture
# A game with no picture link shows this: a 1x1 transparent PNG, so the cell looks empty.
# A missing link (None) would show the text "None" in the table (seen in test A1).
NO_PICTURE = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg=="
)
