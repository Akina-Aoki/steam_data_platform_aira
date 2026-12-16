# Plan: Dagster and the Dashboard

**Status (2026-12-05):** the Dagster part is done. The job runs by the schedule on my PC, and I wrote down the first days of runs (section 5.1). The dashboard is next, and it is where the project ends. It goes with [doc 15](15_hourly_runs_plan.md), which has the status list. Doc 15 wins if the two disagree.

**Update 2026-11-26:** I decided that Docker, Postgres and Airflow are not part of Stage 2, and that the dashboard ends up **inside Snowflake**, built on my PC first (section 6.2).

**Update 2026-12-05:** the Dagster steps in section 4 are done, except the clean-up (step 9) and the last two checks (the PC awake and the Snowflake credits). I **dropped the chatbot (RAG)**: the project stops at the Streamlit dashboards. The dashboard is not built yet, the first page is being made. The phases and tickets of Stage 2 are in my planning notes (`scratch/`, not in git).

**Update 2026-12-16:** the dashboard is done and **runs inside Snowflake** (I uploaded the files by hand in Snowsight on 2026-12-14, and the new Games page worked there on 2026-12-15). It is in [doc 18](18_dashboard.md): how it is built, and the SQL checks of its numbers. The results of the first days of Dagster (ticket O8) are in section 5.1 below. Dagster has run every hour since 2026-12-13 (my word) and stays on until the presentation on 2026-12-22. The end of day routine is [doc 19](19_snowflake_end_routine.md). The deploy with the Snowflake CLI (ticket S2) **works since 2026-12-16**: the app is in `STEAM_DB.APP` and `STEAM_REPORTER` owns it. How my teacher sees the app (ticket S3): a Snowflake login in my account, set up and tested on 2026-12-16, and my teacher has not tried it yet. The demo and screenshots are plan B.

## 1. The goal in plain words

I want the pipeline to run **by itself, every hour, 24/7**, so the data keeps coming while I do other things. Then I want a **Streamlit dashboard** with numbers I have checked. That is where the project ends. I had thought about a chatbot (RAG) too, from my teacher's drawing and the AI ops lecture, and I dropped it on 2026-12-05.

<p align="center">
  <img src="../assets/mermaid_readme.png" alt="Architecture: Steam endpoints, dlt ingestion, Snowflake with dbt layers, Dagster on the side and the Streamlit dashboard at the bottom" width="520">
</p>

The same picture is in the [README](../README.md). I made it from the Mermaid code of the repo and edited it in mermaid.ai, so it follows the files: Steam endpoints, the five dlt resources, `STEAM_RAW`, the dbt layers, `MARTS`, the Dagster job on the side and a small Streamlit part at the bottom. It has no Airflow, Postgres, Docker, DuckDB or chatbot. **Not checked:** I did not compare every box with Snowflake, and the Dagster "one run at a time" box comes from docs 15 and 17.

**My teacher's drawing:** the pipeline and the marts are in Snowflake. The data frames, LanceDB and the RAG are in a second bracket, Azure. I dropped that part (no chatbot, 2026-12-05). Dagster runs on my PC, 24/7, every hour. I cannot tell from the drawing if the Streamlit app is inside the Azure bracket. The note above it says "dashboard + RAG", and I only build the dashboard. My PDF picture has the Streamlit app inside Snowflake, and I follow that: I build the app on my PC first and then deploy it inside Snowflake. I do not use Azure, Terraform or Docker (decided 2026-11-26). I tell my teacher about the dropped chatbot.

## 2. What I decided

| Topic | Decision | Source |
|---|---|---|
| Where Dagster runs | On my own PC, which stays on 24/7 | I talked to my teacher |
| Where the data lives | Snowflake (raw data and the marts) | the project plan |
| One hour = one run | All 81 games, all five tables, never a part | [doc 15](15_hourly_runs_plan.md) |
| The dashboard | A Streamlit app that reads the marts as `STEAM_REPORTER`. First on my PC, then inside Snowflake. | this plan, see 6.2 |
| Where the app runs | **On my PC first, then inside Snowflake. Decided 2026-11-26.** (On 2026-11-23 I had decided on my PC only, with Snowflake as a later option.) The data and the marts stay in Snowflake. No Azure, Terraform or Docker, and no Postgres. My PDF picture has the app inside Snowflake, and the teacher's drawing shows Azure, so I tell my teacher. | see 6.2 |
| The chatbot | **Dropped 2026-12-05.** The project stops at the Streamlit dashboards. It was my own choice and not in my PDF. | my decision |
| Order | Dagster (done), then check the numbers, then the dashboard | my teacher |

