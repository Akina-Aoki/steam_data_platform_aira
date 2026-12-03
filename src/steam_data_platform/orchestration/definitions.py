"""Dagster entry point: everything Dagster should know about this project."""

import dagster as dg

from steam_data_platform.orchestration.ops import dbt_build, ingest_steam


@dg.job
def hourly_steam_job():
    """Ingest the Steam data, then run dbt build. Step 2 waits for step 1."""
    dbt_build(start=ingest_steam())


# Every hour on the hour, Stockholm time. It starts off: I turn it on in the web
# page only after the hand test (O7).
hourly_steam_schedule = dg.ScheduleDefinition(
    name="hourly_steam_schedule",
    job=hourly_steam_job,
    cron_schedule="0 * * * *",
    execution_timezone="Europe/Stockholm",
    default_status=dg.DefaultScheduleStatus.STOPPED,
)

defs = dg.Definitions(
    jobs=[hourly_steam_job],
    schedules=[hourly_steam_schedule],
)