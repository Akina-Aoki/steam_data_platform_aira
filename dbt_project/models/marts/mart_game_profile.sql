-- Model: mart_game_profile
-- Layer: MARTS (a table the dashboard reads)
--
-- WHAT IT GIVES YOU
-- The small "info card" of a game: its website, a short description, its
-- Steam categories and its release year. One row per game, nothing about prices,
-- reviews or players (those change every run and live in mart_game_detail).
--
-- WHY IT IS A SEPARATE MART
-- The dashboard may only read the MARTS schema. These columns sat in dim_game,
-- where the dashboard cannot look. They do not change from run to run, so there
-- is one row per game and no load_id. We take the newest row of each game,
-- which int_steam__games_latest gives us.
--
-- TWO RULES
-- 1. A missing value stays NULL. The dashboard shows it as "no data".
-- 2. A list with nothing in it becomes NULL, not an empty text.
--    "No category known" and "an empty text" would look the same on the page.


with games as (
    -- One row per game: its newest row from Steam.
    select * from {{ ref('int_steam__games_latest') }}
),

final as (

    select
        steam_appid,
        name,
        website,
        short_description,

        -- The list comes as JSON. ["Single-player", "Steam Achievements"] becomes
        -- Single-player, Steam Achievements. The same pattern as genres_text in dim_game.
        nullif(array_to_string(categories::array, ', '), '') as categories_text,

        -- Same rule as dim_game. NULL when Steam gives no real date (for a game
        -- that is not out, release_date_text says "Coming soon" or "To be announced").
        year(release_date) as release_year,
        release_date_text

    from games

)

select * from final
