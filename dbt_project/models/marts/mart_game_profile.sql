-- Model: mart_game_profile
-- Layer: MARTS (a table the dashboard reads)
--
-- WHAT IT GIVES YOU
-- The small "info card" of a game: its website, a short description, its
-- Steam categories, its release year and the links of its two pictures. One row
-- per game, nothing about prices, reviews or players (those change every run and
-- live in mart_game_detail).
--
-- WHY THE PICTURE LINKS ARE HERE AND NOT IN mart_game_detail
-- That mart has one row per game per run, so the same link would be repeated
-- every hour for 81 games. Here a link is stored once per game. We store the
-- link (text), not the picture: the browser loads it from Steam's server.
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

        -- Picture links, as Steam sends them. The header (460x215) is for the game
        -- page, the capsule (231x87) for the ranking table. NULL means Steam sent
        -- none: the dashboard then shows no picture.
        header_image_url,
        capsule_image_url,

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
