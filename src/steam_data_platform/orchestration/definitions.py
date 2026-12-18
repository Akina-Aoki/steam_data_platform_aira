"""Dagster entry point: everything Dagster should know about this project."""

import dagster as dg

from steam_data_platform.orchestration.ops import dbt_build, ingest_steam


@dg.job
def hourly_steam_job():
    """Ingest the Steam data, then run dbt build. Step 2 waits for step 1.

    No schedule runs this job any more (Stage 4, saving credits). It is the
    "refresh everything now" button for the day of a demo.
    """
    dbt_build(start=ingest_steam())


@dg.job
def hourly_ingest_job():
    """Only load the Steam data into STEAM_RAW. No dbt, so it is cheap."""
    ingest_steam()


@dg.job
def daily_dbt_job():
    """Only run dbt build. It rebuilds the marts from every run loaded so far."""
    dbt_build()


# Every hour on the hour, Stockholm time. It starts off: I turn it on in the web
# page. The name stays the same as before, so its switch in Dagster stays on.
hourly_steam_schedule = dg.ScheduleDefinition(
    name="hourly_steam_schedule",
    job=hourly_ingest_job,
    cron_schedule="0 * * * *",
    execution_timezone="Europe/Stockholm",
    default_status=dg.DefaultScheduleStatus.STOPPED,
)

# Once a day at 05:30, Stockholm time: half an hour after the hourly load, so the
# two never run at the same time. It starts off too.
daily_dbt_schedule = dg.ScheduleDefinition(
    name="daily_dbt_schedule",
    job=daily_dbt_job,
    cron_schedule="30 5 * * *",
    execution_timezone="Europe/Stockholm",
    default_status=dg.DefaultScheduleStatus.STOPPED,
)

defs = dg.Definitions(
    jobs=[hourly_steam_job, hourly_ingest_job, daily_dbt_job],
    schedules=[hourly_steam_schedule, daily_dbt_schedule],
)
