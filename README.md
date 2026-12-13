# StudentHub

StudentHub is a management system for students with three modules behind one account:

- **Opportunities** (formerly the whole app, OpportunityMatch): finds internships, scholarships and
  fellowships that fit the student. It collects listings from public job boards and a curated scholarship
  file, checks **whether the student can apply** (eligibility) and **how well each one fits** (relevance
  score), and explains both.
- **ExamSprint study planner**: the student enters subjects, exam dates, difficulty and importance, and the app spreads
  study hours across the days before the exams, then tracks progress as sessions are ticked off.
- **Calendar and to-do**: one calendar shows everything with a date: exams, study sessions, assignments
  and other tasks, application deadlines and days off. The to-do list holds assignments, meetings,
  errands, housework and personal tasks.

**Main user tasks:**
- create a profile → see ranked opportunities with eligibility explained → check what closes soon → save the ones to apply for;
- add exams → set when you can study → generate a study plan ("Mon: Math 2h, Physics 1h") → tick off sessions
  → follow progress on the calendar and in the statistics;
- add tasks (an assignment for a course, a meeting at 14:00, groceries) → see them with exams and deadlines
  on the calendar → tick them off;
- track an application from "planning" to "applied", "interview", "offer" or "rejected".

The website has four main tabs (Home, Calendar, Exam planner, Opportunities) plus Profile. Each module has its
own sub-tabs: Calendar → Calendar · To-do; Exam planner → Study plan · Exams · Courses · Statistics · Availability;
Opportunities → Discover · Saved · Applications.

| Feature | What it does |
|---|---|
| Accounts | Register / log in; passwords stored as salted PBKDF2 hashes |
| Profile | Degree, major, nationality, GPA (any scale), languages, skills, interests, preferences |
| Eligibility check | Each rule (degree, major, nationality, GPA, languages) passes, fails or is unknown → *eligible*, *uncertain* or *not eligible*, with reasons |
| Relevance score | Weighted 0–100% score from skills, field, interests, type, location and remote preference, with an explanation per component |
| Discover feed | Search, filters (skill, location, type, deadline, eligibility), sorting; ineligible listings are hidden but can be shown with their reasons |
| Dashboard | What is coming up this week, today's study sessions and next exam, profile completeness, eligibility counts, deadlines in the next 30 days, top matches |
| Saved list | Shortlist of opportunities |
| **Application tracker** | Board with five stages (planning, applied, interview, offer, rejected); drag cards between stages; track a listing from Discover or Saved, or add any application by hand; notes and deadline countdown per card |
| Collection | ~430 listings from 24 company job boards (Greenhouse, Lever) plus 20 curated scholarships/fellowships |
| **Study planner: courses** | The student's course list (name, optional code and instructor), with exam and open-task counts; picked when adding an exam or a task, and a new course can be created from the exam form |
| **Study planner: exams** | Add, edit and delete exams: course, date, difficulty and importance (1–5); list with countdown and hours studied |
| **Study planner: adaptive schedule** | Replans missed work automatically while preserving completed sessions; uses subject difficulty and exam importance, daily maximums, break guidance and preparation warnings |
| **Study planner: mark done** | Tick off sessions; progress in % per plan and per exam; regenerating keeps done sessions and reschedules missed ones |
| **Study planner: availability** | Study hours for each weekday, a maximum daily limit, break guidance and days off with a reason |
| **Study planner: statistics** | Study streak, hours done, missed sessions, planned vs done hours per day, readiness % per exam |
| **To-do** | Tasks with a category (assignment, meeting, errand, housework, personal, other), priority, optional date, start and end time, place, notes and course; views To do / Today / Overdue / Done, grouped by when they are due |
| **Calendar** | Month, week (time grid) and agenda views of exams, study sessions, tasks, application deadlines, saved-listing deadlines and days off; filters per kind; day panel to tick items off and add a task; export to Google/Apple Calendar or Outlook (.ics) |

> **Sample data:** the curated scholarships and fellowships in `data/curated_opportunities.json` use
> fictional organizations and `example.org` links. They are marked "Sample listing" in the app. They exist
> because job boards almost never publish GPA, nationality or language rules, which the eligibility check
> needs. Job-board listings are real and link to the original posting.

## Architecture