## 3. What Dagster does here

Three words are enough:

| Word | Meaning | Everyday comparison |
|---|---|---|
| **Job** | The list of steps, in order | A recipe |
| **Schedule** | When the job starts. Mine is every hour. | An alarm clock |
| **Daemon** | The part that watches the clock and starts the schedule | Whoever listens for the alarm |

My job has two steps, and the second only starts if the first worked:

1. **Ingest:** call `run_steam_pipeline()` and then `raise_on_failed_jobs()`, so a failed load is a failed Dagster run.
2. **Transform:** run `dbt build`, so the three marts (they are tables) are fresh.

**Why not one big step per table?** My pipeline already does one full run with one `load_id`. I do not change it ([doc 15](15_hourly_runs_plan.md), section 3).

## 4. The steps

The numbers C1 to C6 are the steps in doc 15, section 4C.

| # | What | Files | I know it worked when |
|---|---|---|---|
| 1 | **Get the PC ready for 24/7.** Sleep and hibernate off, set Windows Update active hours, check the network does not go to sleep. | Windows settings | The PC is still awake after a night. **Set up on 2026-12-03 (my word). Not sure yet:** the night of 4 to 5 Dec was fine (19 runs in a row), but on 4 Dec 11:00 to 14:00 the PC needed my password, and on 5 Dec it restarted after an update. I did not check the sleep settings or the up time. |
| 2 | **B1, check the function.** `run_steam_pipeline()` in `pipelines_steam.py` returns the load info. Dagster must call `raise_on_failed_jobs()` on it. | none | **Done on 2026-11-23** (I read the file) |
| 3 | **C1, add Dagster.** A new dependency group `orchestration` with `dagster` and `dagster-webserver`. Look up the current versions then. | `pyproject.toml`, `uv.lock` | `uv run dagster --version` prints a version. **Done 2026-12-03:** `dagster, version 1.13.31`. |
| 4 | **C2, write the definitions.** Two steps (ingest, then `dbt build`), one job, one schedule with the cron `0 * * * *` and the time zone `Europe/Stockholm`. The schedule starts **off**. | `src/steam_data_platform/orchestration/definitions.py` | The job and the schedule show in the Dagster web page. **Done 2026-12-03:** the job `hourly_steam_job` (step `ingest_steam`, then `dbt_build`) and the schedule `hourly_steam_schedule`, which started off. |
| 5 | **C3, one run at a time.** A folder for Dagster's own files (`DAGSTER_HOME`) with a `dagster.yaml` that allows one run at a time. | a `dagster_home/` folder | Two clicks on "launch" make the second run wait. **Done 2026-12-03** with a test job (the second run showed Queued), **and seen again with the real job on 2026-12-04:** the 09:00 run waited until the late 08:37 run ended. |
| 6 | **C4, start it with my settings.** `uv run --env-file .env dagster dev`, with `DAGSTER_HOME` set. | none, a command | The web page opens on localhost. **Done 2026-12-03** (`http://127.0.0.1:3000`). `DAGSTER_HOME` is a fixed folder, so the schedule switch and the run history stay after a restart. I also added `python_logs` to `dagster.yaml`, so the log lines of `steam.py` (like a 429 retry) show in the run log. |
| 7 | **C5, test by hand.** Launch the job once from the web page. Check the new `load_id` has 81 rows in the four raw tables, `dbt build` passes, and the marts have the new run. **Then** turn the schedule on. | none | The check passes, and the next hour starts by itself. **Done 2026-12-03:** the hand run (22:16) had 81 rows in the four raw tables and `dbt build` ended with `PASS=97 WARN=0 ERROR=0`. I turned the schedule on, and the 14:00 run started by itself. |
| 8 | **Watch the first 24 hours** (section 5) | none | 24 runs, or I know why one is missing. **Done 2026-12-05, except the credits:** 26 runs, all Success, and every missing hour has a reason (the PC). See section 5.1. The Snowflake credits are not checked yet. |
| 9 | **C6, clean up.** Remove the empty `orchestration/dags/.gitkeep` and `docker/.gitkeep`. Dagster does not use them, and Docker is not part of Stage 2. | those two files | They are gone. **Done 2026-12-05** (I deleted both files, and the empty folders went with them). |

