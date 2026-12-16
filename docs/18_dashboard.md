# Dashboard: Steam Data Platform

## Overview

The dashboard is a Streamlit app in `dashboard/`. It reads the three marts in `STEAM_DB.MARTS` as `STEAM_REPORTER` and nothing else ([doc 16](16_dbt_marts.md)). It is one page, the Games page (one tab), with a freshness banner. From top to bottom: genre cards that filter the whole page (with a stat sheet and an "All genres in numbers" box), the total players, the most played games, and one game. This document records how I checked every number on it against SQL. A wrong number on a dashboard is worse than no dashboard.

**Status (2026-12-14):** the code is written and the unit tests pass. The checks C1 to C12 were run on 2026-12-14 against the run `1797231642.6827362` (role `STEAM_REPORTER`). Most numbers match the SQL. Still open: C2 (the number of names in the Game selector was not counted) and C12 (the free game `Knights of Pen and Paper 2: Fre...` was not seen on the Game tab). Two display problems were found and are not fixed yet (see section 6). The warning box of C1 was not seen, because it needs a run older than 2 hours.

**Status (2026-12-15, end of the day):** the page changed a lot after the first checks. The Genres tab was removed, and the genre and category drop-downs were replaced by genre cards (see the ticket file 30, Part C). The zoom is 24 h, 7 days, since 13 Dec, and a dashed line joins the runs across a gap. The checks C13 to C18 were written with their SQL, C20 (the Released tile) matches, C21 is a finding and C22 (the game count of a card) is written but **not run**. The page side of C13 to C17 is not compared (my decision, "I trust my data"). `uv run pytest -q` and `uv run ruff check` pass. **The dashboard works in Snowflake (my word, 2026-12-15).** Open: C22, C15 on the page, C2 (gone with the old Game selector), the warning box of C1.

`Steam Data → dlt → STEAM_RAW → dbt → MARTS → Streamlit (first on my PC, then in Snowflake)`

## 1. How the app is built

| File | What it does |
|---|---|
| `streamlit_app.py` | Page setup, the connection, the newest run, the freshness banner, the Games tab (the only tab) |
| `data.py` | All SQL. One function per question. `latest_run()` is the one definition of "now". |
| `fmt.py` | How a value is written. A missing value is `no data`, never 0. |
| `charts.py` | The charts: the player line (a solid line that breaks at a gap, a dashed line across it, big dots), the number bars of a game, the positive and negative bar |
| `theme.py` | Colors, the split list, constants |
| `tab_games.py`, `genre_cards.py`, `game_page.py` | The Games page, its genre cards (they filter the page), and the game box. Each has `render` functions |

Tests: `tests/test_dashboard.py` uses a fake connection, so it tests the code but **not** the SQL against Snowflake. That is why this document exists.

| Decision | Reason |
|---|---|
| "Now" is the newest run, sorted by `try_to_double(load_id)` | `load_id` is text. The hour repeats when the clocks go back, so it is never used for ordering. |
| Values go into the SQL as `?` bind parameters | Streamlit sets the connector to `qmark`. My first try with `%(name)s` failed. |
| Results are cached 5 minutes (`ttl=300`) | A new run shows up without a restart |
| One page in one app (a `pages/` folder is not used) | Fewer unknowns for the deploy inside Snowflake. The Genres tab was removed on 2026-12-15 and the genre cards replaced the filters |
| History is a solid line that breaks where a run is missing, with a dashed line across the gap | Some hours have no run. A solid line would draw a trend over a gap. The dashed line says "no data in between" and has no numbers of its own |
| Time axis is the `load_id` turned into Stockholm time | One point per run, right order |

## 2. How I check

I run the SQL in Snowsight as `STEAM_REPORTER`, one query at a time, and compare it with the page. Where I can, the SQL recomputes the number from a **different** mart than the page uses, so it is a real check and not the same query twice.

Setup, run once per worksheet:

```sql
use role STEAM_REPORTER;
use warehouse STEAM_WH;
use schema STEAM_DB.MARTS;

set run = (
    select load_id from MART_GAME_DETAIL
    group by load_id
    order by try_to_double(load_id) desc
    limit 1
);
select $run as newest_run;
```

## 3. The checks

Match column: **open**, **match**, or **no match** (then I write why). "Page" is what the dashboard shows. Results are filled in as I go.