```text
Greenhouse / Lever public APIs ─┐
data/curated_opportunities.json ┴─► backend/collectors/ ─► normalization.py ─► collection.py ─► PostgreSQL
                                                                                                    │
Next.js website (frontend/) ◄── REST API (backend/main.py + backend/routers/) ◄── eligibility.py + matching.py
                                         │
                                         └── routers/planner.py ◄── planner.py (hour allocation) ── exams, study_tasks
```

| Path | Responsibility |
|---|---|
| `backend/models.py` | Database tables (PostgreSQL: UUID keys, JSONB lists, CHECK constraints) |
| `backend/routers/` | API endpoints, one file per area (auth, profile, opportunities, saved, applications, dashboard, courses, planner, tasks, calendar) |
| `backend/planner.py` | ExamSprint hour-allocation algorithm and study streak (pure functions, see `docs/planner.md`) |
| `backend/ical.py` | Calendar export (.ics) |
| `backend/eligibility.py` | Step 1 of matching: rule-based eligibility |
| `backend/matching.py` | Step 2 of matching: weighted relevance score |
| `backend/recommendations.py` | Combines both for the feed and the dashboard |
| `backend/collectors/`, `normalization.py`, `collection.py` | Download, structure and store listings |
| `frontend/app/` | Pages: login, home (dashboard), calendar, to-do, feed, opportunity detail, saved, applications, profile, and `planner/` (study plan, exams, courses, statistics, availability) |
| `frontend/lib/calendar.ts`, `frontend/components/Icon.tsx` | Colors, icons and labels per kind of calendar item; date helpers |
| `frontend/components/Nav.tsx` | Main tabs and each module's sub-tabs |
| `docs/` | Data model, matching details, study planner algorithm, collectors, generated SQL schema |
| `tests/` | 123 automated tests (run against PostgreSQL) |

## Setup

Requirements: **Python 3.11+**, **Node.js 20+**, **PostgreSQL 14+**.

New to the project, or PostgreSQL not installed yet? Follow the step-by-step **[SETUP.md](SETUP.md)**:
installing the tools, creating the database, first run, daily use and troubleshooting.
To put it online (one Render web service + a Neon database), see **[DEPLOY.md](DEPLOY.md)**.
The short local version:

### 1. Create the database

In pgAdmin (Query Tool on your server, as the `postgres` user) or in `psql`, run these **one at a time**:

```sql
CREATE ROLE opportunitymatch LOGIN PASSWORD 'opportunitymatch';
```
```sql
CREATE DATABASE opportunitymatch OWNER opportunitymatch;
```

(With Docker you can instead run `docker compose up -d postgres`, which creates the same database on port 5432.)

### 2. Backend

Windows (PowerShell), from the project folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and check `DATABASE_URL`. The default PostgreSQL port is 5432; if your server uses another
port (for example 5433), change it in the URL. Then:

```powershell
.venv\Scripts\python -m backend.init_db       # create the tables
.venv\Scripts\python -m backend.collect       # download listings (about 1 minute)
.venv\Scripts\python -m uvicorn backend.main:app --reload
```

macOS / Linux: use `python3 -m venv .venv`, `cp .env.example .env` and `.venv/bin/python` instead.

### 3. Frontend (second terminal)

```powershell
cd frontend
copy .env.local.example .env.local
npm install
npm run dev
```

Open **http://localhost:3000**, register, fill in your profile, then use Home, Opportunities and Exam planner.
API documentation: http://localhost:8000/docs.

## Everyday commands

| Task | Command |
|---|---|
| Refresh listings | `.venv\Scripts\python -m backend.collect` |
| Check the curated data file | `.venv\Scripts\python -m backend.validation` |
| Reset the database (deletes all data) | `.venv\Scripts\python -m backend.init_db --reset` |
| Print the SQL schema | `.venv\Scripts\python -m backend.init_db --sql` |
| Backend tests | `.venv\Scripts\python -m pytest -q` |
| End-to-end smoke test | `.venv\Scripts\python -m scripts.smoke_test` |
| Create the demo account (`demo@example.com` / `StudentHub2026`, data in every module; recreated on each run) | `.venv\Scripts\python -m scripts.seed_demo` |
| Frontend checks | `cd frontend; npm run typecheck; npm run lint; npm run build` |

Tests use a separate `pytest` schema inside the same database, so they never touch the app's data.
To use another database for tests, set `TEST_DATABASE_URL`.

## Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | PostgreSQL connection, e.g. `postgresql+psycopg://opportunitymatch:opportunitymatch@localhost:5432/opportunitymatch` |
| `AUTH_SECRET` | Secret for signing login tokens; change it to a long random value |
| `CORS_ORIGINS` | Website address allowed to call the API (default `http://localhost:3000`) |
| `GREENHOUSE_BOARDS`, `LEVER_SITES` | Optional comma-separated job boards; defaults are in `backend/config.py` |
| `CURATED_DATA_PATH` | Curated listings file (default `data/curated_opportunities.json`; empty disables it) |
| `COLLECTION_ADMIN_TOKEN` | Optional; enables `POST /api/collection/refresh` with header `X-Collection-Key` |
| `OPENWEBNINJA_API_KEY` | Optional; enables JSearch internship/research listings. Keep the key private in `.env`. |
| `JSEARCH_QUERIES`, `JSEARCH_COUNTRY`, `JSEARCH_PAGE_LIMIT` | Optional JSearch queries, country code, and pages per query (1–5). Check your provider quota before increasing pages. |
| `INDEED_API_KEY`, `INDEED_QUERIES` | Optional OpenWeb Ninja Realtime Indeed Data search source. Keep the key private in `.env`; queries are individually billed API calls. |

## API

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Profile | `GET /api/profile`, `PUT /api/profile` |
| Opportunities | `GET /api/opportunities`, `GET /api/opportunities/{id}` |
| Recommendations | `GET /api/recommendations?include_ineligible=true`, `GET /api/recommendations/{id}` |
| Dashboard | `GET /api/dashboard?days=30` |
| Saved | `GET /api/saved`, `POST /api/saved/{id}`, `DELETE /api/saved/{id}` |
| Applications | `GET/POST /api/applications`, `PATCH/DELETE /api/applications/{id}` |
| Courses | `GET/POST /api/courses`, `PUT/DELETE /api/courses/{id}` |
| Study planner | `GET/POST /api/planner/exams`, `PATCH/DELETE /api/planner/exams/{id}`, `GET/POST /api/planner/plan`, `PATCH /api/planner/tasks/{id}` |
| Study planner extras | `GET/PUT /api/planner/availability`, `POST /api/planner/days-off`, `DELETE /api/planner/days-off/{id}`, `GET /api/planner/calendar.ics`, `GET /api/planner/stats` |
| To-do | `GET /api/tasks?status=all\|open\|done`, `POST /api/tasks`, `PUT/DELETE /api/tasks/{id}`, `PATCH /api/tasks/{id}/done` |
| Calendar | `GET /api/calendar?start=&end=` (at most 100 days), `GET /api/calendar/export.ics` |
| Operations | `GET /health`, `POST /api/collection/refresh` |

User data is always taken from the login token; a caller cannot request another user's data.

## Troubleshooting

- **`password authentication failed`**: the role or password in `DATABASE_URL` does not match step 1.
- **`connection refused`**: PostgreSQL is not running, or the port in `DATABASE_URL` is wrong.
- **Feed says it cannot reach the server**: the backend is not running, or `NEXT_PUBLIC_API_URL` in `frontend/.env.local` is wrong.
- **Empty feed**: run `python -m backend.collect`, then reload.
- **A source fails during collection**: its error is printed; the other sources are still stored.

## Known limitations

- Requirements in job-board postings are extracted with conservative text rules. Job boards rarely state
  GPA, nationality or language rules, so most real listings are "uncertain" rather than "eligible".
- The "semantic" similarity is word-based (feature hashing + cosine similarity), not a language model.
  `SimilarityProvider` in `backend/matching.py` is the place to plug in an embedding model.
- The student-role filter is based on titles; a few borderline postings (e.g. student events) still appear.
- Curated scholarships are sample data, and their deadlines are fixed dates; once passed, they are hidden.
- Recommendations are scored in Python on every request (about 0.2 s for ~430 listings).
- Applications are completed on the publisher's site.
- Study planner: hours are planned in whole hours, with a baseline of `difficulty × 3` adjusted by exam importance; the
  student cannot set a custom number of hours per exam. Study sessions have a day but no clock time, so
  the calendar shows them as all-day items. Tasks can have a time.
- There are no reminders or notifications, and tasks do not repeat (a weekly meeting is added once per week).
- The calendar export is a file, not a live subscription: export again after changes.
