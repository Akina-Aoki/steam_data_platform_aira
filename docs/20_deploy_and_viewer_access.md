# Deploy with the Snowflake CLI, and how my teacher sees the app

**Status (2026-12-16, afternoon):** the CLI deploy (S2) **works**: I deployed `PARADOX_PERFORMANCE_CLI` into `STEAM_DB.APP`, it is owned by `STEAM_REPORTER`, it opens, and two numbers match the other app (section 6). Two things went differently from the plan: the CLI made the app on the **container runtime**, so I had to switch it (step 6b), and the first deploy left two stage files that I removed with `--prune`. **The viewer access (S3) is dropped (my decision, 2026-12-16): no Snowflake user for my teacher. They see the demo and my screenshots.** Section 5 is kept only as a record, never run. The first plan was written before I ran anything. **If the CLI gives trouble, I stop on 2026-12-18 and keep the upload by hand.** It works, and I need a working app on 2026-12-21 for the last upload and the screenshots.

```text
My PC:  dashboard/ + snowflake.yml  ->  snow streamlit deploy  ->  Snowflake: STEAM_DB.APP.PARADOX_PERFORMANCE_CLI
                                                                   owner: STEAM_REPORTER (reads MARTS only)
```

## 1. What I read in the Snowflake docs

The assistant read these pages on 2026-12-16 (the pages can change, I did not read them myself). "Not stated" means the page does not answer it.

| Question | Answer | Page |
|---|---|---|
| What does `--replace` do? | "Replaces the Streamlit app if it already exists. It only uploads new and overwrites existing files." It does not remove files that are already on the stage. | `.../snowflake-cli/command-reference/streamlit-commands/deploy` |
| Does `--replace` replace an app I made by hand in Snowsight, or does it make a second one? | **Not stated.** The page does not say if it runs `CREATE OR REPLACE` or `ALTER`, and it does not say anything about hand-made apps. | same page |
| Does `--replace` keep the owner and the grants? | **Not stated.** | same page |
| What if the app exists and I do not use `--replace`? | "If the app already exists, re-run with --replace to update it." What happens exactly is not stated. | same page |
| Where do the files go? | To a stage. "If the specified stage does not exist, the command creates it." | same page |
| Does it upload `environment.yml`? | "By default, the command uploads the `environment.yml` and `pages/` folder if present." My `snowflake.yml` lists it anyway. | same page |
| Which keys has `snowflake.yml`? | `identifier`, `type` (`streamlit`), `title`, `stage`, `query_warehouse` (required), `main_file`, `pages_dir`, `artifacts` (required), `grants` and more. One app per file. | `.../streamlit-apps/manage-apps/initialize-app` |
| Which rights does the role need? | `CREATE STREAMLIT` on the schema, `USAGE` on the warehouse, and read on the source stage if it does not own it. `STEAM_REPORTER` has `CREATE STREAMLIT` and `CREATE STAGE` on `APP` (file `snowflake_setup/07_streamlit_setup.sql`). | `.../streamlit/object-management/privileges` |
| Which CLI version? | Python 3.11 or later. The page on `deploy` mentions the CLI 3.14.0 only for a change of the SQL it uses. A minimum version is not stated. | `.../snowflake-cli/installation/installation` |
| Install with uv? | `uv tool install snowflake-cli`. Check with `snow --version`. | same page |
| Where is the config file on Windows? | `%USERPROFILE%\AppData\Local\snowflake\config.toml`, but only if the folder `~/.snowflake` (or the folder in `SNOWFLAKE_HOME`) does not exist. `snow --info` shows the real path (`default_config_file_path`). | `.../snowflake-cli/connecting/configure-cli` |
| Key pair login in the config file | `authenticator = "SNOWFLAKE_JWT"` and `private_key_file = "..."`, with `account` and `user`. The page lists `role`, `warehouse`, `database` and `schema` as normal connection keys. | `.../snowflake-cli/connecting/configure-connections` |
| Is there a test for the login? | `snow connection test` | same page |

## 2. The decision: the CLI app gets a new name

The docs do not say what `--replace` does to the app I made by hand. I do not guess. So:

