# Data model (PostgreSQL)

Tables are defined in `backend/models.py` (SQLAlchemy ORM) and created with `python -m backend.init_db`.
The equivalent SQL is in `docs/schema.sql` (generated, do not edit by hand).

```text
users ──1:1── student_profiles
  │
  ├──1:N── saved_opportunities ──N:1── opportunities
  │
  ├──1:N── applications ──N:1── opportunities (optional link; application tracker)
  │
  ├──1:N── courses ──1:N── exams ──1:N── study_tasks   (ExamSprint study planner)
  │           └─────1:N── tasks                        (to-do; course link optional)
  ├──1:N── weekly_availability (max 7 rows), days_off
  └──1:1── study_settings

collection_runs   (log of each collection run)
```

| Table | Purpose | Keys and constraints |
|---|---|---|
| `users` | Accounts | UUID primary key; `email` UNIQUE; password stored as salted PBKDF2 hash |
| `student_profiles` | Matching profile | `user_id` UNIQUE (one profile per user), `ON DELETE CASCADE`; CHECK `gpa <= gpa_scale`, `gpa_scale > 0`; lists and languages are JSONB |
| `opportunities` | Listings from all sources | UNIQUE `(source, external_id)`; `fingerprint` index for cross-source duplicates; index on `(active, deadline)`; CHECK `minimum_gpa >= 0` |
| `saved_opportunities` | Junction table: which user saved which listing | UNIQUE `(user_id, opportunity_id)`; both foreign keys `ON DELETE CASCADE` |
| `collection_runs` | Audit log of collection runs | CHECK on `status` |
| `courses` | The student's courses (name, optional code and instructor) | UNIQUE `(user_id, name)`; `user_id` `ON DELETE CASCADE` |
| `exams` | Study planner: a student's exam (subject, date, difficulty, importance, optional course) | `user_id` `ON DELETE CASCADE`; `course_id` `ON DELETE SET NULL`; CHECK difficulty and importance are 1–5 |
| `study_tasks` | Study planner: hours of one exam on one day, with `done` | UNIQUE `(exam_id, day)`; CHECK `hours > 0`; `exam_id` and `user_id` `ON DELETE CASCADE`; index on `(user_id, day)` |
| `weekly_availability` | Study planner: hours the student can study on each weekday | UNIQUE `(user_id, weekday)`; CHECK `weekday BETWEEN 0 AND 6`, `hours BETWEEN 0 AND 12`; a missing weekday means 6 h |
| `days_off` | Study planner: dates with no study, with an optional reason | UNIQUE `(user_id, day)` |
| `study_settings` | Study planner: plan fingerprint, daily maximum and break guidance | `user_id` is the primary key (one row per user) |
| `tasks` | To-do: assignment, meeting, errand, housework, personal or other task, with optional date, times, place, notes and course | CHECK on `category` and `priority`; CHECK `end_time > start_time`; CHECK a time needs a date; `course_id` `ON DELETE SET NULL`; index on `(user_id, due_date)` |
| `applications` | Application tracker: one application and its stage | CHECK `status IN (planning, applied, interview, offer, rejected)`; UNIQUE `(user_id, opportunity_id)`; `opportunity_id` `ON DELETE SET NULL` (manual applications have none) |

## Design decisions

- **NULL vs empty list.** In requirement columns, `NULL` means the listing did not publish the requirement
  (eligibility becomes *uncertain*), while `[]` means it explicitly has no restriction.
- **JSONB for lists** (skills, interests, requirements): they are always read together with their row and never
  joined on, so separate tables would add joins without benefit. JSONB keeps them typed and indexable.
- **UUID keys**: ids in URLs cannot be guessed or enumerated.
- **Soft deletion of listings**: a listing that disappears from its source gets `active = false` instead of
  being deleted, so saved items and history stay valid. Listings whose deadline has passed are filtered out
  by every query immediately, and marked inactive at the next collection.
- **Upsert**: collection updates rows by `(source, external_id)` instead of inserting duplicates.
- **Raw text kept** (`raw_source_text`): extracted requirements can be checked against the original posting.
- **Constraints in the database**, not only in the API: invalid GPA values cannot be stored even by a script.
  During development the `hours > 0` CHECK on `study_tasks` caught a planner bug (0-hour sessions) that the
  unit tests had missed; a regression test now covers it.
- **Study plan stored as rows, not recomputed**: ticking a session off must survive a page reload and a
  regenerated plan, so each planned session is a `study_tasks` row. Generating a plan replaces only the
  sessions that are not done.
- **Outdated plan detection by fingerprint**: when a plan is generated, a SHA-256 hash of its inputs (exams,
  hours per weekday, days off) is stored in `study_settings`. If the hash of the current inputs differs, the
  plan is shown as outdated. This needs no timestamps on the other tables.
- **Schema changes without a migration tool**: new tables are created automatically when the app starts
  (`create_tables()` creates only the missing ones). The one column added to an existing table,
  `exams.course_id`, is added by a short list of `ALTER TABLE … ADD COLUMN IF NOT EXISTS` statements
  (`MIGRATIONS` in `backend/database.py`) that also run at startup and do nothing the second time. A
  hosted database therefore updates itself on the next deploy. A larger project would use Alembic.
- **Calendar not stored**: the calendar has no table of its own. `GET /api/calendar` reads exams, study
  sessions, tasks, application deadlines, saved-listing deadlines and days off for the visible range, so
  an item cannot be out of sync with the page where it is edited.
- **Applications copy the listing**: tracking a listing copies its title, organization, link and deadline,
  so the application stays readable if the listing is later removed (`opportunity_id` becomes NULL).

## Feed pipeline

`student profile → eligibility (pass / fail / unknown per rule) → relevance score → ranked feed`

Eligible and uncertain listings appear in the feed. Listings with a failed rule are left out unless
`include_ineligible=true`; the website loads them and shows them, with the failed rule, under the
"Not eligible" filter. Details: `docs/matching.md`.