| ID | Tab | What the page shows | Result | Match | Date |
|---|---|---|---|---|---|
| C1 | Top | Start of the newest run, and its age | SQL: run `1797231642.6827362`, started 2026-12-14 08:00:42, 33 min old. Page: "started 2026-12-14 08:00 (Stockholm time), 34 min ago" on all three tabs. The 1 minute is the time between my query and the screenshot. The warning was not on the page, because the run is under 2 hours old, so the warning itself is not checked here. | match | 2026-12-14 |
| C2 | Top, Game | The run has 81 games (81 in the selector and in every split caption) | SQL: 81 rows, 81 distinct games. Page: all 5 splits on the Portfolio tab say "81 games in this split". The number of names in the Game selector was not counted yet. | open | 2026-12-14 |
| C3 | Portfolio | The five splits and their numbers | SQL: each of the 5 `group_type` values adds up to 81 games (groups: has_discount 3, release_year 21, free_or_paid 2, status 2, price_level 6). Release years (CSV of 2026-12-14 08:47, 21 groups, 19 years plus `Coming soon` 3 and `To be announced` 1): the rows of 2008 to 2017 (games, reviews, % positive, reviews 30 days, % positive 30 days) are the same as the page table. The page table was cut off after 2017, so 2018 to `To be announced` are not compared column by column. The game counts of those groups agree with the bars of the chart (my reading of the bar heights). The other four splits (CSV of 2026-12-14 08:49, 13 rows): every row, all 5 columns, is the same as the page tables (price level 6 rows, free or paid 2, status 2, discount 3). A NULL percent (`Coming soon`) shows as `no data` on the page. This part reads the same mart as the page, so it checks the page code (sorting, rounding, `no data`), and C4 and C5 are the independent checks. Release years 2019 to `To be announced` (screenshot of the scrolled page table): all rows, all 5 columns, are the same as the CSV (for example 2023: 5, 97,333, 64.5%, 1,444, 76.7%; `Coming soon` 3 and `To be announced` 1 show `no data` for both percents). **Not seen:** the 2018 row in the page table was scrolled out of view, so its review columns are not compared. Its game count (2) agrees with the bar of the chart. | match (tab removed 2026-12-14) | 2026-12-14 |
| C4 | Portfolio | Price bands, free or paid, status, discount, recomputed from the game mart | SQL from `MART_GAME_DETAIL`, run `1797231642.6827362`. Price bands (games, reviews): Under 10 27 / 39,909, 10 to 19.99 19 / 67,385, 20 to 39.99 16 / 379,527, 40 and above 11 / 772,291, Free 2 / 30,450, No price 6 / 1,416. Free or paid: Free 2 / 30,450, Paid 79 / 1,260,528 (75 released and 4 coming soon with 0 reviews). Released 77, Coming soon 4. Discount 4, No discount 69, No data 8. All the same as the Portfolio tab. The discount reviews column of the page was not rebuilt by this query. | match (tab removed 2026-12-14) | 2026-12-14 |
| C5 | Portfolio | A percent of a group, recomputed from the game rows | SQL from `MART_GAME_DETAIL`: Free 2 games, 30,450 reviews, 92.2%. Paid (not free) 79 games, 1,260,528 reviews, 84.3%. Page: Free 92.2%, Paid 84.3%. | match (tab removed 2026-12-14) | 2026-12-14 |
| C6 | Genres | One row per genre, games, coming soon | SQL rebuilt from `MART_GAME_DETAIL` (CSV of 2026-12-14 08:52): 12 genres. The first 10 rows of the page table (Strategy to Free To Play) have the same games, coming soon, reviews, games with player data and average players, for example Strategy 65, 2, 1,166,762, 63, 938. The genre rows add up to 165 games (my arithmetic). The last 2 rows (`Massively Multiplayer`: 1 game, 1 coming soon, 0 reviews, no player data. `Racing`: 1 game, 59 reviews, average players 0) are on the page too (screenshot of the scrolled table): `Massively Multiplayer` 1, 1, 0 reviews, `no data` for both percents and for the average players, and `Racing` 1, 0, 59 reviews, average players `0`. All 12 rows agree with the SQL. The percent and 30 day columns are not rebuilt by this query: they come from the genre mart and show as the mart gives them. | match (tab removed 2026-12-14) | 2026-12-14 |
| C7 | Genres | Genres add up to more than the games, and there is no total | SQL on `MART_GENRE_COMPARISON`: 12 genres, the rows add up to 165 games, more than the 81 of the run. Page: the caption says a game with several genres counts once in each of them, so the rows add up to more than the games and there is no total (screenshot). The visible rows of the table have no total row, and `genre_table` in `tab_genres.py` builds no total. The last 2 table rows were not seen on the page. | match (tab removed 2026-12-14) | 2026-12-14 |
| C8 | Genres | A genre with no reviews shows `no data` | SQL: the only genre with a NULL percent is `Massively Multiplayer` (1 game, 0 reviews). Page (screenshot): `Massively Multiplayer` shows 0 reviews, `no data` for % positive and for % positive 30 days, and `no data` for the average players, never 0.0%. `Racing` shows `0` average players, a real zero (1 game with a count of 0), and that is not turned into `no data`. | match (tab removed 2026-12-14) | 2026-12-14 |
| C9 | Game | One game by hand (Stellaris) | SQL (CSV of 2026-12-14 08:56, run `1797231642.6827362`): Stellaris 49.99 / 49.99, discount 0, 140,998 reviews, 85.2%, last 30 days 1,152 reviews, 45.5%, players 7,677 at hour 8, changes 0.0 and -373. `A Game of Dwarves`: 9.99 / 9.99, discount 0, 371 reviews, 64.2%, last 30 days 134 reviews, 0.7%, players 1 at hour 8, changes 0.0 and 0. The page for `A Game of Dwarves` (screenshot) is the same, number by number. Stellaris on the page (screenshot): price €49.99, regular €49.99, discount 0%, 85.2% of 140,998 reviews with `+0.0 points`, 45.5% of 1,152 reviews, players 7,677 with `-373`, counted at hour 8. All the same as the SQL row. Outside check on the Steam store page of Stellaris (2026-12-14, read by the assistant): "Recent Reviews: Mixed (1,152)", which is the same count as `recent_total`, and "Mixed" fits 45.5%. The percent itself was not read from the store. The formula in `mart_game_detail.sql` is positive divided by positive plus negative, with `nullif` for 0. | match | 2026-12-14 |
| C10 | Game | Change since the previous run | SQL (Stellaris, the last 3 runs, `lag()` over the runs in time order): run `1797231642.6827362` (hour 8): players 7,677 minus 8,050 = -373, `player_count_change` -373, percent 85.2 minus 85.2 = 0.0, `pct_positive_change` 0.0. Run `1797228016.2905898` (hour 7): -777 and -777, 0.0 and 0.0. Run `1797224414.1426268` (hour 6): -233 and -233, 0.0 and 0.0. My own subtraction equals the mart column in all 3 rows. Page (screenshot): `-373` and `+0.0 points`. The previous run is about one hour before, as intended. | match | 2026-12-14 |
| C11 | Game | History: number of dots and the 2026-11-02 line | SQL (Stellaris): 166 runs from 2026-10-23 to 2026-12-14. `counts_all_languages` is false for 4 runs (2026-10-23 to 2026-10-30) and true for 162 runs (2026-11-02 to 2026-12-14), 4 + 162 = 166. So the flag changes between 10-30 and 11-02, where the dashed line is. Page: the dashed line sits at the start of November, with 3 dots before it in the two review charts and the dots after it. 3 dots before the line and not 4 fits doc 16: the run of 10-23 came before `review_summary` existed, so it has no review total and no dot (NULL, never a dot at 0). **Limit:** about 160 dots lie on top of each other after the line, so I could not count the dots one by one against 166. The count is checked only for the part before the line. | match | 2026-12-14 |
| C12 | Game | A missing value shows `no data`, `no price` or `Free`, never 0 | SQL: 8 games have a NULL in price, percent or players. Unreleased with no price: Afterworld, Guardians of the Wild Sky, LEGO Skylines, Prison Architect 2 (0 reviews, no percent, no players). Released with no price: Galaxy of Pen & Paper +1 (70.1%, 334 reviews, 1 player), Majesty 2 Collection (74.3%, 1,082 reviews, 6 players). Free: Crusader Kings II (92.2%, 30,450 reviews, 619 players), Knights of Pen and Paper 2 (0 reviews, no percent, players = 0, a real zero). Page (screenshots): `Galaxy of Pen & Paper +1` shows `no price`, regular price `no price`, discount `no data`, 70.1% of 334 reviews, 1 player. `Afterworld` shows "Not released yet.", `no price`, `no data` for both percents and for players, "of 0 reviews". Its percent chart and its players chart have no dots at all, and its review chart has dots at 0, which are real zeros (0 reviews, not NULL). Not seen yet: the free game with a real 0 players (`Knights of Pen and Paper 2: Fre...`, the name is cut in the SQL result) and `Free` on the page. The screenshot I got was the paid `Knights of Pen and Paper 2` (EUR 7.99, 2,388 reviews), a different game. | open | 2026-12-14 |
| C13 | Games | The "Players now" card of the total, no filter | SQL, run `1797318015.3824358` (started 07:00 UTC, 08:00 Stockholm): total 65,004 players, 77 games counted (81 games minus the 4 with a NULL count: LEGO Skylines, Guardians of the Wild Sky, Prison Architect 2, Afterworld). Second check, SQL against SQL: the 77 values of `players_now` in the C16 list also add up to 65,004. Page: not compared yet. | open | 2026-12-15 |
| C14 | Games | "Last 24 hours highest" and "Highest all history" of the total | SQL: highest sum of one run in the last 24 hours 115,669, highest sum of one run since 2026-12-13 154,984. Both are above the 65,004 of now, and the 24 hour high is below the all history high, as it must be. Page: not compared yet. | open | 2026-12-15 |
| C15 | Games | A genre card changes the total (Strategy) | SQL: 59,005 players now in games with the exact genre `Strategy`, below the 65,004 of all games, as it must be. Page with the genre filter on Strategy: not compared yet. The category filter (the join to `MART_GAME_PROFILE`) is not run yet. | open | 2026-12-15 |
| C16 | Games | Players now, 24 hour high and high since, per game | SQL (list of 81 games): Hearts of Iron IV 18,150 / 35,112 / 46,254, Crusader Kings III 9,711 / 17,053 / 22,155, Stellaris 7,611 / 11,594 / 15,229, small games: Europa Universalis: Rome - Gold Edition 1 / 4 / 4, Teleglitch: Die More Edition 0 / 5 / 5. 18 games have a real 0 now and 4 games (LEGO Skylines, Guardians of the Wild Sky, Prison Architect 2, Afterworld) have empty values. Page, Stellaris only (screenshots, the hour 9 run `1797321617.0831428`): Playing now 7,392, which is the `player_count` of that run (hour 9, SQL row in C17). Last 24 hours highest 11,594 and Highest all history 15,229 are the same as the SQL above (the highs did not change from hour 8 to hour 9). The line chart ends at about 7.4k. **The other two games are not compared yet.** | open (1 of 3 games) | 2026-12-15 |
| C17 | Games | Reviews, price and info of Stellaris | SQL: price 49.99, 141,026 reviews, 85.2% positive, 1,172 reviews in the last 30 days, 44.5% positive in the last 30 days, website `https://www.stellaris.com/`, categories start `Single-player, Multi-player, PvP, Online...` (cut in the screenshot). One day earlier (C9) it was 140,998 reviews, 1,152 recent and 45.5%, so the moves are small and fit one day. The page (screenshots, 2026-12-15) showed a newer run than `$run`: 141,027 reviews and 1,173 recent. SQL on the last 3 runs (`load_id`, hour): `1797321617.0831428` (hour 9) 141,027 / 1,173, `1797318015.3824358` (hour 8) 141,026 / 1,172, `1797314420.1921036` (hour 7) 141,025 / 1,171. So the page shows the hour 9 run, and its numbers are the same as that row. Same on the page: 85.2% positive (14.8% negative), 44.5% positive in the last 30 days (55.5% negative), price €49.99, App ID 281990, genres Simulation and Strategy, and 14 category pills starting with the same four as the SQL (Single-player, Multi-player, PvP, Online PvP) and ending with Steam Cloud and Family Sharing. The website button is on the page, its address was not read. **Only one game is compared, the box in B10 asks for 3.** | match for Stellaris | 2026-12-15 |
| C18 | Games | The category filter list (the filter was removed on 2026-12-15, so this is only a finding now) | SQL: 46 different categories. `Family Sharing` is on all 81 games, `Single-player` on 78, `Multi-player` on 53. 10 categories have only 1 game. One value is a raw Steam text key: `#category_playable_at_your_own_pace` (1 game). The filter builds its list from the same `categories_text`, so this key shows in the filter too. Page: not looked at yet. | finding | 2026-12-15 |
| C19 | Genres | Price level of a game in Python (`fmt.price_level`) against the portfolio mart | Dropped on 2026-12-15: the price and discount section of the Genres page was dropped (my decision), so the function was never written and there is nothing to check. | dropped | 2026-12-15 |
| C20 | Games | The "Released" tile in the About block (G3) | SQL (`MART_GAME_PROFILE`): Europa Universalis: Rome - Gold Edition 2008 (`18 Dec, 2008`), Transport Fever 3 2026 (`29 Sep, 2026`), Guardians of the Wild Sky NULL and `Coming soon`, Afterworld NULL and `To be announced`. Page on localhost (my word, 2026-12-15): Stellaris `2016` (my screenshot), Europa Universalis: Rome - Gold Edition `2008`, Transport Fever 3 `2026`, Guardians of the Wild Sky `Coming soon`, Afterworld `To be announced`. All five match. Snowflake: not looked at yet (G12). | match | 2026-12-15 |
| C21 | Genres | How much one big game pulls the genre average (G7) | SQL, run of 2026-12-15 about 12:08 (my CSV): the biggest game has more than half of the players now in RPG (Crusader Kings III, 82.3% of 12,811), Adventure (BATTLETECH 64.7% of 1,059), Action (BATTLETECH 90.6% of 756) and Indie (Prison Architect 50.1% of 884). Strategy and Simulation: Hearts of Iron IV, 32.6% and 32.3%. The genres with fewer than 4 games have 100% (one game) or no share (Racing: 0 players, so no percent). `Massively Multiplayer` has no player data, so it is not in the result. The games with player data (63, 28, 24, 15, 11, 6, 3, 3, 1, 1) equal the "Games with player data" column of the page table. | finding | 2026-12-15 |
| C22 | Games | A genre card says the same number of games as the page shows for that genre | SQL: the games with that exact genre in `MART_GAME_DETAIL` (newest run) against `game_count` of `MART_GENRE_COMPARISON`, per genre. They must be equal. Page: the count on a card against the number of rows of the table after picking it. | open | 2026-12-15 |