**Why `DAGSTER_HOME` matters:** if it is not set, `dagster dev` keeps its history in a temporary folder and throws it away when it stops. Then the schedule would be off again after every restart. A fixed folder keeps it.

**Where the code lives** (open decision 2 in doc 15): **decided and done 2026-12-03:** inside the package, in `src/steam_data_platform/orchestration/`. It is installed with the project, and one line in `pyproject.toml` tells Dagster where to look.

**Plain steps, not the lab style.** In my labs, Dagster showed dlt and dbt as "assets", a picture of every table. That looks nice, but it needs the names of the dlt tables and the dbt sources to line up, and that is easy to get wrong. I start with two plain steps. If there is time later, I can move to assets for the picture.

## 5. What to watch while it runs 24/7

| Risk | What happens | What I do |
|---|---|---|
| The PC sleeps or restarts | Hours are missing. After a gap, Dagster runs only the newest missed hour, once and late. It does not run the older ones. | Missed hours are normal ([doc 15](15_hourly_runs_plan.md), section 6). After a restart I start Dagster again. **Seen:** 25 of 50 hours, section 5.1. |
| A run takes more than an hour | The next run waits, so it starts late. `snapshot_hour_local` still shows the real start. | I look at the run times after the first day. **Seen:** 21 to 23 minutes, so no run was longer than an hour. |
| Steam answers 429 | A run can fail, and a failed run loads nothing | I look for 429 in the Dagster logs. If they come, I slow down first. **Seen:** no retry warning in the 25 scheduled runs. |
| Snowflake credits | Every hour wakes the warehouse, and the dashboard uses it too | I check the credit balance after the first day and after the first week. **Not checked yet.** |
| `dagster dev` is a development tool | If it stops, the schedule stops | It is fine for the thesis. I write it as a limit. |
| A `dbt build` that fails | The run is marked failed in Dagster | I read the dbt log in the run. A `warn` test does not fail the run. |

### 5.1 The first days of runs (checked 2026-12-05)

Dagster ran on my PC from 2026-12-03 12:07 to 2026-12-05 15:27. The hour is `snapshot_hour_local`, the Stockholm hour in which the run started. "Minutes" is the run time from the Dagster Runs list (minutes:seconds). "81 rows" comes from one SQL query on `fact_game_snapshot`, grouped by `load_id`. "429" is the search in the Dagster logs (see below).

