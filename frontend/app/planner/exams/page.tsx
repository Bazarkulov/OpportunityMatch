"use client";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import Nav from "@/components/Nav";
import { api, Course, Exam, StudyPlan } from "@/lib/api";
import { dayLabel, examCountdown, localToday } from "@/lib/format";
import { useAction, usePlan } from "@/lib/usePlan";

const DIFFICULTY = ["", "1 · Easy", "2 · Moderate", "3 · Medium", "4 · Hard", "5 · Very hard"];

const NEW = "__new";
const KEEP = "__keep";

/** `course`: a course id, NEW (type a new course name) or KEEP (an exam that is not linked to a course). */
type Draft = { course: string; newCourse: string; exam_date: string; difficulty: number; importance: number };

function courseFields(d: Draft) {
  if (d.course === NEW) return { new_course: d.newCourse };
  if (d.course === KEEP) return {};
  return { course_id: d.course };
}

/** Course select with "+ New course…", which shows a name field. */
function CoursePicker({ courses, value, onChange, keepLabel }: {
  courses: Course[]; value: Draft; onChange: (d: Draft) => void; keepLabel?: string;
}) {
  return (
    <div className="coursePicker">
      <select aria-label="Course" value={value.course} required onChange={(e) => onChange({ ...value, course: e.target.value })}>
        {!courses.length && value.course !== NEW && <option value="" disabled>Choose a course</option>}
        {keepLabel && <option value={KEEP}>{keepLabel}</option>}
        {courses.map((c) => <option key={c.id} value={c.id}>{c.code ? `${c.name} (${c.code})` : c.name}</option>)}
        <option value={NEW}>+ New course…</option>
      </select>
      {value.course === NEW && (
        <input aria-label="New course name" value={value.newCourse} required maxLength={120} placeholder="New course name" autoFocus
          onChange={(e) => onChange({ ...value, newCourse: e.target.value })} />
      )}
    </div>
  );
}