The SQL of each check is in the section with the same ID.

The three examples from [doc 17](17_dagster_plan.md), section 6.1, are C2 (games in the newest run), C4 (price bands) and C10 (the change of one game since the previous run).

### C1 Newest run

```sql
select $run as load_id,
       convert_timezone('UTC', 'Europe/Stockholm',
           to_timestamp_ntz(try_to_number(split_part($run, '.', 1)))) as started_stockholm,
       datediff('minute',
           to_timestamp_ntz(try_to_number(split_part($run, '.', 1))), sysdate()) as age_minutes;
```

`to_timestamp_ntz` does not accept a decimal number, so the query takes the whole seconds of the `load_id` (the digits before the dot) as a plain number. The fraction does not matter for a start time in minutes.

The page says `started ... (Stockholm time), N d H h ago`. The start must be the same. The age must be close to `age_minutes` (the page is cached for 5 minutes).

### C2 Games in the run

```sql
select count(*) as rows_in_run, count(distinct steam_appid) as games
from MART_GAME_DETAIL
where load_id = $run;
```

Both must be 81. The Game tab selector must list 81 names.

### C3 The five splits

```sql
select group_type, group_value, game_count, total_reviews, pct_positive,
       recent_total, pct_positive_recent
from MART_PORTFOLIO_OVERVIEW
where load_id = $run
order by group_type, group_value;

select group_type, count(*) as groups, sum(game_count) as games
from MART_PORTFOLIO_OVERVIEW
where load_id = $run
group by group_type;
```