| | Hand-made app (today) | CLI app (new) |
|---|---|---|
| Name | `Paradox Performance` (object name `M3IDXL...`) | `PARADOX_PERFORMANCE_CLI` (the title on the page is still "Paradox Performance") |
| Where | **`STEAM_DB.MARTS`, owner `ACCOUNTADMIN`** (seen in `SHOW STREAMLITS IN ACCOUNT`, 2026-12-16; I had written `STEAM_DB.APP` before, from my notes, and that was wrong) | `STEAM_DB.APP`, owner `STEAM_REPORTER` |
| Stage | its own (not looked at) | `PARADOX_CLI_STAGE` |
| What happens to it | **Not touched.** It is my fallback until the presentation. | Made by `snow streamlit deploy` |

The deploy cannot overwrite the hand-made app, because the names differ. If the CLI app works, I use it for the screenshots. If not, I upload by hand like before. After the presentation I can drop the one I do not need.

**Who owns the app:** the role that is active in the CLI connection, which is `STEAM_REPORTER`. This is not stated as a rule on the pages I read. I check it in step 7 with `SHOW STREAMLITS`. A Streamlit app runs with the rights of its owner, so the owner must be the role that reads only `MARTS`.

**Which user logs in:** `STREAMLIT_USER`. It has the default role `STEAM_REPORTER` and the warehouse `STEAM_WH` in `snowflake_setup/05_create_users.sql` (not checked in the real account yet, step 1). It can only read the marts, so a stolen key can do little.

**Where the login lives (outside the repo):**

| What | Where | In Git? |
|---|---|---|
| Private key | `C:\Users\adelo\.snowflake_keys\streamlit_user_rsa_key.p8` | No, never |
| Public key | `C:\Users\adelo\.snowflake_keys\streamlit_user_rsa_key.pub` and on the user in Snowflake | No |
| Account, user, role, key path | the CLI's `config.toml` (path from `snow --info`) | No |
| What to deploy | `dashboard/snowflake.yml` | Yes. It has no login, only the app name, the warehouse and the file list |

**The CLI is not added to `pyproject.toml`.** I install it with `uv tool install`. That puts the CLI in its own space, so the project's packages and `uv.lock` do not change.

## 3. The steps

I run one step at a time and write what I saw in section 6. Every command runs in PowerShell, from the repo folder unless it says otherwise.

| # | What | Done |
|---|---|---|
| 1 | Check the user `STREAMLIT_USER` in Snowflake (SQL below) | done 2026-12-16 (grants show `STEAM_REPORTER`) |
| 2 | Install the CLI | done 2026-12-16 (version 3.36.0, `pyproject.toml` and `uv.lock` unchanged) |
| 3 | Make a key pair for `STREAMLIT_USER` | done 2026-12-16 |
| 4 | Put the public key on the user (SQL below) | done 2026-12-16 (`RSA_PUBLIC_KEY_FP` shows `SHA256:`). My first try failed: I copied the terminal prompt with the key ("Invalid Public key") |
| 5 | Make the connection `paradox` and test it | done 2026-12-16 (`Status OK`) |
| 6 | Deploy, with `--prune` | done 2026-12-16 |
| 6b | **Switch the app to the warehouse runtime (new, section 3)** | done 2026-12-16 |
| 7 | Check the owner, and open the app | done 2026-12-16 (owner `STEAM_REPORTER`, the app runs) |
| 8 | Compare three numbers with the other app | **2 of 3 done** 2026-12-16 (section 6) |
| 9 | End the app session (doc 19) | not confirmed |

### Step 1: check the user (Snowsight, role `USERADMIN`)

```sql
USE ROLE USERADMIN;
DESC USER STREAMLIT_USER;
SHOW GRANTS TO USER STREAMLIT_USER;
```

I look for: `DEFAULT_ROLE` is `STEAM_REPORTER`, `DEFAULT_WAREHOUSE` is `STEAM_WH`, and the grants show `STEAM_REPORTER`. If I paste the result anywhere, I replace the account and the user name with `xxx`.

### Step 2: install the CLI

```powershell
uv tool install snowflake-cli
```

```powershell
snow --version
```

It prints a version. `uv tool install` does not change `pyproject.toml` or `uv.lock` (`git status` must still show only `report/` and my doc changes).

### Step 3: the key pair