/** ExamSprint "Exams" tab: add (feature 1), edit and delete exams. Each exam belongs to one of the student's courses. */
export default function ExamsPage() {
  const { plan, setPlan, loadError } = usePlan();
  const add = useAction();
  const list = useAction();
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [draft, setDraft] = useState<Draft>({ course: "", newCourse: "", exam_date: "", difficulty: 3, importance: 3 });
  const [editing, setEditing] = useState<string | null>(null);
  const [edit, setEdit] = useState<Draft>({ course: KEEP, newCourse: "", exam_date: "", difficulty: 3, importance: 3 });
  const today = localToday();
  const reload = () => api<StudyPlan>(`/api/planner/plan?today=${today}`);
  const loadCourses = () => api<Course[]>("/api/courses").then(setCourses);

  useEffect(() => {
    api<Course[]>("/api/courses").then(setCourses).catch(() => setCourses([]));
  }, []);
  // Without courses yet, the form starts on "New course".
  const draftCourse = draft.course || (courses && courses.length === 0 ? NEW : "");
  const shownDraft = { ...draft, course: draftCourse };

  async function addExam(event: FormEvent) {
    event.preventDefault();
    const ok = await add.run(async () => {
      await api<Exam>(`/api/planner/exams?today=${today}`, {
        method: "POST",
        body: JSON.stringify({ ...courseFields(shownDraft), exam_date: draft.exam_date, difficulty: draft.difficulty, importance: draft.importance }),
      });
      await loadCourses();
      return reload();
    }, setPlan);
    if (ok) setDraft({ course: "", newCourse: "", exam_date: "", difficulty: 3, importance: 3 });
  }

  function startEdit(exam: Exam) {
    setEditing(exam.id);
    setEdit({ course: exam.course_id ?? KEEP, newCourse: "", exam_date: exam.exam_date, difficulty: exam.difficulty, importance: exam.importance });
  }

  async function saveEdit(exam: Exam) {
    const ok = await list.run(async () => {
      const course = edit.course === exam.course_id ? {} : courseFields(edit);
      await api<Exam>(`/api/planner/exams/${exam.id}?today=${today}`, {
        method: "PATCH",
        body: JSON.stringify({ ...course, exam_date: edit.exam_date, difficulty: edit.difficulty, importance: edit.importance }),
      });
      await loadCourses();
      return reload();
    }, setPlan);
    if (ok) setEditing(null);
  }

  function remove(exam: Exam) {
    if (!window.confirm(`Delete ${exam.subject} and its study sessions?`)) return;
    list.run(async () => {
      await api(`/api/planner/exams/${exam.id}`, { method: "DELETE" });
      return reload();
    }, setPlan);
  }

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Exam planner · Exams</span>
          <h1>Your exam session.</h1>
          <p>Pick the course, the exam date and how hard it is for you. Harder exams get more study hours: difficulty × 3 hours.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your exams</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!plan && !loadError && <p>Loading your exams…</p>}

        {plan && (
          <>
            <section className="panel">
              <div className="panelHeader"><h2>Add an exam</h2></div>
              <form className="examForm" onSubmit={addExam}>
                <label>
                  Course
                  <CoursePicker courses={courses ?? []} value={shownDraft} onChange={setDraft} />
                </label>
                <label>
                  Exam date
                  <input type="date" value={draft.exam_date} min={today} onChange={(e) => setDraft({ ...draft, exam_date: e.target.value })} required />
                </label>
                <label>
                  Difficulty
                  <select value={draft.difficulty} onChange={(e) => setDraft({ ...draft, difficulty: Number(e.target.value) })}>
                    {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{DIFFICULTY[level]}</option>)}
                  </select>
                </label>
                <label>
                  Importance
                  <select value={draft.importance} onChange={(e) => setDraft({ ...draft, importance: Number(e.target.value) })}>
                    {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{level} · {level < 3 ? "Low" : level === 3 ? "Normal" : level === 4 ? "High" : "Critical"}</option>)}
                  </select>
                </label>
                <button type="submit" disabled={add.busy}>Add exam</button>
              </form>
              {add.error && <p className="error" role="alert">{add.error}</p>}
            </section>

            <section className="panel">
              <div className="panelHeader">
                <h2>Exams ({plan.exams.length})</h2>
                {plan.outdated && plan.exams.length > 0 && <Link className="linkButton" href="/planner">Update the study plan →</Link>}
              </div>
              {list.error && <p className="error" role="alert">{list.error}</p>}
              {plan.exams.length === 0 ? (
                <p className="muted">No exams yet. Add the exams of your session above.</p>
              ) : (
                <ul className="examList">
                  {plan.exams.map((exam) => editing === exam.id ? (
                    <li key={exam.id} className="editing">
                      <CoursePicker courses={courses ?? []} value={edit} onChange={setEdit}
                        keepLabel={exam.course_id ? undefined : `${exam.subject} (no course)`} />
                      <input aria-label="Exam date" type="date" min={today} value={edit.exam_date} onChange={(e) => setEdit({ ...edit, exam_date: e.target.value })} />
                      <select aria-label="Difficulty" value={edit.difficulty} onChange={(e) => setEdit({ ...edit, difficulty: Number(e.target.value) })}>
                        {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{DIFFICULTY[level]}</option>)}
                      </select>
                      <select aria-label="Importance" value={edit.importance} onChange={(e) => setEdit({ ...edit, importance: Number(e.target.value) })}>
                        {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{level} · Importance</option>)}
                      </select>
                      <div className="rowActions">
                        <button type="button" disabled={list.busy} onClick={() => saveEdit(exam)}>Save</button>
                        <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
                      </div>
                    </li>
                  ) : (
                    <li key={exam.id} className={exam.days_left < 0 ? "past" : ""}>
                      <strong>{exam.subject}{!exam.course_id && <span className="muted noCourse"> · no course</span>}</strong>
                      <span>{dayLabel(exam.exam_date)}</span>
                      <span className="deadlineBadge">{examCountdown(exam.days_left)}</span>
                      <span className="difficulty" title={`Difficulty ${exam.difficulty} of 5`} aria-label={`Difficulty ${exam.difficulty} of 5`}>
                        {"●".repeat(exam.difficulty)}<i>{"●".repeat(5 - exam.difficulty)}</i>
                      </span>
                      <span className="muted">Importance {exam.importance}/5</span>
                      <span className="muted">{exam.done_hours} / {exam.target_hours} h studied</span>
                      <div className="rowActions">
                        <button type="button" className="linkButton" disabled={list.busy} onClick={() => startEdit(exam)}>Edit</button>
                        <button type="button" className="linkButton" disabled={list.busy} onClick={() => remove(exam)}>Delete</button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}
      </main>
    </>
  );
}