Every row of the first query is a row of a table on the Portfolio tab (the page sorts them in its own order). The second query must give 81 for each of the five types, and the page says `81 games in this split` under each.

### C4 Splits recomputed from the game mart

I rebuild the groups from `MART_GAME_DETAIL`. This is my reading of the rules in [doc 16](16_dbt_marts.md), not a copy of the dbt SQL. If something does not match, the rule may be the difference, so I read the mart SQL before I call it a bug.

```sql
-- price levels (regular price)
select case when is_free then 'Free'
            when price_initial is null then 'No price'
            when price_initial < 10 then 'Under 10'
            when price_initial < 20 then '10 to 19.99'
            when price_initial < 40 then '20 to 39.99'
            else '40 and above' end as band,
       count(*) as games, sum(total_reviews) as total_reviews
from MART_GAME_DETAIL where load_id = $run
group by band order by band;

-- free or paid, and released or coming soon
select is_free, coming_soon, count(*) as games, sum(total_reviews) as total_reviews
from MART_GAME_DETAIL where load_id = $run
group by is_free, coming_soon order by is_free, coming_soon;

-- discount
select case when discount_percent is null then 'No data'
            when discount_percent > 0 then 'Discount'
            else 'No discount' end as discount,
       count(*) as games
from MART_GAME_DETAIL where load_id = $run
group by discount order by discount;
```

