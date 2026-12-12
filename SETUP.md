# Setup guide: running StudentHub on your computer

StudentHub was called OpportunityMatch before; the repository, folder and database keep that name.

Step-by-step, from nothing installed to the app open in your browser. Written for Windows; macOS
differences are noted where they matter. The first setup takes about 20–30 minutes, most of it installing.

You will end up with **two terminals running**: the backend (API) and the frontend (website).

---

## Step 1: Install the tools

Check what you already have. Open **PowerShell** and run:

```powershell
git --version
python --version
node --version
```

| Tool | Needed | If missing or too old |
|---|---|---|
| Git | any | https://git-scm.com/downloads, default options |
| Python | **3.11 or newer** | https://www.python.org/downloads/. On the first installer screen, tick **"Add python.exe to PATH"** |
| Node.js | **20 or newer** | https://nodejs.org, the **LTS** version, default options |
| PostgreSQL | **14 or newer** | Step 2 below |

Close and reopen PowerShell after installing anything, so it finds the new programs.

> If `python` opens the Microsoft Store instead, use `py` in place of `python` in step 4
> (e.g. `py -m venv .venv`), or turn off *Settings → Apps → Advanced app settings → App execution aliases → python.exe*.

---

## Step 2: Install PostgreSQL

Skip this if PostgreSQL is already installed (Windows: look for **pgAdmin 4** in the Start menu).

**Windows**

1. Go to https://www.postgresql.org/download/windows/ → *Download the installer* → pick the newest version for Windows x86-64.
2. Run the installer and keep the defaults, except:
   - **Components:** keep *PostgreSQL Server*, *pgAdmin 4* and *Command Line Tools*. *Stack Builder* is not needed.
   - **Password:** this is the password of the `postgres` admin user. **Write it down**; you need it in step 3.
   - **Port:** keep **5432** and write down the number shown. If PostgreSQL was installed before, it may suggest 5433. That's fine; just remember it.
3. At the end, untick "Launch Stack Builder" and click *Finish*. PostgreSQL now runs in the background and starts with Windows.

**macOS** (with Homebrew):

```bash
brew install postgresql@17
brew services start postgresql@17
```

On macOS the admin user is your own macOS username, with no password, and the port is 5432.

---

## Step 3: Create the project's database

This creates a database user and database called `opportunitymatch` (password `opportunitymatch`).
It's for local development only.

**Windows, with pgAdmin**

1. Open **pgAdmin 4** from the Start menu.
2. In the left panel, click **Servers → PostgreSQL** and enter the admin password from step 2.
3. Expand **Databases**, right-click **postgres** → **Query Tool**.
4. Paste this line and press **F5** (Execute):
   ```sql
   CREATE ROLE opportunitymatch LOGIN PASSWORD 'opportunitymatch';
   ```
5. Delete it, paste this line, and press **F5** again:
   ```sql
   CREATE DATABASE opportunitymatch OWNER opportunitymatch;
   ```
   Run the two lines **separately**. If you run them together, the second fails with
   "CREATE DATABASE cannot run inside a transaction block".

To check your port: right-click the server (*PostgreSQL 17*) → **Properties** → **Connection** → **Port**.

**macOS** (Terminal):

```bash
"$(brew --prefix postgresql@17)/bin/psql" postgres -c "CREATE ROLE opportunitymatch LOGIN PASSWORD 'opportunitymatch';"
"$(brew --prefix postgresql@17)/bin/psql" postgres -c "CREATE DATABASE opportunitymatch OWNER opportunitymatch;"
```

---

## Step 4: Get the code

Choose a folder for the project (e.g. `Documents\GitHub`), open PowerShell there, and run:

**First time:**
```powershell
git clone https://github.com/Bazarkulov/OpportunityMatch.git
cd OpportunityMatch
```

**Already cloned before:**
```powershell
cd OpportunityMatch
git checkout main
git pull
```
If `git pull` complains about local changes, run `git stash` first, then `git pull` again.

> **Had the old SQLite version?** Delete your old `.env` file before step 5. The old one points to SQLite,
> and the app now stops with "DATABASE_URL must be a PostgreSQL URL". The old `opportunitymatch.db`
> file is no longer used and can be deleted.

---

## Step 5: Set up the backend

All commands run in PowerShell, **inside the `OpportunityMatch` folder**.

