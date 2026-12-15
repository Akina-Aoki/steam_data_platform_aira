# End-of-day routine: stop spending Snowflake credits, keep Dagster running

Written 2026-12-15. Follow this **every time I stop developing for the day**.

## 1. The idea in plain words

Snowflake has no big "off" button for the account, and I do not need one. What costs money is the **warehouse** `STEAM_WH`, and only **while it is running**. It switches itself off after 60 seconds with no queries (`AUTO_SUSPEND = 60`) and switches itself on when a query arrives (`AUTO_RESUME = TRUE`).

So "turning Snowflake off" means: **stop everything that sends queries**, and let the warehouse go to sleep. Dagster stays on and wakes the warehouse by itself each hour. That is normal and already in the budget.

| Thing | Costs credits? | At the end of the day |
|---|---|---|
| Dagster (`dagster dev` on this PC) | Yes, about 1 to 1.5 credits a day | **Leave it running** |
| The warehouse `STEAM_WH` | Yes, only while it is awake | Let it sleep (check it, section 3) |
| The Streamlit app in Snowflake (session "Active") | Only through its queries | **End the session** |
| The dashboard on my PC (`streamlit run`) | Only through its queries | **Stop it** (Ctrl+C) |
| Open Snowsight worksheets | Only a running query costs | Close them |
| The trial box and the Snowsight pages | No | Nothing to do |

**Budget (from 2026-12-15):** $321 for 42 days is about $7.60 a day, about **2 credits a day** at $3.60 a credit. Dagster alone fits. A heavy testing day (about 5 credits, 2026-12-14) does not fit often.

## 2. The checklist

Do these in order. It takes about 5 minutes.

- [ ] **1. Stop the local dashboard.** Go to the terminal where `streamlit run` is running and press `Ctrl+C`. Close the browser tab of the page.
- [ ] **2. End the app session in Snowflake.** Snowsight, **Projects**, **Streamlit**, open my app. At the top right, the green **Active** button has a small arrow. Click the arrow, then **End session**. It must stop saying Active. Then close the tab.
- [ ] **3. Close the worksheets.** Close the Snowsight worksheet tabs. Check that no query is still running (a spinner means it is).
- [ ] **4. Check that the warehouse sleeps (section 3).** Wait about 2 minutes after the last query first.
- [ ] **5. Check Dagster is alive (section 4).** This is the most important step.
- [ ] **6. Leave the PC on and awake (section 5).** Lock it with `Win + L`. Do not shut down, sleep or hibernate.
- [ ] **7. Write down the trial box.** Note the dollars left (the box at the bottom left of Snowsight). Tomorrow I compare (section 6).

## 3. Check that the warehouse sleeps

**Easy way:** Snowsight, **Compute**, **Warehouses** (older versions: **Admin**, **Warehouses**). The row `STEAM_WH` must say **Suspended**. Also look at `COMPUTE_WH`: it must be **Suspended** too.

**SQL way** (a `SHOW` command does not wake the warehouse):

```sql
SHOW WAREHOUSES;
```

Look at the `state` column. `SUSPENDED` is what I want. `STARTED` means it is awake.

**If it still says Started after 5 minutes**, there are two possible reasons:

1. **A Dagster run is in progress.** Dagster starts a run on every hour (xx:00) and a run takes about 22 minutes. During those minutes the warehouse wakes up and sleeps in turns. This is normal. **Look again between xx:25 and xx:55**, when no run is going.
2. **Something of mine is still sending queries** (an open app session, a running worksheet, the local dashboard). Go back to steps 1 to 3 of the checklist.

**Suspend by hand, only if:** it is `STARTED`, no Dagster run is going (check section 4), and steps 1 to 3 are done. Run as `ACCOUNTADMIN`:

```sql
ALTER WAREHOUSE STEAM_WH SUSPEND;
ALTER WAREHOUSE COMPUTE_WH SUSPEND;
```

This is safe for Dagster: because of `AUTO_RESUME = TRUE`, the next hourly run wakes the warehouse again by itself. An error saying the warehouse is already suspended is fine. **Never suspend while a Dagster run is going**: a load or a `dbt build` could fail.

**One time only** (so `COMPUTE_WH` never sits awake for 10 minutes by itself):

```sql
USE ROLE ACCOUNTADMIN;
ALTER WAREHOUSE COMPUTE_WH SET AUTO_SUSPEND = 60;
```

