# Conceptual Model and Business Areas: Steam Data Platform

## Overview

This document describes **what the data model is about**, before any tables or columns are built. It lists the things we want to know about (entities), how they connect, and which business questions the data can and cannot answer.

**Status:** Written on 2026-11-05 and updated on 2026-11-06 and 2026-11-16. The star (one fact and two dimensions) is built and tested ([doc 14](14_dbt_intermediate.md)). On 2026-11-06 the single fact was split into three, after a tip from my teacher. On 2026-11-16 I went back to **one fact**, `fact_game_snapshot`, on the branch `feat/one-fact-table`, which was merged into `main` with PR #18 on 2026-11-16. The three-fact version is only in the old commit `71eed57`. Runs are planned **every hour** from now on ([doc 15](15_hourly_runs_plan.md)). On 2026-11-19 the first mart, `mart_game_detail`, was built ([doc 16](16_dbt_marts.md)), and a third mart, `mart_portfolio_overview`, was added to the plan. All three marts were built on 2026-11-19 and 2026-11-20. The genre mart has one row per genre per run. Items marked *proposed* are not agreed. The decisions in section 9 marked *Agreed* were made on 2026-11-05 and 2026-11-16.

`Steam Data → dlt → STEAM_RAW → dbt Staging → dbt Intermediate (facts and dimensions) → dbt Marts → Streamlit`

Staging is done ([doc 10](10_dbt_sources_staging.md)). The star in the intermediate layer is built ([doc 14](14_dbt_intermediate.md)). This document holds the design of the intermediate layer and the plan for the marts.

## 1. The grain

The grain says what **one row** of the fact table means. It is the most important choice in the model.

| Option | One row is | Problem |
|---|---|---|
| **Per run** *(agreed)* | one game in one collection run | None known |
| Per day | one game on one day | Breaks as soon as dlt runs twice on the same day. With hourly runs it would break 24 times a day. |
| Per hour | one game in one clock hour | Breaks when two runs fall in the same hour, and an hour with no run is a gap. A run is not tied to the clock: it starts at some minute and takes about 21 minutes. |

**Why per run:** on 2026-11-05 a query on the staging views showed that each `load_id` is shared by all the tables loaded in that run, with exactly 81 rows per table. The newest two runs have it in all four tables. So `steam_appid` + `load_id` finds the matching row in each table. The date alone does not. A player count row has its own time, and a run takes 10 to 20 minutes. **Agreed on 2026-11-05:** the fact has one row per game per run, and all tables are joined on `steam_appid` + `load_id`, not on the date. A second run on the same day then becomes a second row, not a duplicate. This is also what makes **hourly runs** safe: every run adds one new row per game.

Two runs in one day were tested on 2026-11-16: four runs that day gave four rows per game and no duplicate key. Not tested: a failed run. A warning test, `assert_81_games_per_run`, checks that each run has exactly 81 games in the fact. It passed on 2026-11-16 ([doc 14](14_dbt_intermediate.md)).

## 2. Business areas

This replaces the table in the project proposal. It matches what the data can really answer.

| # | Area | Business value: the question | Data used | Limits |
|---|---|---|---|---|
| 1 | **Portfolio overview** | How big is the catalogue? How does it split by genre, release year, price level, free or paid, released or coming soon? | `games` | Genre needs the genre mart. 81 hand-picked games, not all of Paradox. |
| 2 | **Player engagement** | Which games have the most players now? How do player counts change from one run to the next? | `player_counts` | One moment per run, so the hour matters. 13 runs by 2026-11-16 (the last three one hour apart), and hourly runs are planned. No seasons, the history is too short. "No data" is not 0. |
| 3 | **Player sentiment** | How positive are the reviews of one game? How do the last 30 days compare with all time? | `review_summary`, `review_recent` | Before 2026-11-02 the totals count English reviews only. The review count is always shown next to the percent. No ranking of games by percent positive. |
| 4 | **Pricing and discounts** | How do prices and discounts compare? Do games with a discount have different reviews or players? | `games`, reviews, players | We only see discounts that happen on our collection days. **Not checked yet** whether any exist. |
| 5 | **Release lifecycle** | How do newer and older releases compare in sentiment and players? | `games` (release date), reviews, players | Release dates are parsed from text. Unreleased games are left out of comparisons. |
| 6 | **Genre comparison** | How do genres compare? | Same facts, grouped | Genre comes from the mart. Franchise was dropped, see section 9. |
| 7 | **Change over time per game** | How did the reviews and the player count of one game change from one run to the next? | Change between runs, calculated in a mart | Short history, a few weeks, not seasons. Shown on the game page. There is no list of "falling" games. |
| 8 | **Player progression** *(optional)* | How far do players go? What share of players unlock the achievements? | `achievements` | Only 49 of 81 games have achievements. Very few runs so far. |


