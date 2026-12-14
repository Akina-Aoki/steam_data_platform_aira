"""CSS for the look of the page: fonts, colours, the number cards. Nothing breaks if it is ignored.

The page is readable without it (headings carry the structure). It is only an extra, and
it is not checked inside Snowflake, which may remove style tags or block the font download.
The font is loaded from Google Fonts; if that is blocked the serif fallback is used.
"""

import streamlit as st

from theme import ACCENT, BLUE, DARK, PAGE_ID

# The font of the headings. A serif with character, not the usual sans of dashboards.
FONT = "'Fraunces', Georgia, 'Times New Roman', serif"

# The three number cards of the total. Same colours as the player bars of a game.
CARDS = {"kpi_now": ACCENT, "kpi_24h": BLUE, "kpi_all": DARK}

TEMPLATE = r"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,900&family=Press+Start+2P&display=swap');

/* The tabs as a game menu: chunky arcade keys, the chosen one is pink-red with a blinking cursor */
/* [role=tab] is the same in old and new Streamlit (Snowflake runs an older one) */
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"], .react-aria-SelectionIndicator { display: none; }
[role="tablist"]::after { display: none; }  /* the grey line under the tabs */
[role="tablist"], [data-baseweb="tab-list"] { gap: 1.2rem; padding: 0.8rem 0 1.4rem 0; border-bottom: none; box-shadow: none; }
[role="tab"] { height: auto; padding: 1rem 1.8rem; background: white;
    border: 3px solid __DARK__; border-bottom-width: 8px; border-radius: 14px;
    transition: transform 0.1s, border-color 0.1s; }
[role="tab"] p { font-family: 'Press Start 2P', 'Courier New', monospace;
    font-size: 1.1rem; letter-spacing: 0.06em; text-transform: uppercase; color: __DARK__; }
[role="tab"]:hover { transform: translateY(-3px); border-color: __ACCENT__; }
[role="tab"]:hover p { color: __ACCENT__; }
[role="tab"][aria-selected="true"] { background: __ACCENT__;
    border-bottom-width: 3px; transform: translateY(5px); }
[role="tab"][aria-selected="true"] p { color: white; }
[role="tab"][aria-selected="true"] p::before { content: "\25B6"; margin-right: 0.8rem;
    animation: blink 1s steps(2, start) infinite; }
@keyframes blink { to { visibility: hidden; } }

/* Page title: big, pink-red, a display font */
h1#__PAGE_ID__ { font-family: __FONT__; font-weight: 900; color: __ACCENT__;
                 font-size: 4.2rem; letter-spacing: -0.02em; line-height: 1.05; }
/* The other titles (the game, Genres): same font and colour, smaller */
[data-testid="stHeading"] h1 { font-family: __FONT__; font-weight: 900; color: __ACCENT__;
                               letter-spacing: -0.02em; }
/* Section headings: pink-red, so the sections do not glue together */
[data-testid="stHeading"] h3 { font-family: __FONT__; font-weight: 600; color: __ACCENT__;
                               font-size: 2rem; }

/* The description bullets */
.st-key-description li { font-size: 1.2rem; line-height: 1.6; margin-bottom: 0.2rem; }

/* The Zoom buttons under the charts */
[class*="st-key-zoom_"] label p { font-size: 1.15rem; font-weight: 600; }
/* "Rank by": bigger choices */
.st-key-rank_by label p { font-size: 1.3rem; font-weight: 600; }

/* The number cards of the total: a coloured tile each, white text */
[class*="st-key-kpi_"] { border-radius: 16px; padding: 1rem 1.4rem; color: white; }
__CARD_COLORS__
[class*="st-key-kpi_"] [data-testid="stMetricLabel"] p { font-size: 1.15rem; font-weight: 600; color: white; }
[class*="st-key-kpi_"] [data-testid="stMetricValue"] { color: white; font-family: __FONT__;
                                                      font-size: 3.2rem; font-weight: 900; }
[class*="st-key-kpi_"] svg { color: white; }

/* The description of the game: big enough for a presentation */
.st-key-about_text p { font-size: 1.4rem; line-height: 1.6; }

/* The Steam store page and Website buttons: bigger, bold, clearly clickable */
[data-testid="stLinkButton"] a { font-size: 1.15rem; font-weight: 700; padding: 0.7rem 1rem; }
</style>
"""


def css():
    colors = "\n".join(
        f".st-key-{key} {{ background: {color}; }}" for key, color in CARDS.items()
    )
    return (
        TEMPLATE.replace("__CARD_COLORS__", colors)
        .replace("__PAGE_ID__", PAGE_ID)
        .replace("__FONT__", FONT)
        .replace("__ACCENT__", ACCENT)
        .replace("__DARK__", DARK)
    )


def apply():
    st.markdown(css(), unsafe_allow_html=True)
