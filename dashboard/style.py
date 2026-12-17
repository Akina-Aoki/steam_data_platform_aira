"""CSS for the look of the page: a light, girly arcade. Nothing breaks if it is ignored.

The page is readable without it (headings carry the structure). It is only an extra, and
it is not checked inside Snowflake, which may remove style tags or block the font download.
The fonts are loaded from Google Fonts; if that is blocked, a serif and a monospace are used.

The look: pixel-font keys for the tabs, a hero at the top with a moving retro floor, marching
pixel invaders and a string of lights (the Stranger Things wall, in our pink-red palette),
arcade windows with a hard shadow, and number cards like a score board. No video file: the
hero is drawn with CSS only, so there is nothing to host and nothing to download.
"""

from urllib.parse import quote

import streamlit as st

from theme import ACCENT, BLUE, DARK, GOOD, PAGE_ID, SAND, SOFT

# The font of the headings. A serif with character, not the usual sans of dashboards.
FONT = "'Fraunces', Georgia, 'Times New Roman', serif"
# The pixel font of the small labels, the tabs and the score numbers.
PIXEL = "'Press Start 2P', 'Courier New', monospace"

# The three number cards of the total. Same colours as the player bars of a game.
CARDS = {"kpi_now": ACCENT, "kpi_high": BLUE, "kpi_low": DARK}

# Pixel art as text: '#' is a pixel. Drawn as an SVG, so the CSS needs no image file.
INVADER = [
    "..#.....#..",
    "...#...#...",
    "..#######..",
    ".##.###.##.",
    "###########",
    "#.#######.#",
    "#.#.....#.#",
    "...##.##...",
]
HEART = [
    ".##.##.",
    "#######",
    "#######",
    ".#####.",
    "..###..",
    "...#...",
]


def sprite(rows, color):
    """A CSS url() with the pixel art `rows` as an SVG, one square per '#'."""
    squares = "".join(
        f"<rect x='{x}' y='{y}' width='1' height='1'/>"
        for y, row in enumerate(rows)
        for x, cell in enumerate(row)
        if cell == "#"
    )
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {len(rows[0])} {len(rows)}' "
        f"shape-rendering='crispEdges' fill='{color}'>{squares}</svg>"
    )
    return f'url("data:image/svg+xml,{quote(svg, safe="")}")'


TEMPLATE = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,900&family=Press+Start+2P&display=swap');

/* Graph paper: a faint dot grid on the whole page */
.stApp { background-image: radial-gradient(__SAND__99 1.2px, transparent 1.4px);
         background-size: 26px 26px; }

/* ---- Tabs: a game menu. Chunky arcade keys, the chosen one has a blinking cursor ---- */
/* [role=tab] is the same in old and new Streamlit (Snowflake runs an older one) */
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"], .react-aria-SelectionIndicator { display: none; }
[role="tablist"]::after { display: none; }  /* the grey line under the tabs */
[role="tablist"], [data-baseweb="tab-list"] { gap: 1.2rem; padding: 0.8rem 0 1.4rem 0; border-bottom: none; box-shadow: none; }
[role="tab"] { height: auto; padding: 1rem 1.8rem; background: white;
    border: 3px solid __DARK__; border-bottom-width: 8px; border-radius: 14px;
    transition: transform 0.1s, border-color 0.1s; }
[role="tab"] p { font-family: __PIXEL__; font-size: 1.1rem; letter-spacing: 0.06em;
    text-transform: uppercase; color: __DARK__; }
[role="tab"]:hover { transform: translateY(-3px); border-color: __ACCENT__; }
[role="tab"]:hover p { color: __ACCENT__; }
[role="tab"][aria-selected="true"] { background: __ACCENT__; border-bottom-width: 3px; transform: translateY(5px); }
[role="tab"][aria-selected="true"] p { color: white; }
[role="tab"][aria-selected="true"] p::before { content: "\25B6"; margin-right: 0.8rem;
    animation: blink 1s steps(2, start) infinite; }
@keyframes blink { to { visibility: hidden; } }