## 3. Models

Think of a napkin sketch of a house. It shows the rooms and the doors between them. It does not show the size of the windows or the type of floor.

| Model | What it shows | Example here | Where it lives |
|---|---|---|---|
| **Conceptual** | The things and how they connect. No columns. | "A game has many daily snapshots." | This document |
| **Logical** | Columns, keys and links | `fact_game_snapshot` has `steam_appid` and `load_id` | Section 6 of this document (drawn on dbdiagram.io, source in `dbt_project/models/intermediate/logical_model.dbml`) |
| **Physical** | The real tables in Snowflake | dbt models in `STEAM_DB` | `dbt_project/models/` |

We go in this order so that the business questions decide the tables, and not the other way around.

## 4. Star schema


| Part | What it holds | Everyday comparison |
|---|---|---|
| **Fact** | Measurements that happened (price, reviews, players) | A receipt line: "on this day, this game had this many players" |
| **Dimension** | Descriptions you filter and group by (game, date) | The labels on the receipt: which shop, which day |

We use a **strict star**: every dimension connects directly to the fact. There are no extra tables between a dimension and the fact. It is simple to read and simple to query. 

## 5. Entities


| Entity | Type | Plain meaning | Comes from | In the star? |
|---|---|---|---|---|
| **Game snapshot** | Fact | What we measured about one game in one collection run | `games`, `review_summary`, `review_recent`, `player_counts` | Yes (the centre) |
| **Game** | Dimension | One Paradox game and the facts about it that rarely change | `games` (latest row) | Yes |
| **Date** | Dimension | One calendar day (Stockholm time) | Built by dbt | Yes |
| **Genre** | Concept | A genre label. A game can have several. | `games.genres` (a list) | No. It is split later in a mart. |
| **Achievement** | Concept | One achievement of one game | `achievements` | No. Optional, later. |

### Why Genre is not in the star

A game has several genres, and one genre has several games. This is a **many-to-many** link. A strict star cannot hold it without an extra table.

The genre list stays as a list on the Game dimension. A mart splits it when we need a genre comparison.

| | Tradeoff |
|---|---|
| Good | The star stays simple. No extra tables. |
| Bad | The splitting logic lives in one mart. A second genre question later may repeat it. |
| Rule | A game with 3 genres counts in 3 genre rows. The share of positive reviews per genre is worked out from sums (all positive ÷ all reviews), not as an average of percentages. **Never add the genres together into a portfolio total.** |

## 6. Relationships and logical model

### 6.1 Conceptual relationships

This diagram shows **everything we talk about** in the business. The left box holds the three things that become tables. The right box holds things that are real, but do **not** become their own table.

```mermaid
flowchart LR
    subgraph STAR["The star: these become tables"]
        S["Game snapshot (fact)"]
        G["Game"]
        D["Date"]
    end
    subgraph OUT["Not a table: a column or a mart"]
        GE["Genre"]
        A["Achievement"]
    end
    S -->|many to one| G
    S -->|many to one| D
    G <-->|many to many| GE
    A -->|many to one| G
```

| Link | Meaning | In the logical model |
|---|---|---|
| Game snapshot to Game | A game has many snapshots, one per run | A link on `steam_appid` |
| Game snapshot to Date | A day has a snapshot of every game | A link on `snapshot_date` |
| Game to Genre | A game has several genres | No table. A column, `genres`. A mart splits it. |
| Achievement to Game | A game has many achievements | Not in the model for now |

The conceptual model shows everything we talk about. The logical model (next part) keeps only the star. That is why it looks smaller.

### 6.2 Logical model

![Logical model: fact_game_snapshot in the middle, linked to dim_game and dim_date](../assets/logical_model_1.png)

The picture shows the star only. The three marts have their own picture, `assets/marts.png`, drawn from `dbt_project/models/marts/marts.dbml` (see [doc 16](16_dbt_marts.md)).


### 6.3 What changed from the conceptual model to the logical one