| Date | Hour | Started | Status | Minutes | 81 rows | 429 | Note |
|---|---|---|---|---|---|---|---|
| 2026-12-03 | 12 | 12:07 | Success | 22:16 | yes | not known | started by hand, its log has no `steam.py` lines |
| 2026-12-03 | 14 | 14:00 | Success | 22:19 | yes | no | first run by the schedule |
| 2026-12-03 to 2026-12-04 | 15 to 7 | - | no run (17 hours) | - | - | - | I shut the PC down and took it out of the house |
| 2026-12-04 | 8 | 08:37 | Success | 22:34 | yes | no | late start: I started Dagster again |
| 2026-12-04 | 9 | 09:00 | Success | 21:48 | yes | no | waited in the queue until 09:00:47 |
| 2026-12-04 | 10 | 10:00 | Success | 22:04 | yes | no | |
| 2026-12-04 | 11 to 14 | - | no run (4 hours) | - | - | - | Dagster was open, but the PC needed my password to go on. I think it slept, not checked |
| 2026-12-04 | 15 | 15:24 | Success | 22:01 | yes | no | late start |
| 2026-12-04 | 16 | 16:00 | Success | 21:32 | yes | no | |
| 2026-12-04 | 17 | 17:00 | Success | 21:36 | yes | no | |
| 2026-12-04 | 18 | 18:00 | Success | 21:45 | yes | no | |
| 2026-12-04 | 19 | 19:00 | Success | 21:39 | yes | no | |
| 2026-12-04 | 20 | 20:00 | Success | 21:38 | yes | no | |
| 2026-12-04 | 21 | 21:00 | Success | 21:38 | yes | no | |
| 2026-12-04 | 22 | 22:00 | Success | 21:38 | yes | no | |
| 2026-12-04 | 23 | 23:00 | Success | 21:35 | yes | no | |
| 2026-12-05 | 0 | 00:00 | Success | 21:35 | yes | no | |
| 2026-12-05 | 1 | 01:00 | Success | 21:50 | yes | no | |
| 2026-12-05 | 2 | 02:00 | Success | 21:27 | yes | no | |
| 2026-12-05 | 3 | 03:00 | Success | 21:42 | yes | no | |
| 2026-12-05 | 4 | 04:00 | Success | 21:32 | yes | no | |
| 2026-12-05 | 5 | 05:00 | Success | 21:37 | yes | no | |
| 2026-12-05 | 6 | 06:00 | Success | 21:34 | yes | no | |
| 2026-12-05 | 7 | 07:00 | Success | 21:31 | yes | no | |
| 2026-12-05 | 8 | 08:00 | Success | 21:40 | yes | no | |
| 2026-12-05 | 9 | 09:00 | Success | 21:29 | yes | no | |
| 2026-12-05 | 10 | 10:00 | Success | 21:44 | yes | no | |
| 2026-12-05 | 11 to 14 | - | no run (4 hours) | - | - | - | the PC updated and restarted by itself, and Dagster does not start again after a restart |
| 2026-12-05 | 15 | 15:05 | Success | 21:39 | yes | no | late start: I started Dagster again |

**What I learned**

1. All 26 runs ended Success, with 81 games each. No run failed, and none was cut.
2. A run takes 21 to 23 minutes (21:27 to 22:34). A run that starts on the hour ends well before the next hour.
3. One run ended after the next hour had started: the late run of 2026-12-04 08:37 ended at 09:00:41. The 09:00 run waited in the queue and started at 09:00:47. So the one-run-at-a-time limit works with the real job, not only with a test job.
4. No 429. The 25 runs by the schedule have no retry warning at all. I searched the Dagster run logs with `grep` for `HTTP 429` and for `(attempt ` (every retry in `steam.py` writes it, also for a timeout or an HTTP 5xx). A test run with a fake 429 line was the control, and it was the only file found. The hand run of 12:07 ran before the log setting existed, so its 429 is not known. This only covers what reaches the Dagster log.
5. After a gap, the first run was late (08:37, 15:24 and 15:05), and the older missed hours were not run later. A late run gets the hour in which it started.
6. 25 of the 50 hours between 2026-12-03 14:00 and 2026-12-05 15:00 have no run. All of them are because of the PC (off, needing my password, or restarted after an update). None is because of a failed run.

**Limits I write down**

- `dagster dev` is a development tool. It does not start again by itself after a restart. While the PC is off, asleep or restarted, hours are missing, and Dagster does not run them later.
- Windows Update can restart the PC. Starting Dagster at logon (stretch ticket X1) would help after a restart, but not when the PC sleeps.
- The dashboard must not draw a line over a gap. It uses markers ([doc 15](15_hourly_runs_plan.md), section 6).
- Not checked yet: the Snowflake credits of the hourly runs.

## 6. After Dagster: the dashboard

### 6.1 Check the numbers

I check **every number on the dashboard** against a SQL query on the marts. Three examples for the first version:

| Dashboard number | How I check it |
|---|---|
| Games in the newest run | 81 |
| Price bands in the newest run | the sums of `mart_portfolio_overview` (on 2026-11-20: 27, 19, 16 and 11, plus 6 and 2) |
| One game's change since the previous run | one game by hand, like Stellaris in [doc 16](16_dbt_marts.md) |

The rules from my docs stay: a missing value is never 0, the review count is always next to the percent, nothing is added up across runs, and genres are never added together.

### 6.2 The Streamlit app: where does it run?