The release years cannot be rebuilt from `MART_GAME_DETAIL`, because it has no release year. For the years I only have the sum of 81 (C3).

### C5 A group percent from the game rows

```sql
select is_free, count(*) as games, sum(total_reviews) as reviews,
       round(100 * sum(pct_positive / 100 * total_reviews)
             / nullif(sum(total_reviews), 0), 1) as pct_positive_again
from MART_GAME_DETAIL
where load_id = $run
group by is_free;
```

The percent per game is rounded to one decimal, so I accept a difference of up to 0.1 points from the `Free` and `Paid` rows of the page.

### C6 Genres

```sql
-- what the page shows
select genre, game_count, coming_soon_games, total_reviews, pct_positive,
       games_with_player_data, avg_player_count
from MART_GENRE_COMPARISON
where load_id = $run
order by game_count desc, genre;

-- the same, rebuilt from the game mart
select trim(g.value::string) as genre,
       count(*) as game_count,
       count_if(coming_soon) as coming_soon_games,
       sum(total_reviews) as total_reviews,
       count(player_count) as games_with_player_data,
       round(avg(player_count), 0) as avg_player_count
from MART_GAME_DETAIL,
     lateral flatten(input => split(genres_text, ','), outer => true) g
where load_id = $run
group by genre
order by game_count desc, genre;
```

