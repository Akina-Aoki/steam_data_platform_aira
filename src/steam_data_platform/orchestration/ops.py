"""Dagster steps (ops) of the hourly job."""

import dagster as dg

from steam_data_platform.ingestion.pipelines_steam import run_steam_pipeline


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