/* ---- Titles ---- */
/* The page title: big, pink-red, a hard arcade shadow, a flickering light and a cursor */
h1#__PAGE_ID__ { font-family: __FONT__; font-weight: 900; color: __ACCENT__;
                 font-size: 3.6rem; letter-spacing: -0.02em; line-height: 1.05;
                 text-shadow: 4px 4px 0 __DARK__, 0 0 22px __SOFT__;
                 animation: flicker 6s linear infinite; }
h1#__PAGE_ID__::after { content: "\2588"; margin-left: 0.5rem; font-size: 0.7em;
                        animation: blink 1s steps(2, start) infinite; }
@keyframes flicker { 0%, 100% { opacity: 1; } 91% { opacity: 1; } 92% { opacity: 0.45; }
                     93% { opacity: 1; } 95% { opacity: 0.6; } 96% { opacity: 1; } }
/* The other titles (the game, Genres): same font and colour, smaller */
[data-testid="stHeading"] h1 { font-family: __FONT__; font-weight: 900; color: __ACCENT__;
                               letter-spacing: -0.02em; text-shadow: 3px 3px 0 __SAND__; }
/* Section headings: pink-red, so the sections do not glue together */
[data-testid="stHeading"] h3 { font-family: __FONT__; font-weight: 600; color: __ACCENT__;
                               font-size: 2rem; text-shadow: 2px 2px 0 __SAND__; }

/* ---- The hero: from the tabs down to "Total players" ----
   A string of lights on top, a sun and a moving retro floor behind, invaders marching.
   The title, the bullets and the filters are real Streamlit elements on top of it. */
