# Dashboard: Steam Data Platform

## Overview

The dashboard is a Streamlit app in `dashboard/`. It reads the three marts in `STEAM_DB.MARTS` as `STEAM_REPORTER` and nothing else ([doc 16](16_dbt_marts.md)). It has three tabs and a freshness banner. This document records how I checked every number on it against SQL. A wrong number on a dashboard is worse than no dashboard.

**Status (2026-12-14):** the code is written and the unit tests pass. The checks C1 to C12 were run on 2026-12-14 against the run `1797231642.6827362` (role `STEAM_REPORTER`). Most numbers match the SQL. Still open: C2 (the number of names in the Game selector was not counted) and C12 (the free game `Knights of Pen and Paper 2: Fre...` was not seen on the Game tab). Two display problems were found and are not fixed yet (see section 6). The warning box of C1 was not seen, because it needs a run older than 2 hours.

`Steam Data → dlt → STEAM_RAW → dbt → MARTS → Streamlit (first on my PC, then in Snowflake)`

## 1. How the app is built

| File | What it does |
|---|---|
| `streamlit_app.py` | Page setup, the connection, the newest run, the freshness banner, the three tabs |
| `data.py` | All SQL. One function per question. `latest_run()` is the one definition of "now". |
| `fmt.py` | How a value is written. A missing value is `no data`, never 0. |
| `charts.py` | Two chart builders: bars and the history dots |
| `theme.py` | Colors, the split list, constants |
| `tab_portfolio.py`, `tab_genres.py`, `tab_game.py` | One tab each, with one `render` function |

Tests: `tests/test_dashboard.py` uses a fake connection, so it tests the code but **not** the SQL against Snowflake. That is why this document exists.