## 4. Check Dagster is alive

1. Open `http://127.0.0.1:3000`. If the page does not open, `dagster dev` is not running. Start it again (below).
2. **Runs**: the newest run must be **Success** (or **Started** if it is in the first 22 minutes of the hour).
3. **Automation** (schedules): `hourly_steam_schedule` must be **on**.

**If Dagster is not running**, start it from the project folder, the same way as always:

```powershell
uv run --env-file .env dagster dev
```

`DAGSTER_HOME` is a fixed folder, so the schedule switch and the history are still there. After a gap, Dagster runs only the newest missed hour, once and late. Older missed hours are not run (see [doc 17](17_dagster_plan.md), section 5.1). Keep the terminal open.

## 5. Keep the PC awake

Dagster only runs while the PC is on and awake. Every missed hour is a hole in the data.

- Plug the PC in. Lock the screen with `Win + L`. The screen may turn off. **The PC must not sleep or hibernate.**
- Do not close the terminal that runs Dagster.
- Do not "Shut down" and do not pick "Update and restart" without a reason. After a restart, Dagster does not start again by itself. Start it (section 4).
- Windows Update can restart the PC. Keep my active hours set (doc 17, section 4, step 1).

## 6. Check the credits, in the morning

Snowflake's usage views are a few hours late, so I read **yesterday** the next morning. Run as `ACCOUNTADMIN`:

```sql
USE ROLE ACCOUNTADMIN;

SELECT TO_DATE(start_time) AS day, warehouse_name, ROUND(SUM(credits_used), 2) AS credits
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE start_time >= DATEADD('day', -7, CURRENT_TIMESTAMP())
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
```

| Credits on one day (all warehouses) | What it means | What I do |
|---|---|---|
| 1 to 2 | Dagster plus a little testing. Fine. | Nothing |
| 2 to 3 | A testing day | Fine now and then |
| More than 3 | Something stayed awake | Look at the hour in section 3 and at `COMPUTE_WH` |

Price per credit (Azure Sweden Central, table dated 2026-12-10): Standard $2.40, Enterprise $3.60, Business Critical $4.80. My edition is not confirmed. The change in the trial box divided by the credits of that day gives the real price.

## 7. Where things are in Snowsight

The names move a little between Snowsight versions. If one is missing, use the search at the top.

| I want to | Click |
|---|---|
| Run SQL | **Projects**, **Worksheets**. Pick the role and the warehouse at the top right of the worksheet. |
| Open or end the dashboard app | **Projects**, **Streamlit** |
| See if the warehouse sleeps | **Compute**, **Warehouses** |
| See my tables | **Data**, **Databases**, `STEAM_DB` (`STEAM_RAW`, `INTERMEDIATE`, `MARTS`, `APP`) |
| See the cost | **Admin**, **Cost management** (needs `ACCOUNTADMIN`) |
| Change the role | The role name at the top left of a worksheet, or the user menu at the bottom left |

**Which role for what:**

| Role | Use it for |
|---|---|
| `STEAM_REPORTER` | The dashboard and the checks C1 to C18 (it can only read the marts) |
| `SYSADMIN` | Creating schemas, databases and warehouses |
| `ACCOUNTADMIN` | Usage and cost views, `SHOW WAREHOUSES`, changing a warehouse. Use it only for that and switch back. |

**Always put `STEAM_WH` at the top of a worksheet** (`USE WAREHOUSE STEAM_WH;`). A worksheet that uses `COMPUTE_WH` wakes the second warehouse, and I pay for it twice.

## 8. How to start the next day

1. Check Dagster ran all night (section 4). Count the missing hours if any.
2. Run the credit query (section 6) and write down yesterday's number.
3. Open **one** place to work: the app on my PC **or** the app in Snowflake, not both.
4. While testing, run my queries in a burst, then stop. Each wake-up costs at least 60 seconds of warehouse time.

## 9. If I need to save more credits

| Idea | Effect |
|---|---|
| Develop with a longer cache (1 hour instead of 5 minutes, `TTL` in `dashboard/data.py`) | Fewer queries while I click around |
| Test in one batch, not all day | The warehouse sleeps in between |
| Run Dagster every 2 or 3 hours instead of every hour | Cuts Dagster's share (but gives fewer data points). **Not before the presentation on 2026-12-22.** |
| A resource monitor with a notify alert only | A warning when the credits run high. **Never a suspend action**: it would stop Dagster too. |
