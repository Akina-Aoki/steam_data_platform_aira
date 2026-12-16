# Steam Data Platform

A data pipeline and a dashboard for the 81 games that Paradox Interactive publishes on Steam. Every hour, Dagster starts a run that loads fresh Steam data into Snowflake with dlt, and then dbt builds the tables that the dashboard reads. The dashboard is a Streamlit app called Paradox Performance, and it runs inside Snowflake.

This is a student project in data engineering. I wrote the docs as I went, so every step has a doc that says what I checked and what I did not check.

**This is an independent student project that uses public Steam data, and it is not affiliated with, endorsed by or connected to Paradox Interactive or Valve.**

## Pipelines

- **Collects** the Steam Store details, review counts, current players, recent reviews and achievements for 81 games.
- **Loads** the raw data into Snowflake with dlt, and keeps every run, so the history grows by one snapshot per hour.
- **Transforms** the raw tables with dbt in three layers (staging, intermediate and marts) and tests them.
- **Schedules** the whole run every hour with Dagster.
- **Shows** the results in Paradox Performance, a Streamlit app with a games page and genre cards.

## Architecture

<p align="center">
  <a href="assets/architecture.svg">
    <img src="assets/architecture.svg" alt="Architecture: Steam endpoints, dlt ingestion, Snowflake with dbt layers, the Streamlit dashboard on the right and Dagster at the bottom" width="100%">
  </a>
</p>

The picture reads from the left to the right, and the moving dashes show the way the data goes. Steam is the source, dlt loads it into Snowflake, dbt shapes it, and the dashboard reads the marts at the end. Dagster is the pink box at the bottom, because it does not hold any data. It only starts the ingestion and then the dbt build, one after the other. A light moves through the boxes in the same order as a real run: schedule, ingestion, dbt, dashboard.

Click the picture to open it at full size.

## Project folders

| Folder | What is in it |
|---|---|
| `src/steam_data_platform/` | The ingestion code (`ingestion/`), the Dagster job (`orchestration/`), the games list (`settings.py`) and the loader login (`connections.py`). |
| `dbt_project/` | The dbt models, tests and macros. |
| `dashboard/` | The Streamlit app and `snowflake.yml` for the deploy. |
| `snowflake_setup/` | The SQL for the warehouse, roles, schemas, grants, users and the app setup. |
| `notebooks/` | One exploration notebook for each Steam source (games, reviews, player counts, recent reviews, achievements). |
| `sql/` | Checks of the star schema and queries I ran in Snowsight. |
| `tests/` | The pytest tests for the connections, the ingestion, the orchestration and the dashboard. |
| `docs/` | One doc for each step of the project (see below). |
| `assets/` | The pictures used in the docs. |



### Snowflake Access Control

Each part logs in with its own user and role, so it can only touch what it needs.

| Part | Role | Can |
|---|---|---|
| dlt loader | `STEAM_LOADER` | Write to `STEAM_RAW`. It logs in with a key pair ([doc 09](docs/09_key_pair_login.md)). |
| dbt | `STEAM_TRANSFORMER` | Read `STEAM_RAW` and build the other schemas. |
| Dashboard | `STEAM_REPORTER` | Read `MARTS` only. The app runs with the rights of its owner, so the owner is this role. |

## Quick start

1. Clone the repo and go into the folder.

   ```powershell
   git clone https://github.com/Akina-Aoki/steam_data_platform_aira.git
   cd steam_data_platform_aira
   ```