| Decision | Reason |
|---|---|
| "Now" is the newest run, sorted by `try_to_double(load_id)` | `load_id` is text. The hour repeats when the clocks go back, so it is never used for ordering. |
| Values go into the SQL as `?` bind parameters | Streamlit sets the connector to `qmark`. My first try with `%(name)s` failed. |
| Results are cached 5 minutes (`ttl=300`) | A new run shows up without a restart |
| Tabs in one app, not a `pages/` folder | Fewer unknowns for the deploy inside Snowflake |
| History is one dot per run, not joined | Some hours have no run. A line would draw a trend over a gap. |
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
| C3 | Portfolio | The five splits and their numbers | SQL: each of the 5 `group_type` values adds up to 81 games (groups: has_discount 3, release_year 21, free_or_paid 2, status 2, price_level 6). Release years (CSV of 2026-12-14 08:47, 21 groups, 19 years plus `Coming soon` 3 and `To be announced` 1): the rows of 2008 to 2017 (games, reviews, % positive, reviews 30 days, % positive 30 days) are the same as the page table. The page table was cut off after 2017, so 2018 to `To be announced` are not compared column by column. The game counts of those groups agree with the bars of the chart (my reading of the bar heights). The other four splits (CSV of 2026-12-14 08:49, 13 rows): every row, all 5 columns, is the same as the page tables (price level 6 rows, free or paid 2, status 2, discount 3). A NULL percent (`Coming soon`) shows as `no data` on the page. This part reads the same mart as the page, so it checks the page code (sorting, rounding, `no data`), and C4 and C5 are the independent checks. Release years 2019 to `To be announced` (screenshot of the scrolled page table): all rows, all 5 columns, are the same as the CSV (for example 2023: 5, 97,333, 64.5%, 1,444, 76.7%; `Coming soon` 3 and `To be announced` 1 show `no data` for both percents). **Not seen:** the 2018 row in the page table was scrolled out of view, so its review columns are not compared. Its game count (2) agrees with the bar of the chart. | match | 2026-12-14 |
| C4 | Portfolio | Price bands, free or paid, status, discount, recomputed from the game mart | SQL from `MART_GAME_DETAIL`, run `1797231642.6827362`. Price bands (games, reviews): Under 10 27 / 39,909, 10 to 19.99 19 / 67,385, 20 to 39.99 16 / 379,527, 40 and above 11 / 772,291, Free 2 / 30,450, No price 6 / 1,416. Free or paid: Free 2 / 30,450, Paid 79 / 1,260,528 (75 released and 4 coming soon with 0 reviews). Released 77, Coming soon 4. Discount 4, No discount 69, No data 8. All the same as the Portfolio tab. The discount reviews column of the page was not rebuilt by this query. | match | 2026-12-14 |
| C5 | Portfolio | A percent of a group, recomputed from the game rows | SQL from `MART_GAME_DETAIL`: Free 2 games, 30,450 reviews, 92.2%. Paid (not free) 79 games, 1,260,528 reviews, 84.3%. Page: Free 92.2%, Paid 84.3%. | match | 2026-12-14 |
| C6 | Genres | One row per genre, games, coming soon | SQL rebuilt from `MART_GAME_DETAIL` (CSV of 2026-12-14 08:52): 12 genres. The first 10 rows of the page table (Strategy to Free To Play) have the same games, coming soon, reviews, games with player data and average players, for example Strategy 65, 2, 1,166,762, 63, 938. The genre rows add up to 165 games (my arithmetic). The last 2 rows (`Massively Multiplayer`: 1 game, 1 coming soon, 0 reviews, no player data. `Racing`: 1 game, 59 reviews, average players 0) are on the page too (screenshot of the scrolled table): `Massively Multiplayer` 1, 1, 0 reviews, `no data` for both percents and for the average players, and `Racing` 1, 0, 59 reviews, average players `0`. All 12 rows agree with the SQL. The percent and 30 day columns are not rebuilt by this query: they come from the genre mart and show as the mart gives them. | match | 2026-12-14 |
| C7 | Genres | Genres add up to more than the games, and there is no total | SQL on `MART_GENRE_COMPARISON`: 12 genres, the rows add up to 165 games, more than the 81 of the run. Page: the caption says a game with several genres counts once in each of them, so the rows add up to more than the games and there is no total (screenshot). The visible rows of the table have no total row, and `genre_table` in `tab_genres.py` builds no total. The last 2 table rows were not seen on the page. | match | 2026-12-14 |
| C8 | Genres | A genre with no reviews shows `no data` | SQL: the only genre with a NULL percent is `Massively Multiplayer` (1 game, 0 reviews). Page (screenshot): `Massively Multiplayer` shows 0 reviews, `no data` for % positive and for % positive 30 days, and `no data` for the average players, never 0.0%. `Racing` shows `0` average players, a real zero (1 game with a count of 0), and that is not turned into `no data`. | match | 2026-12-14 |
| C9 | Game | One game by hand (Stellaris) | SQL (CSV of 2026-12-14 08:56, run `1797231642.6827362`): Stellaris 49.99 / 49.99, discount 0, 140,998 reviews, 85.2%, last 30 days 1,152 reviews, 45.5%, players 7,677 at hour 8, changes 0.0 and -373. `A Game of Dwarves`: 9.99 / 9.99, discount 0, 371 reviews, 64.2%, last 30 days 134 reviews, 0.7%, players 1 at hour 8, changes 0.0 and 0. The page for `A Game of Dwarves` (screenshot) is the same, number by number. Stellaris on the page (screenshot): price €49.99, regular €49.99, discount 0%, 85.2% of 140,998 reviews with `+0.0 points`, 45.5% of 1,152 reviews, players 7,677 with `-373`, counted at hour 8. All the same as the SQL row. Outside check on the Steam store page of Stellaris (2026-12-14, read by the assistant): "Recent Reviews: Mixed (1,152)", which is the same count as `recent_total`, and "Mixed" fits 45.5%. The percent itself was not read from the store. The formula in `mart_game_detail.sql` is positive divided by positive plus negative, with `nullif` for 0. | match | 2026-12-14 |
| C10 | Game | Change since the previous run | SQL (Stellaris, the last 3 runs, `lag()` over the runs in time order): run `1797231642.6827362` (hour 8): players 7,677 minus 8,050 = -373, `player_count_change` -373, percent 85.2 minus 85.2 = 0.0, `pct_positive_change` 0.0. Run `1797228016.2905898` (hour 7): -777 and -777, 0.0 and 0.0. Run `1797224414.1426268` (hour 6): -233 and -233, 0.0 and 0.0. My own subtraction equals the mart column in all 3 rows. Page (screenshot): `-373` and `+0.0 points`. The previous run is about one hour before, as intended. | match | 2026-12-14 |
| C11 | Game | History: number of dots and the 2026-11-02 line | SQL (Stellaris): 166 runs from 2026-10-23 to 2026-12-14. `counts_all_languages` is false for 4 runs (2026-10-23 to 2026-10-30) and true for 162 runs (2026-11-02 to 2026-12-14), 4 + 162 = 166. So the flag changes between 10-30 and 11-02, where the dashed line is. Page: the dashed line sits at the start of November, with 3 dots before it in the two review charts and the dots after it. 3 dots before the line and not 4 fits doc 16: the run of 10-23 came before `review_summary` existed, so it has no review total and no dot (NULL, never a dot at 0). **Limit:** about 160 dots lie on top of each other after the line, so I could not count the dots one by one against 166. The count is checked only for the part before the line. | match | 2026-12-14 |
| C12 | Game | A missing value shows `no data`, `no price` or `Free`, never 0 | SQL: 8 games have a NULL in price, percent or players. Unreleased with no price: Afterworld, Guardians of the Wild Sky, LEGO Skylines, Prison Architect 2 (0 reviews, no percent, no players). Released with no price: Galaxy of Pen & Paper +1 (70.1%, 334 reviews, 1 player), Majesty 2 Collection (74.3%, 1,082 reviews, 6 players). Free: Crusader Kings II (92.2%, 30,450 reviews, 619 players), Knights of Pen and Paper 2 (0 reviews, no percent, players = 0, a real zero). Page (screenshots): `Galaxy of Pen & Paper +1` shows `no price`, regular price `no price`, discount `no data`, 70.1% of 334 reviews, 1 player. `Afterworld` shows "Not released yet.", `no price`, `no data` for both percents and for players, "of 0 reviews". Its percent chart and its players chart have no dots at all, and its review chart has dots at 0, which are real zeros (0 reviews, not NULL). Not seen yet: the free game with a real 0 players (`Knights of Pen and Paper 2: Fre...`, the name is cut in the SQL result) and `Free` on the page. The screenshot I got was the paid `Knights of Pen and Paper 2` (EUR 7.99, 2,388 reviews), a different game. | open | 2026-12-14 |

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