**First step, no decision needed:** build it as a normal Streamlit app on my PC. It reads the marts as `STEAM_REPORTER`. The packages are already in `pyproject.toml` (the `dashboard` group: `streamlit` and the Snowflake connector). This is the fastest way to check the numbers.

**Decided on 2026-11-26: I build the app on my PC first, and then deploy it inside Snowflake.** On 2026-11-23 I had decided to keep everything on my PC, with Snowflake as a later option. I changed it, because my PDF picture has the app inside Snowflake. Azure, Terraform and Docker are not used.

What I read in the Snowflake docs on 2026-11-26 (not tried yet):

- A Streamlit app in Snowflake runs with the rights of its **owner**. So `STEAM_REPORTER` should own it, and then the app can only read `MARTS`. If an admin role owns it, the app can read everything.
- `STEAM_REPORTER` needs a schema where it may create the app (`CREATE STREAMLIT`). It cannot use `MARTS`, because dbt owns that.
- The default way to run (the warehouse runtime) uses my existing warehouse. The container runtime needs a compute pool, and I do not need it.
- Only users of my Snowflake account can open the app. How my teacher sees it is open.
- The app folder must be self-contained: it cannot import my `steam_data_platform` package. So the app gets its own top-level folder, `dashboard/`.
- **Not checked:** if Snowflake offers the Streamlit version I use on my PC (1.66 or newer in `pyproject.toml`). **Checked on 2026-12-14 (ticket A8):** it does not. The warehouse runtime has Streamlit 1.52.2 at most, so `dashboard/environment.yml` pins `streamlit=1.52.2`, and the app showed 1.52.2 in Snowflake. The schema `STEAM_DB.APP` and the rights of `STEAM_REPORTER` are in `snowflake_setup/07_streamlit_setup.sql`. The app first ran from a hand upload. The CLI deploy worked on 2026-12-16. My teacher's access (S3) is set up and tested on 2026-12-16, and my teacher has not tried it yet; the demo and screenshots are plan B.

The options I looked at:

| Option | Good | Careful |
|---|---|---|
| **Inside Snowflake (my PDF). Chosen 2026-11-26.** | Everything stays in one place, with the same roles | I must check the Snowflake docs: which packages exist there, and if the Streamlit version I use on my PC is offered |
| Azure (my teacher's drawing, and my Flight lab). **Not chosen.** | Fits my teacher's drawing. I could deploy it with Terraform for the presentation, then take it down. The data stays in Snowflake, so nothing is lost. | More work (Docker, Terraform), and the dashboard does not need it |
| A front end in Docker on my PC (like the Flight lab). **Not chosen.** | Free. The same Docker setup can later go to Azure. | Only I can see it, and only while the PC is on |
| Only a plain Streamlit app on my PC. **Chosen as the first step only.** | Free and quick | Only I can see it, and only while the PC is on |

The first step is the same for all options. Neither of my lab repos shows an app deployed inside Snowflake.

## 7. What my two lab repos showed me

I read the Dagster parts of both repos on 2026-11-23. I did not read every file.

| | Aira lab | Flight-punctuality lab |
|---|---|---|
| Steps | dlt and dbt as assets, two jobs | dlt and dbt as assets, one job for all assets |
| Schedule | a cron without a time zone, dbt starts when the dlt asset is done (a sensor) | a cron with the time zone `Europe/Stockholm` |
| Start | `dagster dev -f` with a file | `uv run dagster dev` |
| Settings | a local secrets file | `.env` with `uv run --env-file .env` (the same as mine) |
| One run at a time | not found | not found |
| Streamlit in Snowflake | not found (the app runs locally) | not found (the app runs separately) |

**What I take:** the cron with `Europe/Stockholm`, and `uv run --env-file .env dagster dev`. **What is new for me:** the one-run-at-a-time setting and the persistent `DAGSTER_HOME`. I check both in the current Dagster docs when I write them.

## 8. Not decided

| Question | Note |
|---|---|
| Plain steps or assets | I start with plain steps. See section 4. |
| Where the code lives | Decided and done 2026-12-03: inside the package |
| Where the Streamlit app runs | Decided 2026-11-26: on my PC first, then inside Snowflake. See 6.2. |
| A freshness check (a warning when the newest run is more than 2 hours old) | Later, not part of the minimum |