### C7 Genres add up to more than the games

```sql
select count(*) as genres, sum(game_count) as sum_of_genre_rows
from MART_GENRE_COMPARISON
where load_id = $run;
```

The sum must be bigger than 81 (it was 165 on 2026-11-20). The page must show **no** total row and must say why.

### C8 A genre with no reviews

```sql
select genre, game_count, total_reviews, pct_positive
from MART_GENRE_COMPARISON
where load_id = $run and pct_positive is null;
```

Each genre in the result must say `no data` on the page, not `0.0%`. On 2026-11-20 this was `Massively Multiplayer`.

### C9 One game by hand: Stellaris

The Steam number of Stellaris is 281990, the one I used in the tests.

```sql
select name, price_initial, price_final, discount_percent,
       total_reviews, pct_positive, recent_total, pct_positive_recent,
       player_count, collected_hour_local, pct_positive_change, player_count_change
from MART_GAME_DETAIL
where steam_appid = 281990 and load_id = $run;
```

Every number in the four blocks on the Game tab, with Stellaris selected, must be in this row.

### C10 The change since the previous run

```sql
select load_id, snapshot_date, snapshot_hour_local, player_count,
       player_count - lag(player_count) over (order by try_to_double(load_id)) as my_change,
       player_count_change,
       pct_positive,
       round(pct_positive - lag(pct_positive) over (order by try_to_double(load_id)), 1)
           as my_pct_change,
       pct_positive_change
from MART_GAME_DETAIL
where steam_appid = 281990
order by try_to_double(load_id) desc
limit 3;
```

In the first row, `my_change` must equal `player_count_change`, and `my_pct_change` must equal `pct_positive_change`. Both are NULL if the language flag differs between the two runs ([doc 16](16_dbt_marts.md), section 3).

### C11 History and the 2026-11-02 line

```sql
select count(*) as runs, min(snapshot_date) as first_day, max(snapshot_date) as last_day
from MART_GAME_DETAIL
where steam_appid = 281990;

select counts_all_languages, count(*) as runs,
       min(snapshot_date) as first_day, max(snapshot_date) as last_day
from MART_GAME_DETAIL
where steam_appid = 281990
group by counts_all_languages;
```

The number of runs must be the number of dots in each history chart. The second query must show `false` ending, and `true` starting, around 2026-11-02, where the dashed line is. A dot has no value in a chart where the column is NULL (no dot, never a dot at 0).

### C12 NULL is never 0

```sql
select name, is_free, coming_soon, price_final, pct_positive, total_reviews,
       player_count
from MART_GAME_DETAIL
where load_id = $run
  and (price_final is null or pct_positive is null or player_count is null)
order by name;
```

For a few of these games, I look at the Game tab. A free game says `Free`, a game with no price says `no price`, and a missing percent or player count says `no data`. A real 0 stays 0.

### C13 Total players now

```sql
select sum(player_count) as total_now, count(player_count) as games_counted
from MART_GAME_DETAIL
where load_id = $run;
```

The "Players now" card, with no filter, must be `total_now`. `games_counted` is the number of games that have a count in this run, so a NULL is not counted as 0. Compare right after the query: the page is cached for about 5 minutes and the newest run changes every hour. The table column "Counted at hour" tells which run the page shows.

### C14 The two highs of the total