| Conceptual | Logical |
|---|---|
| Genre is an entity | No table. It is the list column `dim_game.genres` (plus `genres_text`). The mart splits it. |
| Achievement is an entity | Not in the model for now |
| Genre mart | `mart_genre_comparison` stands alone, with no arrow. It reads from the star but is not part of it. |
| Game page mart | `mart_game_detail` also stands alone, with no arrow. It is the table Streamlit reads for one game. |
| Portfolio mart | `mart_portfolio_overview` also stands alone, with no arrow. It groups the games of a run, for example by release year or by free or paid. |

### 6.4 Columns of each table

The "comes from" column names the staging view the value is taken from ([doc 10](10_dbt_sources_staging.md)). The star (the fact and the two dimensions) is built, see [doc 14](14_dbt_intermediate.md). All three marts are built ([doc 16](16_dbt_marts.md)).

#### `fact_game_snapshot` (one game in one run)

| Group | Columns | Comes from | Note |
|---|---|---|---|
| Keys | `steam_appid`, `load_id`, `snapshot_date` | `stg_steam__games` (`steam_appid`, `load_id`, `collected_date`) | `steam_appid` + `load_id` is unique. `snapshot_date` is the Stockholm day. |
| Time | `collected_at_utc`, `snapshot_hour_local` | `stg_steam__games` | The time of the `games` row, taken at the start of the run. Rows of other tables in the same run come up to about 20 minutes later. `snapshot_hour_local` is the Stockholm hour (0 to 23) in which the run **started**. It is worked out in the fact from `collected_at_utc`. The dashboard filters by hour with it. |
| Price | `price_currency`, `price_initial`, `price_final`, `discount_percent` | `stg_steam__games` | NULL means no price, never 0. Two released games have no price (known from earlier checks). |
| Status | `is_free`, `coming_soon` | `stg_steam__games` | They can change over time, so they are in the fact and not in `dim_game`. |
| Reviews, all time | `total_positive`, `total_negative`, `counts_all_languages` | `stg_steam__review_summary` | The flag is `false` before 2026-11-02 (English only). The total is positive + negative, so it is not stored. |
| Reviews, last 30 days | `recent_positive`, `recent_negative` | `stg_steam__review_recent` | NULL for runs before this table existed. |
| Players | `player_count`, `has_player_data`, `collected_hour_local` | `stg_steam__player_counts` | NULL means no data, 0 is a real zero. The hour tells when the count was taken. |

Counts are stored, percentages are not. A percentage is worked out from sums later, in the mart or the dashboard.

#### `dim_game` (one game, latest state, 14 columns)

| Group | Columns | Comes from | Note |
|---|---|---|---|
| Identity | `steam_appid`, `name`, `type` | `stg_steam__games` | Latest row per game (this is what `int_steam__games_latest` gives). |
| Release | `release_date`, `release_year`, `release_date_text` | `stg_steam__games` | `release_year` is worked out in dbt. NULL for unreleased games. |
| Store info | `metacritic_score`, `website`, `short_description` | `stg_steam__games` | Checked on 2026-11-06 over 8 runs: `metacritic_score` did not change for any game, so it stays here ([doc 14](14_dbt_intermediate.md)). If it ever changes, it moves to the fact. |
| Lists | `developers`, `publishers`, `genres`, `categories` | `stg_steam__games` | Kept as lists. |
| Readable text | `genres_text` | Built by dbt from `genres` | For example "Strategy, Simulation". |

**Dropped from `dim_game` on 2026-11-16:** `platform_windows`, `platform_mac`, `platform_linux` and `required_age`. No business area in section 2 asks a question that needs them. A column can be added back with one line in `dim_game.sql`.

#### `dim_date` (one Stockholm day)

Built by dbt from the run days in `stg_steam__games` (one row per day that has a run, no `date_spine`, see [doc 14](14_dbt_intermediate.md)). Columns: `date_day`, `year`, `month`, `month_name`, `week_of_year`, `day_of_week`, `is_weekend`. It is used to group by day, week and month. It stays one row per day. The hour of the run is a column in the fact (`snapshot_hour_local`). There is no `dim_hour` table (section 9).

#### `mart_genre_comparison` (one genre in one run)