## 4. The rules of doc 13, on every tab

| Rule | Portfolio | Genres | Game |
|---|---|---|---|
| NULL is never 0 | open | open | open |
| The review count sits next to the percent | open | open | open |
| Nothing is added up across runs | open | open | open |
| Genres are never added together | not used | open | not used |
| No ranking of games and no list of falling games | open | open | open |

## 5. Limits

- The unit tests use a fake connection. They do not run the SQL. These checks do.
- The numbers are as old as the last Dagster run. While Dagster is off, the page shows a yellow warning.
- Many years hold only 2 or 3 games, so a percent per year is noisy. The game count is always shown.
- The Snowflake runtime may offer an older Streamlit than my PC. That is checked in ticket A8.

## 6. Results

Filled in as I run the checks (date, what I saw, and what I changed).

| Date | Check | What I saw | What I did |
|---|---|---|---|
| 2026-12-14 | C1 | `SQL compilation error: invalid type [TO_TIMESTAMP_NTZ(TRY_TO_DOUBLE($RUN))]`. `to_timestamp_ntz` does not take a decimal number. | Changed the SQL to use the whole seconds (`try_to_number(split_part($run, '.', 1))`). It then ran and gave 2026-12-14 08:00:42 and 33 minutes. The error was in the check SQL, not in the dashboard. |
| 2026-12-14 | C9, C10, C12 (Game tab) | A change of zero shows with an up arrow: `+0.0 points` and `+0` (A Game of Dwarves, Stellaris, Galaxy of Pen & Paper +1). The number is right, the arrow looks like growth. | Display only, not fixed yet. To decide. |
| 2026-12-14 | C12 (Game tab) | `Afterworld` has no player count (`no data`), but the line under it says "counted at hour 8". The player row of the game exists with no count, so `collected_hour_local` is filled. | Wording only, not fixed yet. `hour_text` looks only at the hour. To decide. |
