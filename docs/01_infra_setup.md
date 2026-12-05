# 01 — Infrastructure Setup

## Overview

The **Steam Data Platform** uses Snowflake to store Steam games and reviews data. The infrastructure separates data ingestion, transformation, and reporting so that each component has its own responsibilities and permissions.

This setup follows the architecture from the [Flight Punctuality project — PR #2](https://github.com/indiramahadiva/Flight-punctuality_4_DE25/pull/2), adapted for Steam.

**Progress (2026-12-05):** The Snowflake setup is done and in use. The scripts in `snowflake_setup/` created the warehouse, the database, four schemas, three roles and three service users. dlt loads as `STEAM_LOADER` (since 2026-10-23), dbt builds as `STEAM_TRANSFORMER`, and a `select count(*)` on a mart as `STEAM_REPORTER` worked on 2026-11-19 ([doc 16](16_dbt_marts.md)). The dlt loader user logs in with a key pair ([doc 09](09_key_pair_login.md)). A script that tests that each role is denied what it should not reach (the old plan called it `05_verify_grants.sql`) was not written.

## 1. Snowflake Architecture

| Object | Name | Purpose |
|---|---|---|
| Warehouse | `STEAM_WH` | Provides compute resources for SQL queries. |
| Database | `STEAM_DB` | Stores our Steam data. |
| Raw schema | `STEAM_RAW` | Stores data loaded by dlt. |
| Staging schema | `STAGING` | Stores cleaned data transformed by dbt. |
| Intermediate schema | `INTERMEDIATE` | Stores the star schema (`fact_game_snapshot`, `dim_game`, `dim_date`) and the prep views. Added 2026-11-05 ([doc 13](13_conceptual_model.md)). |
| Marts schema | `MARTS` | Stores analytics-ready data for reporting. |

The warehouse uses the XSMALL size with auto-suspend after 60 seconds and auto-resume enabled to help reduce unnecessary compute costs.

## 2. Snowflake Roles

We separate permissions based on what each tool needs to do.

- **`STEAM_LOADER`** — Used by dlt to load raw data into Snowflake.
- **`STEAM_TRANSFORMER`** — Used by dbt to read raw data and create transformed models.
- **`STEAM_REPORTER`** — Used by Streamlit to read data from the marts schema without modifying it.

Each role has its own service user: `DLT_USER`, `DBT_USER`, and `STREAMLIT_USER`.

This approach follows the **principle of least privilege**, meaning each tool receives only the access it needs.

## 3. Snowflake Setup Scripts

All infrastructure SQL scripts belong in the `snowflake_setup/` folder.

| File | What it does |
|---|---|
| `01_warehouse_database.sql` | Creates the Snowflake warehouse and database. |
| `02_roles.sql` | Creates roles for dlt, dbt, and Streamlit. |
| `03_schemas.sql` | Creates the raw, staging, intermediate and marts schemas. |
| `04_grants.sql` | Assigns the necessary permissions to each role. |
| `05_create_users.sql` | Creates the service users `DLT_USER`, `DBT_USER` and `STREAMLIT_USER` and gives each its default role and warehouse. |
| `06_access_setup.sql` | Checks the access of the loader role: it uses `STEAM_LOADER`, shows the schemas and shows the grants. |
| `test.sql` | A scratch file for the same check (shows `DLT_USER`, then tests the loader role). |

The scripts are numbered because they need to be executed in a logical order. For example, the database must exist before we can create schemas inside it.

## 4. Environment Variables and Security

We use two environment configuration files:

- **`.env.example`** — A template listing the configuration variables required by the project.
- **`.env`** — Stores the actual local credentials and is excluded from Git using `.gitignore`.

Passwords, API keys, and other sensitive credentials must never be committed to GitHub.

## 5. Verification

After executing the infrastructure scripts, these checks confirm that each component has the correct permissions:

1. The warehouse and database exist. **Yes** (every run uses them).
2. All three Snowflake roles and the four schemas exist. **Yes.**
3. dlt has permission to load raw data. **Yes**, it loads as `STEAM_LOADER` ([doc 05](05_games__dlt_ingestion.md)). `06_access_setup.sql` also shows the grants of the loader role.
4. dbt can read raw data and create models. **Yes**, `dbt build` runs as `STEAM_TRANSFORMER`.
5. Streamlit has read-only access to the marts. **Partly checked:** `select count(*)` as `STEAM_REPORTER` returned 1053 rows on 2026-11-19 ([doc 16](16_dbt_marts.md)), and `show future grants in schema STEAM_DB.MARTS` shows `SELECT` for the role. I did not test that the role is denied access to the other schemas.

## 6. Next Steps

The Snowflake infrastructure is in place, and the Steam ingestion with Python and dlt was built on top of it ([doc 05](05_games__dlt_ingestion.md)).

The overall workflow is:

**Steam Data Source → Python + dlt → Snowflake Raw → dbt → Analytics Marts → Streamlit**

Stage 2 adds Dagster on my PC, with one full run every hour: ingestion, then `dbt build` ([doc 15](15_hourly_runs_plan.md), [doc 17](17_dagster_plan.md)). There is no Docker and no Postgres in Stage 2. The Streamlit dashboard is built on my PC first and then runs inside Snowflake. For now I start every run by hand. The staging and intermediate models are views, but the marts are tables, so `dbt build` has to run after every ingestion run.