Not part of the star. **Built on 2026-11-20**, see [doc 16](16_dbt_marts.md). It reads `fact_game_snapshot` and `dim_game`, splits `dim_game.genres` into one row per game per genre, and groups by genre and run. Columns (20): the run (`load_id`, `snapshot_date`, `snapshot_hour_local`), `genre`, `game_count`, `coming_soon_games`, the review counts and percents (all time and 30 days), `players_total`, `games_with_player_data`, `avg_player_count`, `games_with_price` and `avg_price_final`. `pct_positive` is all positive reviews of the genre divided by all its reviews. Rules: a game with several genres counts once per genre, so the genres of a run add up to more than the games (165 against 81 in the newest run). Never add genres together. Unreleased games are in `game_count`. A game with no genre list shows as `No genre`.

#### `mart_game_detail` (one game in one run, for the game page)

Not part of the star. It is the table Streamlit reads for one game, because the dashboard reads `MARTS` only. It has the same grain as the fact, one row per game per run, and it reads `fact_game_snapshot` and `dim_game`. The fact stores counts, so the percentages and the changes are worked out here. **Built on 2026-11-19** with these 20 columns, see [doc 16](16_dbt_marts.md). The marts have their own dbml, `marts.dbml`, in the marts folder.

| Group | Columns | Note |
|---|---|---|
| Keys and time | `steam_appid`, `load_id`, `snapshot_date`, `snapshot_hour_local` | `steam_appid` + `load_id` is unique. The hour is for the dashboard filter. |
| Game | `name`, `genres_text`, `coming_soon`, `is_free` | From `dim_game` and the fact |
| Price | `price_initial`, `price_final`, `discount_percent` | NULL means no price, never 0 |
| Reviews | `total_reviews`, `pct_positive`, `recent_total`, `pct_positive_recent`, `counts_all_languages` | The count is always shown next to the percent. A percent is NULL when there are no reviews. |
| Players | `player_count`, `collected_hour_local` | NULL means no data, 0 is a real zero |
| Change since the previous run | `pct_positive_change`, `player_count_change` | NULL when there is no earlier run, when a value is missing, or when the language flag differs between the two runs. **Decided 2026-11-19 (D1): it compares with the previous run.** With hourly runs the previous run is one hour back, so the change is often 0. "Same hour yesterday" had no partner in any of the 1,053 rows (checked 2026-11-18), so it is left for later. |



#### `mart_portfolio_overview` (one group in one run)

Not part of the star. **Built on 2026-11-20**, see [doc 16](16_dbt_marts.md). Areas 1, 4 and 5 compare **groups** of games: the catalogue split by release year, price level, free or paid, released or coming soon, and games with or without a discount. `mart_game_detail` has one row per game, so it cannot give a group percent from sums. This mart can.

It reads `fact_game_snapshot` and `dim_game`. It is five small group-bys stacked on top of each other (`union all`), each grouping the games of every run by one thing:

| `group_type` | `group_value` examples | Answers |
|---|---|---|
| `release_year` | 2019, 2021, and Coming soon or To be announced for games not released | Areas 1 and 5 |
| `price_level` | Free, No price, Under 10, 10 to 19.99, 20 to 39.99, 40 and above | Areas 1 and 4 |
| `free_or_paid` | free, paid | Area 1 |
| `status` | released, coming soon | Area 1 |
| `has_discount` | yes, no | Area 4 |

Columns: the run (`load_id`, `snapshot_date`, `snapshot_hour_local`), `group_type`, `group_value`, `game_count`, `total_positive`, `total_negative`, `pct_positive` (all positive reviews of the group divided by all its reviews), the same for the last 30 days, `players_total`, `games_with_player_data` and `counts_all_languages`.

Rules: a percent comes from sums, never from an average of percents. Players are added up inside one run, never across runs. For one run and one `group_type`, each game is in one group, so `game_count` adds up to 81. A test checks this.

Decided on 2026-11-19: the price bands use the regular price (`price_initial`), with edges at 10, 20 and 40. A missing price is a band called No price. Free games are a band called Free and are not in the price average. The 4 unreleased games show their store text in `release_year`.

#### `mart_game_profile` (one game, no run)

Not part of the star. **Built on 2026-12-14** (B2) for the Games page, because the dashboard reads `MARTS` only and `dim_game` is in `INTERMEDIATE`. It reads `int_steam__games_latest` (the newest row of each game). It has **one row per game and no `load_id`**, because these values do not change from run to run. Prices, reviews and players are not here (they change every run and live in `mart_game_detail`).

