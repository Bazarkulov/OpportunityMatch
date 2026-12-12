# ExamSprint study planner

The student enters exams (subject, date, difficulty 1–5). The app turns them into a day-by-day study
plan such as `Mon 14 Dec: Calculus II 5h, Physics 1h`, and tracks progress as sessions are ticked off.

| Part | File |
|---|---|
| Hour-allocation algorithm (pure function, no database) | `backend/planner.py` |
| API: exams, plan, tasks | `backend/routers/planner.py` |
| Tables `exams`, `study_tasks` | `backend/models.py` (see `docs/data-model.md`) |
| Page: form, exam list, plan, progress | `frontend/app/planner/page.tsx` |
| Tests | `tests/test_planner.py` (algorithm), `tests/test_planner_api.py` (API + database) |

## Algorithm

1. **Hours needed.** Each exam needs `difficulty × 3` hours (difficulty 1 → 3 h … 5 → 15 h).
   Hours already marked done count towards that.
2. **Window.** Hours go on the days from today up to the day **before** the exam.
   An exam that is today or over gets no new hours.
3. **Priority.** Exams are planned in date order (harder first on the same date), so the nearest
   exam gets the free time first.
4. **Spreading.** Each hour goes to the day in the exam's window where that subject has the fewest hours
   so far; on a tie, the least busy day, then the earlier day. Every subject is therefore studied across
   its whole window and mixed with others, instead of being done in one block or crammed at the end.
5. **Daily limit.** No day gets more than the student's maximum hours per day (1–12, default 6).
   Hours that do not fit are reported ("Physics: 6 h do not fit before the exam").

The result is deterministic: the same exams always give the same plan.

### Worked example (limit 6 h/day, today = Sun 13 Dec)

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
- Adding or deleting an exam marks the plan as outdated until it is generated again (deleting an exam
  also deletes its sessions).
- **Progress** = done hours ÷ planned hours, overall and per exam.

## Time zones

The browser sends its own date (`today`), because the server may run in UTC (Render) while the student
is in Korea (UTC+9). The server accepts it only within one day of its own date.
