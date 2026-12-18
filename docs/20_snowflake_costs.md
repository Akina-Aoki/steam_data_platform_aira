# Snowflake costs: where the money goes and what I learned

This page explains how Snowflake charges for my project, how to look at the costs in Snowsight, and what I learned in December 2026 when my trial balance fell faster than I expected. It is written for someone who has never opened the cost pages before. The daily shutdown steps are in [doc 19](19_snowflake_end_routine.md), and the Dagster setup is in [doc 17](17_dagster_plan.md).

## 1. What costs money

Snowflake sells compute in **credits**. A credit is a unit of work time, and the trial gives me a dollar balance ($400) that credits are taken from. My project uses two things that burn credits, and a third that is almost free.

| Thing | What it does in my project | When it costs credits |
|---|---|---|
| The **warehouse** `STEAM_WH` | Runs the dlt load and `dbt build` every time Dagster starts a run | Only while it is awake. It sleeps after 60 seconds without queries and wakes by itself when a query arrives |
| The **compute pool** `SYSTEM_COMPUTE_POOL_CPU` | Runs the Streamlit dashboard inside Snowflake | Every hour it is switched on, about 0.11 credits an hour, even if nobody clicks anything |
| **Storage** | Holds the tables | A tiny amount at my size. I ignore it |

The compute pool is the one that surprises people. A warehouse wakes up for a query and goes back to sleep. A compute pool stays on until it is told to stop, and the Streamlit app tells it to stop only after three idle days. That setting belongs to the app service and is called `auto_suspend_secs`.

## 2. How to see the costs

There are four places to look. Use the first one for a quick check and the others when something looks wrong.

| Where | What it shows | How late is it |
|---|---|---|
| The **trial box**, bottom left of Snowsight | Dollars left and days left | A few hours |
| **Admin, Cost management** in Snowsight (needs `ACCOUNTADMIN`) | Credits per service in charts | A few hours |
| `SNOWFLAKE.ACCOUNT_USAGE.METERING_DAILY_HISTORY` | Credits per day, split by service type | Up to a few hours. Read yesterday, not today |
| `INFORMATION_SCHEMA.WAREHOUSE_METERING_HISTORY` | Credits per hour for one warehouse | Almost live |

This query shows the last three days, split by service. The pool appears as `SNOWPARK_CONTAINER_SERVICES` and the warehouses as `WAREHOUSE_METERING`:

```sql
SELECT usage_date, service_type, ROUND(SUM(credits_used), 2) AS credits
FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_DAILY_HISTORY
WHERE usage_date >= DATEADD(day, -3, CURRENT_DATE())
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
```

This one shows the hourly cost of the warehouse, which is the quickest way to see what a Dagster run really costs:

```sql
SELECT start_time, credits_used
FROM TABLE(STEAM_DB.INFORMATION_SCHEMA.WAREHOUSE_METERING_HISTORY(
    DATE_RANGE_START => DATEADD('hour', -8, CURRENT_TIMESTAMP()),
    WAREHOUSE_NAME => 'STEAM_WH'))
ORDER BY start_time;
```

Two details are easy to miss. The times in this second result are in California time (`-0800`), so Stockholm is nine hours later. And a **pool** shows up only in the first query, because it is not a warehouse.

To see the real price of a credit, divide the change in the trial box by the credits of the same period. On 2026-12-17 and the morning after, about 10 credits took the balance from about $305 to $257, so one credit costs me about $4.70. This is an estimate, because I have not confirmed my Snowflake edition. The price table for my region lists $2.40, $3.60 and $4.80.

## 3. What happened in December

On 2026-12-18 the trial box said $257 of $400. The final demo is on 2027-01-07, twenty days later, so I can spend about 55 credits, or **2.7 credits a day**. The usage query showed that I was far above that.

| Day | Warehouse (`STEAM_WH`, Dagster) | Compute pool (dashboard) | Total |
|---|---|---|---|
| 14 Dec | 5.37 | 0 | 5.4 |
| 15 Dec | 2.32 | 0 | 2.3 |
| 16 Dec | 4.72 | 1.62 | 6.3 |
| 17 Dec | 6.25 | 2.64 | 8.9 |

```mermaid
xychart-beta
    title "Credits per day (bars) against what I can afford (line)"
    x-axis ["14 Dec", "15 Dec", "16 Dec", "17 Dec"]
    y-axis "Credits" 0 --> 10
    bar [5.4, 2.3, 6.3, 8.9]
    line [2.7, 2.7, 2.7, 2.7]
```