```sql
with per_run as (
    select load_id, try_to_double(load_id) as secs, sum(player_count) as total
    from MART_GAME_DETAIL
    where snapshot_date >= '2026-12-13'
      and try_to_double(load_id) <= try_to_double($run)
    group by load_id
)
select max(case when secs > try_to_double($run) - 86400 then total end) as high_24h,
       max(total) as high_since
from per_run;
```

The two cards must be `high_24h` and `high_since`. Each is the highest total of one run. It is not the sum of the highs of single games, because those happened at different hours.

### C15 A filter changes the total

```sql
select sum(player_count) as total_now
from MART_GAME_DETAIL
where load_id = $run
  and array_contains('Strategy'::variant, split(replace(genres_text, ', ', ','), ','));
```

With the genre filter on Strategy, the "Players now" card must be this number. For a category the same query joins `MART_GAME_PROFILE` on `steam_appid` and uses `categories_text`.

### C16 Three games by hand

```sql
select steam_appid, name,
       max(case when load_id = $run then player_count end) as players_now,
       max(case when try_to_double(load_id) > try_to_double($run) - 86400
                then player_count end) as high_24h,
       max(player_count) as high_since
from MART_GAME_DETAIL
where snapshot_date >= '2026-12-13'
  and try_to_double(load_id) <= try_to_double($run)
group by steam_appid, name
order by players_now desc nulls last;
```

Pick three games (a big one, a small one, one with 0) and compare the player bars on the page. An empty value is `no data` on the page, a real 0 is 0.

### C17 Reviews and info of one game

```sql
select d.name, d.price_final, d.total_reviews, d.pct_positive,
       d.recent_total, d.pct_positive_recent,
       p.categories_text, p.website
from MART_GAME_DETAIL d
join MART_GAME_PROFILE p using (steam_appid)
where d.steam_appid = 281990 and d.load_id = $run;
```

The review bars, the price, the App ID, the category pills and the website button of Stellaris must come from this row.

### C18 The category list

```sql
select trim(f.value::string) as category, count(*) as games
from MART_GAME_PROFILE, lateral flatten(split(categories_text, ',')) f
group by 1
order by games desc;
```

This is what the category filter offers. Look for values that do not help (a category that all games have) and values that are not text for people.

### C19 Price level in Python against the portfolio mart

Dropped on 2026-12-15 (see the table row). It would have compared the six counts of `MART_PORTFOLIO_OVERVIEW` (group type `price_level`, newest run) with the counts of a Python function over the games of the same run.

### C20 The "Released" tile

```sql
select name, release_year, release_date_text
from MART_GAME_PROFILE
where release_year = (select min(release_year) from MART_GAME_PROFILE)
   or release_year = (select max(release_year) from MART_GAME_PROFILE)
   or release_year is null
order by release_year nulls last, name;
```

The tile of an old game, a new game and a game that is not out must say the same as this table: the year, or the store text (`Coming soon`, `To be announced`) when the year is NULL. A game with no date at all would say `no data`, never 0. The query returned 6 rows on 2026-12-15 (the oldest, the newest and the 4 games with no year), so no game has both values missing. Closed on 2026-12-15 (my word): I looked at the four games of the table and Stellaris on the page, and all five match.

### C22 The games of a genre card

```sql
select g.genre, g.game_count as card_count, count(d.steam_appid) as games_in_filter
from MART_GENRE_COMPARISON g
left join MART_GAME_DETAIL d
  on d.load_id = g.load_id
 and array_contains(g.genre::variant, split(replace(d.genres_text, ', ', ','), ','))
where g.load_id = $run
group by g.genre, g.game_count
order by g.game_count desc, g.genre;
```

The number on a card comes from the genre mart. The table and the total below it come from the games that have the genre in `genres_text`. The two columns must be equal in every row. A game with several genres counts in each of them.

## 4. The rules of doc 13, on the page

Status of each rule on each part of the Games page. `open` means not looked at yet, so it is not claimed.

| Rule | Genre cards and stat sheet | Totals and table | Game box |
|---|---|---|---|
| NULL is never 0 | tested in code; `Massively Multiplayer` not looked at on the page | open | C12 (open) |
| The review count sits next to the percent | seen on the page (`85.6% positive (1,083,569 reviews)`) | not used | open |
| Nothing is added up across runs | not used | open (C13, C14) | not used |
| Genres are never added together | no total over genres (the card counts overlap, shown in the table) | not used | not used |
| No ranking of games and no list of falling games | not used | open | open |

## 5. Limits