The folder `C:\Users\adelo\.snowflake_keys\` exists already (doc 09). I make a new key for this user. `openssl genpkey` writes a private key in the PKCS8 text format, with no passphrase, like in doc 09. **Not checked on my PC:** doc 09 used another form of the command, and `openssl` may not be found in PowerShell. If so, I run the same two lines in Git Bash.

```powershell
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out C:/Users/adelo/.snowflake_keys/streamlit_user_rsa_key.p8
```

```powershell
openssl pkey -in C:/Users/adelo/.snowflake_keys/streamlit_user_rsa_key.p8 -pubout -out C:/Users/adelo/.snowflake_keys/streamlit_user_rsa_key.pub
```

Nobody opens or pastes the `.p8` file. The `.pub` file is not secret, but I do not need to paste it anywhere except into step 4.

### Step 4: put the public key on the user (Snowsight, role `USERADMIN`)

I print the public key in the terminal, and copy the lines **between** `BEGIN PUBLIC KEY` and `END PUBLIC KEY`, without those two lines:

```powershell
Get-Content C:/Users/adelo/.snowflake_keys/streamlit_user_rsa_key.pub
```

```sql
USE ROLE USERADMIN;
ALTER USER STREAMLIT_USER SET RSA_PUBLIC_KEY = '<the lines of the public key>';
DESC USER STREAMLIT_USER;
```

`DESC USER` must show `RSA_PUBLIC_KEY_FP` with a `SHA256:` value. To undo: `ALTER USER STREAMLIT_USER UNSET RSA_PUBLIC_KEY;` (same as doc 09).

### Step 5: the connection

First I find where the config file is:

```powershell
snow --info
```

Then I add the connection. The command asks questions one by one. I answer: name `paradox`, my account, user `STREAMLIT_USER`, **no password** (empty), role `STEAM_REPORTER`, warehouse `STEAM_WH`, database `STEAM_DB`, schema `APP`, authenticator `SNOWFLAKE_JWT`, and the private key file path. The others stay empty.

```powershell
snow connection add
```

Then the test:

```powershell
snow connection test --connection paradox
```

It must say the connection works, with the role `STEAM_REPORTER`. The database and the schema come from this connection, so they are not in `snowflake.yml`.

### Step 6: deploy

From the `dashboard/` folder:

```powershell
cd dashboard
```

```powershell
snow streamlit deploy --replace --connection paradox
```

The app is new, so `--replace` has nothing to replace here. I keep the flag because it is the command in ticket S2. It prints a link to the app (with my account name in it, so I do not paste it).

**What really happened.** The first run made the app with a small sample app on it: the CLI listed `.streamlit/config.toml` and `pyproject.toml` as "files that exist only on the stage". I ran the deploy again with `--prune`, which deleted both:

```powershell
snow streamlit deploy --replace --prune --connection paradox
```

That was a mistake of mine on the way, but a useful one: the app then said "Installing dependencies failed because the pyproject.toml file does not exist". `DESC STREAMLIT` showed why: the CLI had made the app on the **container runtime** (`SYSTEM$ST_CONTAINER_RUNTIME_PY3_11`, with the compute pool `SYSTEM_COMPUTE_POOL_CPU`), which reads `pyproject.toml`. The warehouse runtime reads `environment.yml` (Snowflake docs, "Manage dependencies for your Streamlit app" and `CREATE STREAMLIT`). Why the CLI chose the container runtime is **not known**; `snowflake.yml` has no key for it in the docs I read.

### Step 6b: switch to the warehouse runtime (as `STEAM_REPORTER`)

```sql
USE ROLE STEAM_REPORTER;
ALTER STREAMLIT STEAM_DB.APP.PARADOX_PERFORMANCE_CLI SET RUNTIME_NAME = 'SYSTEM$WAREHOUSE_RUNTIME';
DESC STREAMLIT STEAM_DB.APP.PARADOX_PERFORMANCE_CLI;
```

`runtime_name` then said `SYSTEM$WAREHOUSE_RUNTIME`, and `user_packages` said `streamlit==1.52.2, pandas, altair`, which is my `environment.yml`. The `compute_pool` column still has a name, and the docs say it is ignored for the warehouse runtime (not tested otherwise). **Tested 2026-12-16:** I deployed a second time (`--replace --prune`) and `DESC STREAMLIT` still said `SYSTEM$WAREHOUSE_RUNTIME`. So a normal redeploy keeps the runtime, and the `ALTER` is needed only once.

### Step 7: owner and opening

```sql
USE ROLE STEAM_REPORTER;
SHOW STREAMLITS IN SCHEMA STEAM_DB.APP;
```

Two rows are expected: `Paradox Performance` (hand-made) and `PARADOX_PERFORMANCE_CLI`. The column `owner` of the CLI app must say `STEAM_REPORTER`. Then I open the app in Snowsight (**Projects**, **Streamlit**) and wait for the page.

### Step 8: three numbers

I compare the same three numbers on the hand-made app and on the CLI app, in the same hour (the newest run changes every hour, doc 18 C1): "Players now" of the total, the highest of the last 24 hours, and one game (Stellaris). They must be equal.

### Step 9: stop the session

Snowsight, **Projects**, **Streamlit**, the green **Active** button, **End session** ([doc 19](19_snowflake_end_routine.md), step 2). Do it for both apps.

## 4. If something fails

| What I see | What I do |
|---|---|
| `openssl` not found | Run the two lines in Git Bash |
| `snow connection test` fails | Do not retry many times. Write the error with the account and user replaced by `xxx`. Check step 4 first (`RSA_PUBLIC_KEY_FP` is set) |
| Deploy says an object or a stage already exists, or a missing right | Write the message. Do not change grants by guessing |
| The app says `Installing dependencies failed because the pyproject.toml file does not exist` | The app is on the container runtime. `DESC STREAMLIT` and look at `runtime_name`. Switch it with step 6b |
| The app opens but shows an error | Look at the error in the app. A missing file means `snowflake.yml` misses a file (the test `test_every_dashboard_file_is_in_the_deploy_list` checks the list) |
| Nothing works by the end of 2026-12-18 | Stop S2. Use the hand-made app and upload the files by hand on 2026-12-21 |

## 5. Viewer access (ticket S3): dropped 2026-12-16

I decided not to do this (my words: "For S3, we can drop it."). The text below was written before, and **none of the SQL was run**. I keep it in case my teacher asks for a user later.

Only users of my Snowflake account can open the app. My teacher is not one of them today. There are two ways.

| | A. Demo and screenshots (recommended) | B. A Snowflake user for my teacher |
|---|---|---|
| What I do | I show the app in the presentation and give my teacher the screenshots (the plan B of ticket B11). | I make a role and a user, and my teacher opens the app by a link. |
| Account change | None | A new user and a new role |
| Risk | Teacher cannot click around | A password in my account, trial credits used by their clicks, and a user to remove after |
| Time | 0 | About 1 hour with the test |

**I ask my teacher first.** The answer: *not asked yet* (write it here, with the date).

### If my teacher wants a user (B)

The app runs with the rights of its owner, so the viewer needs no right on the tables. From the Snowflake docs (the sharing page, `.../streamlit/features/sharing-streamlit-apps`): a user needs `USAGE` on the app, its schema and its database. The page shows the grant `TO USER`. The form `TO ROLE` is normal Snowflake grant syntax, but it is **not** on that page, so I see if it works.

```sql
USE ROLE SECURITYADMIN;