The pool explained part of it. Once I published the dashboard it ran 24 hours a day, because nothing ever told it to stop, and that was about 2.6 credits a day for an app nobody was using. I limited the pool to one machine and suspended it by hand. Now it wakes up only when someone opens the app.

The warehouse was the second part, and here my first explanation was wrong. I assumed that the hourly `dbt build` was the expensive step, so I split the Dagster job: the Steam load still runs every hour, and `dbt build` runs once a day at 05:30. The first run after the split showed that this was not the main cost:

- The load (`ingest_steam`) takes about 21 minutes, because dlt asks the Steam API for 81 games and several data types, and Steam limits how fast it answers.
- `dbt build` took only about one minute of the old 22-minute run. The split removed that minute from 23 runs a day, so it saved very little.
- The hourly warehouse credits, measured on a quiet morning, are small and steady:

```mermaid
xychart-beta
    title "STEAM_WH credits per hour, 2026-12-18 (Stockholm time)"
    x-axis ["04:35", "05:35", "06:35", "07:35", "08:35", "09:35", "10:35", "11:35"]
    y-axis "Credits" 0 --> 0.1
    bar [0.059, 0.062, 0.059, 0.061, 0.090, 0.067, 0.047, 0.068]
```

That is about 0.06 credits an hour, or about **1.5 credits a day**, which is roughly $7. It fits the budget. The high days in the first table most likely included my own work on those days (manual `dbt build` runs and dashboard tests), and not only the hourly runs. I have not proven this, and the measure covers only eight hours. The full day of 2026-12-18 is the proper check.

## 4. What I learned

1. **Measure before you guess.** I guessed that `dbt build` was the expensive part, and the numbers showed it was not. A two-minute query told me more than an hour of reasoning.
2. **A compute pool has no credit quota.** The only controls are the number of machines (`MAX_NODES`), an idle timer (`AUTO_SUSPEND_SECS`) and a manual `ALTER COMPUTE POOL ... SUSPEND`. The idle timer of the Streamlit app itself is separate and was set to three days.
3. **A resource monitor covers warehouses only.** It cannot watch a pool. A resource monitor with a *suspend* action would also stop Dagster, because Dagster uses a warehouse. I use `project_alert_rm`, which only sends a notification at 50, 75 and 100 percent of 40 credits a month.
4. **Removing a viewer does not switch the pool off.** Anyone with access can wake the pool by opening the app, and it then stays on until I suspend it. After someone has looked at the dashboard I check `SHOW COMPUTE POOLS;`.
5. **The first open of the app is slow.** After a suspend, the pool and the app start again, which takes about one to five minutes. I never test this for the first time in front of people.
6. **The dashboard is only as fresh as the last `dbt build`.** It reads the `MARTS` schema, and with a daily build the data can be up to 24 hours old. Before a demo I run `daily_dbt_job` by hand.
7. **The usage views arrive late and use other time zones.** I read the credits of *yesterday* in the morning, and I convert California time to Stockholm time when I read the hourly view.

## 5. What to do when the balance falls too fast

```mermaid
flowchart TD
    A[The trial box fell faster than expected] --> B{SHOW COMPUTE POOLS: is the pool ACTIVE?}
    B -- Yes --> C[Suspend it by hand and find out who opened the app]
    B -- No --> D{Daily query: is the warehouse above about 2 credits?}
    D -- Yes --> E[Check the hourly query, then load every 3 hours instead of every hour]
    D -- No --> F[Look for my own heavy work: manual dbt builds and testing]
```

Loading every 3 hours would cut the number of runs from 24 to 8 a day, and the warehouse cost would fall to about a third. The price is a data point every 3 hours instead of every hour. It is a one-line change to the cron schedule in `src/steam_data_platform/orchestration/definitions.py`.

## 6. My routine until the final demo

| When | What I do |
|---|---|
| Every morning | Run `SHOW COMPUTE POOLS;` (it must say `SUSPENDED` on a normal day) and run the daily usage query. Write down the trial box |
| Check that Dagster is alive | `http://127.0.0.1:3000`, newest run green, both schedules on ([doc 19](19_snowflake_end_routine.md), section 4) |
| The day before a demo | Open the app once to test the wake-up, run `daily_dbt_job` by hand, take screenshots as a plan B |
| After a demo | End the app session, suspend the pool, and check that it says `SUSPENDED` |