.st-key-hero { position: relative; overflow: hidden; border-radius: 22px;
    border: 3px solid __DARK__; box-shadow: 8px 8px 0 __ACCENT__;
    padding: 2.6rem 2rem 6rem 2rem; margin-bottom: 2.5rem;
    background:
        linear-gradient(__DARK__, __DARK__) 0 10px / 100% 2px no-repeat,
        radial-gradient(circle at 20px 22px, __ACCENT__ 0 7px, transparent 8px) 0 0 / 240px 40px repeat-x,
        radial-gradient(circle at 80px 22px, __SOFT__ 0 7px, transparent 8px) 0 0 / 240px 40px repeat-x,
        radial-gradient(circle at 140px 22px, __BLUE__ 0 7px, transparent 8px) 0 0 / 240px 40px repeat-x,
        radial-gradient(circle at 200px 22px, __GOOD__ 0 7px, transparent 8px) 0 0 / 240px 40px repeat-x,
        radial-gradient(circle at 50% 100%, __SOFT__ 0 150px, transparent 151px),
        linear-gradient(180deg, #ffffff 0%, #fdf1f5 65%, __SOFT__66 100%); }
.st-key-hero > * { position: relative; z-index: 2; }
/* The moving floor */
.st-key-hero::before { content: ""; position: absolute; z-index: 1; left: -50%; width: 200%;
    bottom: -4px; height: 52%; opacity: 0.55;
    background-image: linear-gradient(__ACCENT__ 2px, transparent 2px),
                      linear-gradient(90deg, __ACCENT__ 2px, transparent 2px);
    background-size: 60px 60px;
    transform: perspective(240px) rotateX(58deg); transform-origin: 50% 100%;
    -webkit-mask-image: linear-gradient(transparent, black 55%); mask-image: linear-gradient(transparent, black 55%);
    animation: floor 1.6s linear infinite; }
@keyframes floor { to { background-position: 0 60px, 0 0; } }
/* The pixel invaders and a heart, walking along the floor, away from the text */
.st-key-hero::after { content: ""; position: absolute; z-index: 1; inset: 0; pointer-events: none;
    background-image: __INVADER_PINK__, __INVADER_BLUE__, __HEART__, __INVADER_DARK__;
    background-size: 66px 48px, 55px 40px, 42px 36px, 44px 32px;
    background-repeat: no-repeat;
    background-position: 0% 88%, 100% 80%, 20% 92%, 70% 84%;
    animation: march 16s linear infinite alternate; }
@keyframes march {
    from { background-position: 0% 88%, 100% 80%, 20% 92%, 70% 84%; }
    to   { background-position: 100% 88%, 0% 80%, 85% 92%, 5% 84%; } }
/* The bullets sit on a light card, so they stay easy to read */
.st-key-description { background: rgba(255, 255, 255, 0.86); border: 2px solid __DARK__;
    border-radius: 14px; padding: 0.8rem 1.4rem; max-width: 62rem; }
.st-key-description li { font-size: 1.2rem; line-height: 1.6; margin-bottom: 0.2rem; }

/* ---- Arcade windows: the game box and the genre box ---- */
.st-key-game_box, [class*="st-key-genre_box_"] { border: 3px solid __DARK__; border-radius: 22px;
    padding: 1.6rem 2rem; box-shadow: 8px 8px 0 __ACCENT__; background: white; }
[class*="st-key-genre_box_"] { margin-bottom: 2.2rem; }

/* "All genres in numbers": a drawer that opens and closes, like the genre box */
.st-key-genre_table_box { margin-bottom: 2.2rem; }
.st-key-genre_table_box [data-testid="stExpander"] details { border: 3px solid __DARK__;
    border-bottom-width: 7px; border-radius: 22px; background: white;
    box-shadow: 5px 5px 0 __SOFT__; transition: transform 0.12s, box-shadow 0.12s; }
.st-key-genre_table_box [data-testid="stExpander"] details:hover { transform: translateY(-3px); }
.st-key-genre_table_box [data-testid="stExpander"] details[open] { box-shadow: 8px 8px 0 __ACCENT__; }
.st-key-genre_table_box [data-testid="stExpander"] summary { padding: 1rem 1.6rem;
    border-radius: 18px; }
.st-key-genre_table_box [data-testid="stExpander"] summary:hover { background: __SAND__66; }
.st-key-genre_table_box [data-testid="stExpander"] summary p { font-size: 1.6rem;
    font-weight: 800; color: __DARK__; }
.st-key-genre_table_box [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
    padding: 0 1.6rem 1.4rem 1.6rem; }

/* ---- The number cards of the total: a score board tile each ---- */
[class*="st-key-kpi_"] { border-radius: 16px; padding: 1rem 1.4rem; color: white;
    border: 3px solid __DARK__; border-bottom-width: 9px;
    transition: transform 0.12s; }
[class*="st-key-kpi_"]:hover { transform: translateY(-5px) rotate(-0.6deg); }
__CARD_COLORS__
[class*="st-key-kpi_"] [data-testid="stMetricLabel"] p { font-family: __PIXEL__; font-size: 0.8rem;
    text-transform: uppercase; line-height: 1.5; color: white; margin-bottom: 0.6rem; }
[class*="st-key-kpi_"] [data-testid="stMetricValue"] { color: white; font-family: __PIXEL__;
    font-size: 2.3rem; font-weight: 400; }
[class*="st-key-kpi_"] svg { color: white; }
/* The "at 16 Dec 21:00" line: big and fully white (Streamlit dims a caption), so it can be
   read from the back of the room */
[class*="st-key-kpi_"] [data-testid="stCaptionContainer"] { color: white; opacity: 1;
    margin-top: -0.2rem; }
[class*="st-key-kpi_"] [data-testid="stCaptionContainer"] p { color: white; opacity: 1;
    font-size: 1.35rem; font-weight: 600; }

/* ---- Small things that move when you point at them ---- */
.pill { display: inline-block; transition: transform 0.12s; }
.pill:hover { transform: translateY(-3px) rotate(-2deg); }
/* The period buttons above the cards and the charts */
[class*="st-key-zoom_"] label p { font-size: 1.15rem; font-weight: 600; }
/* "Rank by": bigger choices */
.st-key-rank_by label p { font-size: 1.3rem; font-weight: 600; }
[class*="st-key-zoom_"] label, .st-key-rank_by label {
    transition: transform 0.1s; }
[class*="st-key-zoom_"] label:hover, .st-key-rank_by label:hover {
    transform: translateY(-2px); }

/* ---- The genre roster (a character select) and the stat sheet of the picked genre ---- */
[class*="st-key-genre_tile_"] button { width: 100%; min-height: 4.4rem; background: white;
    border: 3px solid __DARK__; border-bottom-width: 7px; border-radius: 14px;
    transition: transform 0.1s; }
[class*="st-key-genre_tile_"] button p { font-size: 1.15rem; font-weight: 700; line-height: 1.25;
    color: __DARK__; }
[class*="st-key-genre_tile_"] button:hover { transform: translateY(-3px); border-color: __DARK__; }
/* The picked genre is the primary button: filled, with the hard pink shadow */
[class*="st-key-genre_tile_"] button[kind="primary"],
[class*="st-key-genre_tile_"] [data-testid="stBaseButton-primary"] { background: __DARK__;
    box-shadow: 4px 4px 0 __ACCENT__; }
[class*="st-key-genre_tile_"] button[kind="primary"] p,
[class*="st-key-genre_tile_"] [data-testid="stBaseButton-primary"] p { color: white; }
/* A small genre (few games) is lighter, like in the other boxes */
[class*="st-key-genre_tile_few_"] { opacity: 0.55; }
.sheet { border: 3px solid __DARK__; border-radius: 18px; padding: 1.2rem 1.6rem; margin-top: 1.2rem;
    background: __SAND__66; }
.sheet-title { font-size: 1.6rem; font-weight: 800; color: __DARK__; margin-bottom: 0.15rem; }
.sheet-note { font-size: 1.05rem; color: __DARK__; margin-bottom: 0.8rem; }
.sheet-row { display: grid; grid-template-columns: 9.5rem 1fr 23rem; gap: 1rem;
    align-items: center; margin: 0.7rem 0; }
.sheet-name { font-family: __PIXEL__; font-size: 0.8rem; text-transform: uppercase; color: __DARK__; }
.sheet-blocks { display: flex; gap: 4px; }
.sheet-blocks i { flex: 1; height: 1.8rem; border-radius: 4px; background: white;
    border: 2px solid __DARK__; }
.sheet-all i.on { background: __BLUE__; }
.sheet-recent i.on { background: __ACCENT__; }
.sheet-value { font-size: 1.15rem; font-weight: 700; color: __DARK__; }
.sheet-change { display: inline-block; border: 3px solid; border-radius: 14px; background: white;
    padding: 0.4rem 1.1rem; margin-top: 0.8rem; font-size: 1.5rem; font-weight: 800; }
.sheet-change span { margin-left: 1rem; font-size: 1.15rem; font-weight: 700; }
.sheet-lower { color: __ACCENT__; border-color: __ACCENT__; }
.sheet-higher { color: __GOOD__; border-color: __GOOD__; }
.sheet-same, .sheet-none { color: __DARK__; border-color: __DARK__; }

/* The description of the game: it sits beside the picture now, so a little smaller */
.st-key-about_text p { font-size: 1.1rem; line-height: 1.5; }

/* The Steam store page and Website buttons: bold arcade keys, sized for the narrow column */
[data-testid="stLinkButton"] a { font-size: 1rem; font-weight: 700; padding: 0.5rem 0.8rem;
    border: 3px solid __DARK__; border-bottom-width: 7px; border-radius: 14px;
    transition: transform 0.1s; }
[data-testid="stLinkButton"] a:hover { transform: translateY(-3px); }

/* Whoever asks for less motion gets a still page */
@media (prefers-reduced-motion: reduce) {
    .st-key-hero::before, .st-key-hero::after, h1#__PAGE_ID__, h1#__PAGE_ID__::after,
    [role="tab"][aria-selected="true"] p::before { animation: none; }
}
</style>
"""


def css():
    colors = "\n".join(
        f".st-key-{key} {{ background: {color}; }}" for key, color in CARDS.items()
    )
    words = {
        "__CARD_COLORS__": colors,
        "__PAGE_ID__": PAGE_ID,
        "__FONT__": FONT,
        "__PIXEL__": PIXEL,
        "__ACCENT__": ACCENT,
        "__DARK__": DARK,
        "__BLUE__": BLUE,
        "__SOFT__": SOFT,
        "__SAND__": SAND,
        "__GOOD__": GOOD,
        "__INVADER_PINK__": sprite(INVADER, ACCENT),
        "__INVADER_BLUE__": sprite(INVADER, BLUE),
        "__INVADER_DARK__": sprite(INVADER, DARK),
        "__HEART__": sprite(HEART, SOFT),
    }
    out = TEMPLATE
    for word, text in words.items():
        out = out.replace(word, text)
    return out


def apply():
    st.markdown(css(), unsafe_allow_html=True)