| Group | Columns | Note |
|---|---|---|
| Key and name | `steam_appid`, `name` | `steam_appid` is unique. |
| Info card | `website`, `short_description`, `categories_text` | A missing value is NULL, an empty list is NULL, never an empty text. |
| Release | `release_year`, `release_date_text` | **Added 2026-12-15** (G1, my yes) for the "Released" tile on the Games page. `release_year` is `year(release_date)`, the same rule as `dim_game`. It is NULL for a game with no real date, and then `release_date_text` has the store text (`Coming soon`, `To be announced`). No `not_null` test, because NULL is valid. Checked 2026-12-15: 81 rows, Stellaris 2016, 4 games with NULL (3 `Coming soon`, 1 `To be announced`). The page shows `coalesce(year, text, 'no data')`, and `mart_portfolio_overview` uses the same text in its `release_year` group. |

### What changed from the proposal

| Change | Reason |
|---|---|
| **Removed:** Review behavior (playtime, review language, markets) | We load review totals only, not single reviews. This is a data gap, not a modeling one. State it as a limit in the thesis. |
| **Reworded:** "days, weeks or seasons" is now "runs" and "weeks" | The history starts on 2026-10-23. Seasons need months. |
| **Added:** Player progression | The data already exists. It is optional so the thesis does not depend on it. |
| **Sharpened:** Sentiment and Change over time per game (was "Attention areas") | `review_recent` came after the proposal and gives a real "last 30 days vs all time" signal. |

## 7. How much history do we have?

Row counts per run, from a read-only query on the raw tables (CSV export, 2026-11-16, taken before the three hourly rounds of that day). The first query on 2026-11-05 gave 6, 5, 4 and 2 runs and is out of date.

| Table | Runs | First run day | Rows per run |
|---|---|---|---|
| `games` | 10 | 2026-10-23 | 81 |
| `review_summary` | 9 | 2026-10-26 | 81 |
| `player_counts` | 8 | 2026-10-27 | 81 |
| `review_recent` | 6 | 2026-11-02 | 81 |
| `achievements` | not in that query | | |

The raw `games` table also has one old test row (Portal 2, `steam_appid` 620) with its own `load_id`. Staging removes it, so it is not a run. `fact_game_snapshot` had 10 runs with 81 games each in that export. After the three hourly rounds (11:43, 12:43 and 13:45 on 2026-11-16) it has 13 runs and 1,053 rows, which is 13 x 81 (checked with SQL). Each of those three runs has 81 rows in all four raw tables. The run at 09:41, `1794818498.852425`, was the first one made for the hourly test.

This is why `games` is the base of the fact table. The other tables are joined to it with a **left join**, so early runs are kept and the missing values stay NULL.

## 8. Things that are easy to miss

| Topic | What to remember |
|---|---|
| **NULL is not 0** | A missing price, a missing player count and a game without achievements all stay NULL. A real 0 is a real number. |
| **Language switch** | Review totals before 2026-11-02 count English only. A chart of totals jumps on that day. Use `counts_all_languages` in every trend and every change calculation. |
| **Never add up cumulative numbers** | `total_reviews` is a running total. `recent_total` covers 30 days, and two runs share 29 of them. Sum games inside one run, never across runs. |
| **"Now" means the latest run** | Every "current" number on the dashboard uses the newest run only. |
| **Player counts depend on the hour** | Runs happen at different hours of the day, and from now on every hour. Keep the hour next to the count. `snapshot_hour_local` is the hour the run **started**. `collected_hour_local` is the hour of the count itself, up to about 20 minutes later. |
| **Gaps in the time axis** | Runs are not always regular. A missed hour (for example the PC was asleep) or a missed day leaves a gap. A line chart would draw a straight line over it and look like a trend. Use markers. |
| **Prices** | Prices are in euros (store country Sweden). A free game and a missing price are different things. Decide whether averages include free games. |
| **Percentages** | The fact stores the counts, not the percentages. A percentage of totals is correct. An average of percentages treats a game with 3 reviews like a game with 30,000. The dashboard shows the review count next to every percent, and there is no ranking of games, so no minimum is needed (section 9). |
| **Things that change over time** | `coming_soon`, `is_free` and prices live in the fact. The Game dimension keeps only things that rarely change, so old snapshots do not show today's value. |
| **Time zones** | `snapshot_date` is the Stockholm day. Snowsight shows Pacific time. Use the date column, not the timestamp, for charts. |
| **Completeness test** | A run should have exactly 81 games. The warning test `assert_81_games_per_run` catches a partial load. It has the 81 written into it. |
| **Correlation** | Reviews and players are indicators, not sales. The thesis shows relationships, not causes. |