2. Install the packages. The project uses [uv](https://docs.astral.sh/uv/), and `pyproject.toml` asks for Python 3.12.

   ```powershell
   uv sync
   ```

3. Make your own `.env` from the example and fill in the values. The file is not in Git. The key files for the Snowflake logins stay outside the repo ([doc 09](docs/09_key_pair_login.md)).

   ```powershell
   Copy-Item .env.example .env
   ```

4. Set up Snowflake once, by running the SQL files in `snowflake_setup/` in order (01 to 07). **Not checked:** running them from zero on a new account. I ran them step by step while I built the project.

5. Check that the tests and the lint pass.

   ```powershell
   uv run pytest -q
   ```

   ```powershell
   uv run ruff check
   ```

## Run it

Run these from the repo folder, unless it says otherwise.

| Step | Command | Time and notes |
|---|---|---|
| Load the Steam data | `uv run --env-file .env python -m steam_data_platform.ingestion.pipelines_steam` | About 22 minutes for all 81 games. Run it once an hour at most ([doc 05](docs/05_games__dlt_ingestion.md)). |
| Build the models | `cd dbt_project` and then `uv run --env-file ../.env dbt build` | Add `--select <model name>` to build only one model ([doc 10](docs/10_dbt_sources_staging.md), section 6). |
| Start Dagster | `uv run --env-file .env dagster dev` | Opens on http://127.0.0.1:3000. I turn on `hourly_steam_schedule` in that page ([doc 17](docs/17_dagster_plan.md)). |
| Dashboard on my PC | `uv run streamlit run dashboard/streamlit_app.py` | **Not checked:** this exact line. The app ran on my PC many times, but the command is not written in a doc. The login comes from `.streamlit/secrets.toml`, which is not in Git. |

`dbt deps` installs the dbt packages. I ran it once ([doc 04](docs/04_dbt_foundation.md)), and the exact command line is **not checked**.

### Deploy the dashboard into Snowflake

The Snowflake CLI is installed with `uv tool install snowflake-cli`, so `pyproject.toml` does not change. The login setup and every step are in [doc 20](docs/20_deploy_and_viewer_access.md). From the `dashboard` folder:

```powershell
snow streamlit deploy --replace --prune --connection paradox
```

Checked on 2026-12-16: the first deploy made the app on the container runtime, and the app did not start. I switched it with `ALTER STREAMLIT ... SET RUNTIME_NAME = 'SYSTEM$WAREHOUSE_RUNTIME'` (doc 20, step 6b), and then it ran. Uploading the files by hand in Snowsight works too ([doc 18](docs/18_dashboard.md)). Streamlit in Snowflake runs Streamlit 1.52.2, which is older than the version on my PC.


## Documentation

Each doc was written when I finished the step, so they follow the order I built the project in.

| Guide | Description |
|---|---|
| [01 Infrastructure setup](docs/01_infra_setup.md) | How Snowflake is split into ingestion, transformation and reporting, each with its own permissions. |
| [02 Snowflake setup](docs/02_snowflake_setup.md) | The SQL scripts that make the warehouse, database, roles and schemas. |
| [03 Users and dbt initialization](docs/03_snowflake_users_dbt_initialization.md) | The three users and roles, and how dbt Core was started. |
| [04 dbt foundation](docs/04_dbt_foundation.md) | Setting up dbt against Snowflake before any model existed. |
| [05 Games ingestion](docs/05_games__dlt_ingestion.md) | Loading the game details from the Steam `appdetails` endpoint with dlt. |
| [06 Reviews ingestion](docs/06_reviews__dlt_ingestion.md) | Loading the review summary from `GetAppReviews`. |
| [07 Player counts ingestion](docs/07_player_counts__dlt_ingestion.md) | Loading the number of current players from `GetNumberOfCurrentPlayers`. |
| [08 Code guide for `steam.py`](docs/08_steam_py_code_guide.md) | A walk through the ingestion code, function by function. |
| [09 Key-pair login](docs/09_key_pair_login.md) | How the dlt loader logs in to Snowflake with a key and not a password. |
| [10 dbt sources and staging](docs/10_dbt_sources_staging.md) | The dbt sources and the five staging views. |
| [11 Recent reviews ingestion](docs/11_review_recent__dlt_ingestion.md) | Loading the reviews of the last 30 days. |
| [12 Achievements ingestion](docs/12_achievements__dlt_ingestion.md) | Loading the global achievement percentages. |
| [13 Conceptual model](docs/13_conceptual_model.md) | The business areas, the questions the data can answer, and the ones it cannot. |
| [14 dbt intermediate layer](docs/14_dbt_intermediate.md) | The star schema: `fact_game_snapshot`, `dim_game` and `dim_date`. |
| [15 Hourly runs plan](docs/15_hourly_runs_plan.md) | The plan for one full run every hour, and how it went. |
| [16 dbt marts](docs/16_dbt_marts.md) | The four marts, and why the dashboard only reads from them. |
| [17 Dagster plan](docs/17_dagster_plan.md) | The Dagster job and schedule. The results of the first days (ticket O8) are in section 5.1. |
| [18 Dashboard](docs/18_dashboard.md) | The Streamlit app, and how I checked every number against Snowflake. |
| [19 End-of-day routine](docs/19_snowflake_end_routine.md) | How to stop spending Snowflake credits at the end of the day and keep Dagster running. |
| [20 Deploy and viewer access](docs/20_deploy_and_viewer_access.md) | The deploy with the Snowflake CLI. The deploy with the Snowflake CLI, and the plan for my teacher's viewer access (not run yet). |