CREATE ROLE IF NOT EXISTS STEAM_VIEWER;
GRANT USAGE ON DATABASE STEAM_DB TO ROLE STEAM_VIEWER;
GRANT USAGE ON SCHEMA STEAM_DB.APP TO ROLE STEAM_VIEWER;
GRANT USAGE ON STREAMLIT STEAM_DB.APP.PARADOX_PERFORMANCE_CLI TO ROLE STEAM_VIEWER;

-- Only this role, no table rights, no USAGE on MARTS.
SHOW GRANTS TO ROLE STEAM_VIEWER;
```

Then the user. The password is typed in the worksheet only and never saved in the repo. The user must change it at the first login.

```sql
USE ROLE USERADMIN;
CREATE USER IF NOT EXISTS TEACHER_VIEW
    DEFAULT_ROLE = STEAM_VIEWER
    MUST_CHANGE_PASSWORD = TRUE
    PASSWORD = '<a temporary password>';
GRANT ROLE STEAM_VIEWER TO USER TEACHER_VIEW;
```

**Which role runs these lines (`SECURITYADMIN`, `USERADMIN`) and the password rules of the account are not checked.** If a line fails with a missing right, I write the message and stop.

**The test, in a private browser window, with the new user:**

1. The app opens and shows the data.
2. In a worksheet as `STEAM_VIEWER`, `SELECT * FROM STEAM_DB.MARTS.MART_GAME_DETAIL LIMIT 1;` must fail with a rights error. A viewer sees only what the app shows.
3. After the demo I remove the user: `DROP USER TEACHER_VIEW;` (role `USERADMIN`).

Not stated on the pages I read: whether a viewer needs `USAGE` on the warehouse. The owner's rights page says the app runs "with the warehouse provisioned by the app owner". I see it in the test.

## 6. What I saw

| Date | Step | What I saw | What I did |
|---|---|---|---|
| 2026-12-16 | 1 | `SHOW GRANTS TO USER STREAMLIT_USER` shows `USAGE` on the role `STEAM_REPORTER` | |
| 2026-12-16 | 2 | `snow --version` gave 3.36.0. `git status` showed no change to `pyproject.toml` or `uv.lock` | |
| 2026-12-16 | 3, 4 | Key pair made with `openssl genpkey`. `ALTER USER ... SET RSA_PUBLIC_KEY` failed first ("Invalid Public key"): the copied text had the terminal prompt at its end | Copied the key alone, `RSA_PUBLIC_KEY_FP` then showed `SHA256:` |
| 2026-12-16 | 5 | `snow connection test`: `Status OK`. A Python warning about encoding showed above it, no effect | |
| 2026-12-16 | 6 | First deploy: all files uploaded, plus two stage-only files (`.streamlit/config.toml`, `pyproject.toml`) | Deployed again with `--prune`: both removed |
| 2026-12-16 | 7 | The app said `pyproject.toml file does not exist`. `DESC STREAMLIT`: `runtime_name` `SYSTEM$ST_CONTAINER_RUNTIME_PY3_11`, `compute_pool` `SYSTEM_COMPUTE_POOL_CPU` | `ALTER STREAMLIT ... SET RUNTIME_NAME = 'SYSTEM$WAREHOUSE_RUNTIME'`: the app then opened and ran (my word: "its running fine") |
| 2026-12-16 | 7 | `SHOW STREAMLITS IN ACCOUNT`: the CLI app is in `STEAM_DB.APP`, owner `STEAM_REPORTER`. **The app I made on 2026-12-15 is in `STEAM_DB.MARTS` and owned by `ACCOUNTADMIN`** (so it ran with `ACCOUNTADMIN` rights). A third copy is in my personal workspace, owned by my user | I present the CLI app. The two others stay until after the presentation |
| 2026-12-16 | 6 | Second deploy with `--replace --prune`: all files uploaded again, nothing deleted. `DESC STREAMLIT`: `runtime_name` still `SYSTEM$WAREHOUSE_RUNTIME` (my word) | Nothing to change |
| 2026-12-16 | 8 | Two numbers, the same in both apps: total players 24 h 70018, Stellaris playing now 7391. The third number was not compared | |

## 7. Not checked

- What `--replace` does to a hand-made app. I do not test it. The CLI app has its own name.
- Why the CLI made the app on the container runtime. And if the container runtime would cost more credits (the compute pool). I did not use it.
- Which of the numbers I compared was "Players now" and which was the 24 hour high: I wrote only "total players 24 h". The third number is open.
- The grants `TO ROLE` on a Streamlit app, and the roles that may run the viewer SQL.
- The cost of a viewer's clicks. The app uses the shared `STEAM_WH`, and my credits are limited ([doc 19](19_snowflake_end_routine.md)).

## 8. Related files

| File | Purpose |
|---|---|
| [`dashboard/snowflake.yml`](../dashboard/snowflake.yml) | The app name, the warehouse and the files to upload |
| [`dashboard/environment.yml`](../dashboard/environment.yml) | Streamlit 1.52.2 and the packages of the Snowflake channel |
| [`snowflake_setup/07_streamlit_setup.sql`](../snowflake_setup/07_streamlit_setup.sql) | The schema `APP` and the rights of `STEAM_REPORTER` |
| [doc 09](09_key_pair_login.md) | The key pair login I did for `DLT_USER` |
| [doc 18](18_dashboard.md) | The dashboard and its checks |
| [doc 19](19_snowflake_end_routine.md) | The end of day routine |