## 9. Decisions

| Decision | Status | Reason |
|---|---|---|
| Strict star schema | Agreed | Simple project, simple queries |
| Genre is split in a mart, not stored as a bridge table | Agreed | Fewer tables. The tradeoff is in section 5. |
| Grain is one row per game per run, joined on `steam_appid` + `load_id` | Agreed | Same `load_id` in all tables, supports a second run on one day. A `unique` test on (`steam_appid`, `load_id`) guards it. |
| The fact stores counts, not percentages | Agreed (built) | Percentages cannot be added or averaged correctly. The fact holds counts only. |
| Change between runs (LAG) is calculated in a mart, not in the fact | Agreed (built 2026-11-19) | The fact stays as plain measurements. `mart_game_detail` does it with `lag()`. |
| Achievements stay out of the star for now | Proposed | Only 49 games, area 8 is optional |
| Facts and dimensions live in the intermediate layer | Agreed | The proposal says so, and the thesis follows the proposal. `fact_game_snapshot`, `dim_game` and `dim_date` are built in `INTERMEDIATE`. Marts read from them. **Consequence:** the Streamlit role `STEAM_REPORTER` can read only `MARTS` today (`snowflake_setup/04_grants.sql`), so the dashboard reads marts, not the star directly. So the dashboard gets its data from a mart for the game page (see the next row). |
| Streamlit reads only `MARTS`. A mart `mart_game_detail` serves the game page. No change to Snowflake grants. | Agreed | `STEAM_REPORTER` already has `SELECT` on all current and future tables and views in `MARTS`. `mart_game_detail` is one row per game per run: name, genres, price, review counts, percent positive (all time and last 30 days), player count and change since the previous run. It is a table in `MARTS`, built from the star. The other way, a grant on `INTERMEDIATE`, was not chosen: it would let Streamlit read the star and the prep views directly, make the dashboard code harder and need a Snowflake change. |
| The whole intermediate layer stays a **view** | Agreed | One rule, no exceptions, and `dbt_project.yml` does not change. Views are always fresh, and with 81 games the speed cost is small. Reference repos: the lecture repo made its fact and dimension tables as tables, the Flight repo has no middle layer, so neither is a direct model. **Revisit** and switch the three star models to `table` if Streamlit feels slow. |
| The dashboard shows one game at a time, with no ranking by percent positive and no "attention" list. No minimum number of reviews or players. | Agreed | A single game page compares nothing, so a small sample cannot mislead as long as the count is shown next to the percent. A "few reviews" label is a display choice for later. Checked on the newest run: 70 of 81 games have 100 or more reviews, 40 have 10 or more recent reviews, 46 of 77 have 10 or more players. If rankings are added later, a minimum is needed then. |
| Franchise is dropped from the whole project | Agreed | Steam has no franchise field, so it needs a hand-made list. From the 81 names, about 15 series cover 48 games (my reading, not a query). That is not enough value for the extra work. Area 6 becomes genre comparison only. Can be added later as a seed CSV and one join, without changing any table. |
| **One fact table:** `fact_game_snapshot`, with `dim_game` and `dim_date`. No `int_steam__game_run`, the joins are inside the fact. | Agreed 2026-11-16 (back to one fact) | On 2026-11-06 the single fact was split into three after a tip from my teacher. On 2026-11-16 I went back to one fact on the branch `feat/one-fact-table`: one table is simpler to read and the mart needs no join between facts. The fact is built from `games` with left joins, so the early runs keep their row and the missing values stay NULL. The branch was merged into `main` with PR #18 on 2026-11-16. The three-fact version is only in the old commit `71eed57`. |
| `dim_game` keeps 14 columns. `required_age` and the three `platform_*` columns are dropped. | Agreed 2026-11-16 | No business area in section 2 needs them. `categories`, `publishers`, `type` and `release_date_text` stay. |
| Runs happen **every hour**, one full run of all 81 games and all five tables. The scheduler is Dagster, later. | Agreed 2026-11-16 | A tip from my teacher, so the dashboard shows more accurate numbers. A full run per hour (not a part of the games) keeps the join on `steam_appid` + `load_id` working. See [doc 15](15_hourly_runs_plan.md). |
| The run hour is a column in the fact, `snapshot_hour_local`. No `dim_hour` table, and no hour in `dim_date`. | Agreed 2026-11-16 | The dashboard can filter by hour on the fact column, and `dim_date` stays one row per day. A "part of day" label can be added in a mart later. |
| A third mart, `mart_portfolio_overview`, for areas 1, 4 and 5 | Agreed 2026-11-19 | These areas compare groups of games. A group percent must come from sums (all positive ÷ all reviews), which belongs in a mart. `mart_game_detail` has one row per game and cannot give it. |
| "Change since the previous run" compares with the **previous run** (D1) | Agreed 2026-11-19 | It works today, and it matches my PDF ("from one run to the next"). "Same hour yesterday" had no partner in 1,053 rows (checked 2026-11-18). It can be added later as two more columns. |
| `mart_game_detail` has the 20 columns of section 6.4 | Agreed and built 2026-11-19 | See [doc 16](16_dbt_marts.md). |
| The marts are rebuilt by hand with `dbt build` for now | Agreed 2026-11-19 | A mart is a table, so it goes old after each ingestion run. Dagster does it in Stage 2 ([doc 17](17_dagster_plan.md)). |
| Price bands in `mart_portfolio_overview`: Under 10, 10 to 19.99, 20 to 39.99, 40 and above, plus Free and No price | Agreed 2026-11-19 | Based on the regular price (`price_initial`), so a sale does not move a game. The edges are fixed, so the history of a chart never changes. In the newest run the paid bands hold 27, 19, 16 and 11 games. 59.99 (2 games) is not its own band, because 2 games are noise. |
| `mart_genre_comparison` has one row per genre per run (D2) | Agreed 2026-11-20 | Same grain as the other marts, no rule for picking a run, and the hour stays next to the player numbers. Doc 13 first said one genre per day. |
| Unreleased games count in the genre `game_count`, with a column `coming_soon_games` | Agreed 2026-11-20 | Area 1 needs the whole catalogue by genre. They add only NULL to reviews, players and price, so no comparison changes. |