**5.1 Create a Python environment and install the packages** (takes a minute):
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**5.2 Create the settings file:**
```powershell
copy .env.example .env
notepad .env
```
In Notepad, check two lines, then save and close:

- `DATABASE_URL`: if your PostgreSQL port from step 2 is **not 5432**, change `5432` in this line to your port.
- `AUTH_SECRET`: replace the placeholder with a random value. You can generate one with:
  ```powershell
  .venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(32))"
  ```

**5.3 Create the tables and load the opportunities:**
```powershell
.venv\Scripts\python -m backend.init_db
.venv\Scripts\python -m backend.collect
```
`init_db` prints `Database schema is ready`. `collect` takes about a minute and should end with
`"status": "completed"` and around 430 records.

**5.4 Start the backend:**
```powershell
.venv\Scripts\python -m uvicorn backend.main:app --reload
```
Wait until it prints `Uvicorn running on http://127.0.0.1:8000`. **Leave this window open.**

macOS: use `python3 -m venv .venv`, `cp .env.example .env`, `open -e .env`, and `.venv/bin/python` instead of `.venv\Scripts\python`.

---

## Step 6: Set up and start the frontend

Open a **second** PowerShell window in the `OpportunityMatch` folder:

```powershell
cd frontend
npm install
npm run dev
```
`npm install` takes a minute or two the first time. Wait for `Ready` / `http://localhost:3000`.
**Leave this window open too.**

(`frontend\.env.local` comes with the repository. It only tells the website where the backend is.)

---

## Step 7: Use the app

Open **http://localhost:3000** in your browser.

1. **Create an account** (any email and a password of 8+ characters; it only exists on your computer).
2. Fill in your **profile** and save.
3. Go to **Dashboard**, **Discover** and **Saved**.

API documentation: http://localhost:8000/docs

---

## Step 8: Check that everything works (optional, ~1 minute)

Stop nothing. Open a third PowerShell window in the `OpportunityMatch` folder:

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m scripts.smoke_test
```
Expected: `76 passed`, then a line starting with `{'workflow': 'passed', ...}`.

---

## Every day after that

**Start:** two PowerShell windows in the `OpportunityMatch` folder:
```powershell
.venv\Scripts\python -m uvicorn backend.main:app --reload
```
```powershell
cd frontend
npm run dev
```
**Stop:** press `Ctrl + C` in each window. PostgreSQL keeps running in the background; that's normal.

**After `git pull`**, in case a teammate changed dependencies or tables:
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m backend.init_db
cd frontend
npm install
```
If a teammate **changed existing tables** (`backend/models.py`), rebuild the database. This deletes your
local accounts and data:
```powershell
.venv\Scripts\python -m backend.init_db --reset
.venv\Scripts\python -m backend.collect
```

**Fresh listings:** `.venv\Scripts\python -m backend.collect`

---

## Troubleshooting

| Message or symptom | Fix |
|---|---|
| `password authentication failed for user "opportunitymatch"` | Step 3 wasn't completed, or the password in `DATABASE_URL` differs from step 3 |
| `connection refused` / `Connection timed out` | PostgreSQL is not running or the port is wrong. Windows: *Services* → `postgresql-x64-…` → Start. Check the port as in step 3 |
| `database "opportunitymatch" does not exist` | Run the second statement of step 3 |
| `DATABASE_URL must be a PostgreSQL URL` | Your `.env` is from the old version: delete it and redo step 5.2 |
| `relation "users" does not exist` | Run `.venv\Scripts\python -m backend.init_db` |
| `column … does not exist` after a pull | Tables changed: run `init_db --reset` and `collect` (see *After git pull*) |
| `python` / `npm` "is not recognized" | Install it (step 1) and reopen PowerShell; Python must be added to PATH |
| `No module named …` | Run step 5.1 again, inside the `OpportunityMatch` folder |
| `[Errno 10048]` / address already in use (port 8000 or 3000) | The app is already running in another window; use that one or close it |
| Website: "Cannot reach the StudentHub server" | The backend window (step 5.4) is not running or crashed: check it for errors |
| Website: feed or dashboard is empty | Run `.venv\Scripts\python -m backend.collect`, then reload the page |
| `collect` lists a few errors for single sources | A company changed its job board; the other sources are still saved |

Still stuck? Send the team the **full error message** from the terminal and the step where it happened.