- The unit tests use a fake connection. They do not run the SQL. These checks do.
- The numbers are as old as the last Dagster run. While Dagster is off, the page shows a yellow warning.
- Many years hold only 2 or 3 games, so a percent per year is noisy. The game count is always shown.
- The Snowflake runtime offers an older Streamlit than my PC: 1.52.2, against 1.66 or newer on my PC (checked in ticket A8, 2026-12-14). The folder has its own `environment.yml` for it.
- **How it gets into Snowflake:** by hand in Snowsight today (works, 2026-12-15). The deploy with the Snowflake CLI **works since 2026-12-16** (the app `PARADOX_PERFORMANCE_CLI` in `STEAM_DB.APP`, owned by `STEAM_REPORTER`, two numbers match the other app; how it went is in [doc 20](20_deploy_and_viewer_access.md)). My app of 2026-12-15 is owned by `ACCOUNTADMIN` and sits in `MARTS`, so it runs with far more rights than the marts. The access for my teacher (ticket S3) is back in the plan since 2026-12-16 and **not run yet** ([doc 20](20_deploy_and_viewer_access.md), section 5). The demo and my screenshots stay as plan B. The pipeline that feeds the marts is in [doc 17](17_dagster_plan.md) (the first days of runs, ticket O8, are in its section 5.1), and the picture of the whole platform is in the [README](../README.md).
- **Known limits, not fixed (my decision, 2026-12-15: no more enhancing the dashboard for now):** in Snowflake the pixel font is blocked (it shows as a plain font), the store button and the radio dots are blue, and the first label of the time axis can be cut off. A change of 0 shows with an up arrow (C9, C10). The line under a game says "counted at hour" even when the game has no count (C12). The player history starts on 2026-12-13, so the totals and the highs are only about those days.
- **Not answered by the dashboard (dropped, my decision):** pricing and discounts, release lifecycle (newer against older releases), and the change of reviews over time. The thesis says so.

## 6. Results

Filled in as I run the checks (date, what I saw, and what I changed).

| Date | Check | What I saw | What I did |
|---|---|---|---|
| 2026-12-14 | C1 | `SQL compilation error: invalid type [TO_TIMESTAMP_NTZ(TRY_TO_DOUBLE($RUN))]`. `to_timestamp_ntz` does not take a decimal number. | Changed the SQL to use the whole seconds (`try_to_number(split_part($run, '.', 1))`). It then ran and gave 2026-12-14 08:00:42 and 33 minutes. The error was in the check SQL, not in the dashboard. |
| 2026-12-14 | C9, C10, C12 (Game tab) | A change of zero shows with an up arrow: `+0.0 points` and `+0` (A Game of Dwarves, Stellaris, Galaxy of Pen & Paper +1). The number is right, the arrow looks like growth. | Display only, not fixed yet. To decide. |
| 2026-12-14 | C12 (Game tab) | `Afterworld` has no player count (`no data`), but the line under it says "counted at hour 8". The player row of the game exists with no count, so `collected_hour_local` is filled. | Wording only, not fixed yet. `hour_text` looks only at the hour. To decide. |
| 2026-12-15 | C13, C16 (SQL only) | The total 65,004 equals the sum of the 77 `players_now` values of the game list. | Nothing to change. The page is still to be compared. |
| 2026-12-15 | C18 | The raw Steam key `#category_playable_at_your_own_pace` is in the category list. `Family Sharing` is on all 81 games, so choosing it filters nothing. | Display only, not fixed yet. To decide: hide the keys that start with `#`, and maybe `Family Sharing`. |
| 2026-12-15 | C20 | The Released tile matches SQL for Stellaris (2016) and the four other games. | Nothing to change. |
| 2026-12-15 | C21 | In 4 of the 6 big genres, one game has about half or more of the genre's players now (RPG 82.3%, Adventure 64.7%, Action 90.6%, Indie 50.1%). | The average players per game was badly pulled by one game, so it is not on the page any more (the Genres tab was removed). A finding, kept for the thesis. |
| 2026-12-15 | Page | The Genres tab was replaced by genre cards on the Games page. The category filter and its list (C18) are gone. The chart had a gap after 14:00 (no Dagster runs from 15:00 to 19:00, Wi-Fi) and the newest run was a tiny dot. | Bigger dots, room at the edge and a dashed line across the gap. The solid line still breaks, so a missing hour is never 0. |
| 2026-12-15 | Snowflake | The new Games page (cards, stat sheet, table box, 24 h zoom) runs in Snowflake (my word: "It's working properly in Snowflake"). | Nothing to change. The last upload and screenshots are planned for 2026-12-21. |
| 2026-12-15 | C22, C15 | Not run yet. | Run the SQL of C22 and C15 and write the result here. |