## 10. Things in the project proposal that no longer match

| In the proposal | Doing |
|---|---|
| "about 82 Steam apps" | 81 games in `GAME_APPIDS` |
| "selected countries and major airports rather than collecting all flights worldwide" | This sentence comes from the Flight-punctuality project. It does not belong in the Steam proposal and should be removed. |
| Review behavior as a business area | Removed, see section 6 |
| "Franchise" comparison (business area and dimension) | Dropped, see section 9. The area is now genre comparison only. |
| Rankings of games by sentiment and a list of games with falling sentiment or players | Not planned. The dashboard shows one game at a time, see section 9. Areas 3 and 7 are reworded to match. |
| "player reviews" as a source | We load review totals only, not single reviews |
| Airflow, PostgreSQL and Docker Compose as Stage 2 | Dagster instead, on my PC, with no Postgres and no Docker (decided 2026-11-26). Runs are done by hand for now, planned every hour ([doc 15](15_hourly_runs_plan.md), [doc 17](17_dagster_plan.md)). The dashboard ends up inside Snowflake. |

## 11. Next steps

| Step | What |
|---|---|
| 1 | Agree on the open items in section 9. **Done on 2026-11-05**, no row is marked Open. The grain was agreed too, so two runs on one day are no longer a problem. Rows marked *Proposed* (change in a mart, achievements) are confirmed when we build. |
| 2 | Logical model: drawn on dbdiagram.io (section 6.2). **Done.** |
| 3 | Build the intermediate models (all views): `int_steam__games_latest`, `dim_date`, `dim_game` and `fact_game_snapshot`. **Done on 2026-11-16**, the whole-project `dbt build` gave `PASS=60 WARN=0 ERROR=0`. |
| 4 | Build the marts one at a time, because Streamlit reads `MARTS` only: `mart_game_detail` (**done 2026-11-19**, [doc 16](16_dbt_marts.md)), then `mart_portfolio_overview` (**done 2026-11-20**), then `mart_genre_comparison` (**done 2026-11-20**). D1 (the previous run) and D2 (one row per genre per run) are decided. |
| 5 | Write the doc for the intermediate layer. **Done**, see [doc 14](14_dbt_intermediate.md). |
| 6 | Hourly runs by hand: **done on 2026-11-16** (three runs in a row, [doc 15](15_hourly_runs_plan.md)). Dagster comes later. |
