"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import Nav from "@/components/Nav";
import { api, Exam, StudyPlan } from "@/lib/api";
import { dayLabel, examCountdown, localToday } from "@/lib/format";
import { useAction, usePlan } from "@/lib/usePlan";

const DIFFICULTY = ["", "1 · Easy", "2 · Moderate", "3 · Medium", "4 · Hard", "5 · Very hard"];

type Draft = { subject: string; exam_date: string; difficulty: number };

/** ExamSprint "Exams" tab: add (feature 1), edit and delete exams. */
export default function ExamsPage() {
  const { plan, setPlan, loadError } = usePlan();
  const add = useAction();
  const list = useAction();
  const [draft, setDraft] = useState<Draft>({ subject: "", exam_date: "", difficulty: 3 });
  const [editing, setEditing] = useState<string | null>(null);
  const [edit, setEdit] = useState<Draft>({ subject: "", exam_date: "", difficulty: 3 });
  const today = localToday();
  const reload = () => api<StudyPlan>(`/api/planner/plan?today=${today}`);

  async function addExam(event: FormEvent) {
    event.preventDefault();
    const ok = await add.run(async () => {
      await api<Exam>(`/api/planner/exams?today=${today}`, { method: "POST", body: JSON.stringify(draft) });
      return reload();
    }, setPlan);
    if (ok) setDraft({ subject: "", exam_date: "", difficulty: 3 });
  }

  function startEdit(exam: Exam) {
    setEditing(exam.id);
    setEdit({ subject: exam.subject, exam_date: exam.exam_date, difficulty: exam.difficulty });
  }

  async function saveEdit(exam: Exam) {
    const ok = await list.run(async () => {
      await api<Exam>(`/api/planner/exams/${exam.id}?today=${today}`, { method: "PATCH", body: JSON.stringify(edit) });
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
          <p>Add every exam with its date and how hard it is for you. Harder exams get more study hours: difficulty × 3 hours.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your exams</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!plan && !loadError && <p>Loading your exams…</p>}

        {plan && (
          <>
            <section className="panel">
              <div className="panelHeader"><h2>Add an exam</h2></div>
              <form className="examForm" onSubmit={addExam}>
                <label>
                  Subject
                  <input value={draft.subject} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} required maxLength={120} placeholder="e.g. Calculus II" />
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
                      <input aria-label="Subject" value={edit.subject} maxLength={120} onChange={(e) => setEdit({ ...edit, subject: e.target.value })} />
                      <input aria-label="Exam date" type="date" min={today} value={edit.exam_date} onChange={(e) => setEdit({ ...edit, exam_date: e.target.value })} />
                      <select aria-label="Difficulty" value={edit.difficulty} onChange={(e) => setEdit({ ...edit, difficulty: Number(e.target.value) })}>
                        {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{DIFFICULTY[level]}</option>)}
                      </select>
                      <div className="rowActions">
                        <button type="button" disabled={list.busy} onClick={() => saveEdit(exam)}>Save</button>
                        <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
                      </div>
                    </li>
                  ) : (
                    <li key={exam.id} className={exam.days_left < 0 ? "past" : ""}>
                      <strong>{exam.subject}</strong>
                      <span>{dayLabel(exam.exam_date)}</span>
                      <span className="deadlineBadge">{examCountdown(exam.days_left)}</span>
                      <span className="difficulty" title={`Difficulty ${exam.difficulty} of 5`} aria-label={`Difficulty ${exam.difficulty} of 5`}>
                        {"●".repeat(exam.difficulty)}<i>{"●".repeat(5 - exam.difficulty)}</i>
                      </span>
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
