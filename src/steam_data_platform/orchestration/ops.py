"""Dagster steps (ops) of the hourly job."""

import subprocess
from pathlib import Path

import dagster as dg

from steam_data_platform.ingestion.pipelines_steam import run_steam_pipeline

# This file is in <repo>/src/steam_data_platform/orchestration/, so the repo
# root is three folders up. profiles.yml is inside the dbt project folder.
DBT_PROJECT_DIR = Path(__file__).resolve().parents[3] / "dbt_project"


@dg.op
def ingest_steam(context: dg.OpExecutionContext) -> None:
    """Step 1: load the Steam data into Snowflake STEAM_RAW."""
    load_info = run_steam_pipeline()
    # Log the load ids only. The text of load_info has the Snowflake account
    # and the user name in it.
    load_ids = load_info.loads_ids
    context.log.info(f"Loading Steam data to STEAM_RAW finished, load ids: {load_ids}")
    # A failed load must be a failed Dagster run.
    load_info.raise_on_failed_jobs()


# "start" carries no data. It only makes this step wait for the one before it.
@dg.op(ins={"start": dg.In(dg.Nothing)})
def dbt_build(context: dg.OpExecutionContext) -> None:
    """Step 2: run dbt build, so the marts have the new run."""
    command = [
        "dbt",
        "build",
        "--project-dir",
        str(DBT_PROJECT_DIR),
        "--profiles-dir",
        str(DBT_PROJECT_DIR),
    ]
    # check=False on purpose: we log the output first, then raise our own Failure.
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        errors="replace",
    )
    # Dagster does not capture subprocess output on Windows, so we log it.
    context.log.info(result.stdout)
    if result.stderr:
        context.log.warning(result.stderr)
    # An error test or a failed model must be a failed Dagster run.
    if result.returncode != 0:
        raise dg.Failure(f"dbt build failed with exit code {result.returncode}")