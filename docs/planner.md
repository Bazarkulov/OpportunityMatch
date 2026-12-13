# ExamSprint study planner

The student enters exams (course, date, difficulty 1–5, importance 1–5) and when they can study. The app turns them
into a day-by-day study plan such as `Mon 14 Dec: Calculus II 5h, Physics 1h`, and tracks progress as
sessions are ticked off.

Sub-tabs of the Exam planner: **Study plan** (generate, tick off) · **Exams** (add, edit, delete) ·
**Courses** (the student's course list) · **Statistics** (streak, hours, readiness) · **Availability**
(hours per weekday, days off). Exams and study sessions also appear in the main **Calendar** tab.

**Courses.** An exam is linked to one of the student's courses (`exams.course_id`). The exam form lists
the courses and has "+ New course…", which creates the course and links the exam in one request
(`new_course`); adding the same name again reuses the existing course (names are unique per student,
ignoring case). `exams.subject` keeps the course name, so the plan and the calendar need no join, and
renaming a course updates its exams. Deleting a course keeps its exams and tasks, unlinked.

| Part | File |
|---|---|
| Hour-allocation algorithm and streak (pure functions, no database) | `backend/planner.py` |
| Calendar export (.ics, RFC 5545) | `backend/ical.py` |
| API: exams, plan, tasks, availability, days off, calendar, statistics | `backend/routers/planner.py` |
| API: courses | `backend/routers/courses.py` |
| Tables `exams`, `study_tasks`, `weekly_availability`, `days_off`, `study_settings` | `backend/models.py` (see `docs/data-model.md`) |
| Pages | `frontend/app/planner/` (`page.tsx` = Study plan, `exams/`, `courses/`, `stats/`, `availability/`) |
| Tests | `tests/test_planner.py` (algorithm, streak, .ics), `tests/test_planner_api.py` (API + database) |

## Algorithm

1. **Hours needed.** Each exam starts at `difficulty × 3` hours (difficulty 1 → 3 h … 5 → 15 h).
   Importance adjusts the target by 10% per level above or below 3. Completed hours count towards it.
2. **Window.** Hours go on the days from today up to the day **before** the exam.
   An exam that is today or over gets no new hours.
3. **Priority.** Exams are planned in date order, then importance and difficulty, so the nearest exam
   gets first access to time and more important exams win ties.
4. **Spreading.** Each hour goes to the day in the exam's window where that subject has the fewest hours
   so far; on a tie, the least busy day, then the earlier day. Every subject is therefore studied across
   its whole window and mixed with others, instead of being done in one block or crammed at the end.
5. **Daily limit.** No day gets more than the lower of the overall daily maximum and the weekday
   setting in Availability (0–12, default 6), and days off get none. Hours that do not fit are reported
   ("Physics: 6 h do not fit before the exam").

The result is deterministic: the same exams always give the same plan.

Opening the study plan after one or more unfinished session dates have passed automatically
redistributes open preparation work over remaining available days. Completed sessions are preserved.
The planner also flags exams within seven days when less than 60% of their target preparation hours
are scheduled. Break guidance is calculated between hourly study blocks and shown per day. Since the
planner assigns hours to dates rather than clock times, breaks are guidance rather than timed events.

### Worked example (6 h every day, no days off, today = Sun 13 Dec)

| Exam | Date | Difficulty | Hours |
|---|---|---|---|
| Calculus II | Wed 16 Dec | 5 | 15 |
| Physics | Fri 18 Dec | 3 | 9 |
| Software Engineering | Mon 21 Dec | 4 | 12 |
| English Writing | Wed 23 Dec | 1 | 3 |

```text
Sun 13 Dec: Calculus II 5h, Physics 1h          (6 h)
Mon 14 Dec: Calculus II 5h, Physics 1h          (6 h)
Tue 15 Dec: Calculus II 5h, Physics 1h          (6 h)
Wed 16 Dec: Physics 3h, Software Engineering 2h (5 h)
Thu 17 Dec: Physics 3h, Software Engineering 2h (5 h)
Fri 18 Dec: Software Engineering 3h
Sat 19 Dec: Software Engineering 3h
Sun 20 Dec: Software Engineering 2h, English Writing 1h
Mon 21 Dec: English Writing 1h
Tue 22 Dec: English Writing 1h
```

## Regenerating and progress

- **Generate plan** replaces every session that is not done. Done sessions stay, count towards their
  exam's hours, and their day is not used again for that exam.
- Sessions on past days that were not ticked off are shown as missed; regenerating plans those hours again.
- The plan is **outdated** when exams, hours per weekday or days off changed since it was generated:
  a SHA-256 fingerprint of those inputs is stored with the plan and compared. Deleting an exam also
  deletes its sessions; moving an exam earlier removes its open sessions on or after the new date.
- **Progress** = done hours ÷ planned hours, overall and per exam.

## Statistics

- **Streak**: days in a row, ending today, with at least one session done. If nothing is done yet
  today, the streak up to yesterday still counts, so it does not look broken in the morning.
- **Hours done** in the last 7 days and in total; **missed sessions** (past and not done).
- **Planned vs done hours per day** for the past week and the coming week (chart, with a table view).
- **Readiness** per upcoming exam = done hours ÷ its importance-adjusted target, at most 100%.

## Calendar export

`GET /api/planner/calendar.ics` returns an iCalendar file: one all-day event per exam ("Exam: Physics")
and per study session ("Study Physics (3h)"). Sessions are all-day because the planner assigns hours to
days, not clock times. Text is escaped and long lines are folded as RFC 5545 requires.

The main Calendar tab uses `GET /api/calendar/export.ics` instead, which also includes tasks (timed
tasks get a start and end time), application deadlines and saved-listing deadlines, from 30 days ago to
one year ahead.

## Time zones

The browser sends its own date (`today`), because the server may run in UTC (Render) while the student
is in Korea (UTC+9). The server accepts it only within one day of its own date.
