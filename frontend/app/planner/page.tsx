"use client";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, errorMessage, Exam, requireAuth, StudyPlan } from "@/lib/api";
import { dayLabel, examCountdown, localToday } from "@/lib/format";

const DIFFICULTY = ["", "1 · Easy", "2 · Moderate", "3 · Medium", "4 · Hard", "5 · Very hard"];

/** ExamSprint: add exams (feature 1), generate a study plan (feature 2), tick off sessions (feature 3). */
export default function PlannerPage() {
  const router = useRouter();
  const [plan, setPlan] = useState<StudyPlan | null>(null);
  const [loadError, setLoadError] = useState("");
  const [formError, setFormError] = useState("");
  const [planError, setPlanError] = useState("");
  const [busy, setBusy] = useState(false);
  const [subject, setSubject] = useState("");
  const [examDate, setExamDate] = useState("");
  const [difficulty, setDifficulty] = useState(3);
  const [dailyHours, setDailyHours] = useState(6);

  const today = localToday();
  const query = `?today=${today}`;

  useEffect(() => {
    requireAuth(router);
    api<StudyPlan>(`/api/planner/plan?today=${localToday()}`)
      .then(setPlan)
      .catch((e) => setLoadError(errorMessage(e, "Could not load your study plan.")));
  }, [router]);

  async function run(action: () => Promise<StudyPlan>, setError: (message: string) => void) {
    setBusy(true); setError("");
    try {
      setPlan(await action());
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  function addExam(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      await api<Exam>(`/api/planner/exams${query}`, {
        method: "POST",
        body: JSON.stringify({ subject, exam_date: examDate, difficulty }),
      });
      setSubject(""); setExamDate(""); setDifficulty(3);
      return api<StudyPlan>(`/api/planner/plan${query}`);
    }, setFormError);
  }

  function removeExam(exam: Exam) {
    if (!window.confirm(`Delete ${exam.subject} and its study sessions?`)) return;
    run(async () => {
      await api(`/api/planner/exams/${exam.id}`, { method: "DELETE" });
      return api<StudyPlan>(`/api/planner/plan${query}`);
    }, setPlanError);
  }

  function generate() {
    run(() => api<StudyPlan>("/api/planner/plan", {
      method: "POST",
      body: JSON.stringify({ daily_hours: dailyHours, today }),
    }), setPlanError);
  }

  function toggle(taskId: string, done: boolean) {
    run(() => api<StudyPlan>(`/api/planner/tasks/${taskId}${query}`, {
      method: "PATCH",
      body: JSON.stringify({ done }),
    }), setPlanError);
  }

  const upcoming = plan?.exams.filter((e) => e.days_left > 0) ?? [];
  const shortfalls = plan?.days.length ? upcoming.filter((e) => e.unscheduled_hours > 0) : [];
  const missed = plan?.days.flatMap((d) => d.tasks).filter((t) => t.missed).length ?? 0;

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">ExamSprint · study planner</span>
          <h1>Plan your exam session.</h1>
          <p>Add your exams with their dates and difficulty, and ExamSprint spreads your study hours across the days before them.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your study plan</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!plan && !loadError && <p>Loading your study plan…</p>}

        {plan && (
          <>
            <section className="panel">
              <div className="panelHeader"><h2>1. Add an exam</h2></div>
              <form className="examForm" onSubmit={addExam}>
                <label>
                  Subject
                  <input value={subject} onChange={(e) => setSubject(e.target.value)} required maxLength={120} placeholder="e.g. Calculus II" />
                </label>
                <label>
                  Exam date
                  <input type="date" value={examDate} min={today} onChange={(e) => setExamDate(e.target.value)} required />
                </label>
                <label>
                  Difficulty
                  <select value={difficulty} onChange={(e) => setDifficulty(Number(e.target.value))}>
                    {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{DIFFICULTY[level]}</option>)}
                  </select>
                </label>
                <button type="submit" disabled={busy}>Add exam</button>
              </form>
              {formError && <p className="error" role="alert">{formError}</p>}

              {plan.exams.length === 0 ? (
                <p className="muted">No exams yet. Add the exams of your session above.</p>
              ) : (
                <ul className="examList">
                  {plan.exams.map((exam) => (
                    <li key={exam.id} className={exam.days_left < 0 ? "past" : ""}>
                      <strong>{exam.subject}</strong>
                      <span>{dayLabel(exam.exam_date)}</span>
                      <span className="deadlineBadge">{examCountdown(exam.days_left)}</span>
                      <span className="difficulty" title={`Difficulty ${exam.difficulty} of 5`}>
                        {"●".repeat(exam.difficulty)}<i>{"●".repeat(5 - exam.difficulty)}</i>
                      </span>
                      <span className="muted">{exam.done_hours} / {exam.target_hours} h studied</span>
                      <button type="button" className="linkButton" disabled={busy} onClick={() => removeExam(exam)}>Delete</button>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel">
              <div className="panelHeader">
                <h2>2. Study plan</h2>
                <div className="planControls">
                  <label>
                    Max hours per day
                    <input type="number" min={1} max={12} value={dailyHours} onChange={(e) => setDailyHours(Math.min(12, Math.max(1, Number(e.target.value) || 1)))} />
                  </label>
                  <button type="button" disabled={busy || upcoming.length === 0} onClick={generate}>
                    {plan.days.length ? "Regenerate plan" : "Generate plan"}
                  </button>
                </div>
              </div>
              {planError && <p className="error" role="alert">{planError}</p>}
              {plan.outdated && plan.days.length > 0 && <p className="unknownLine">Your exams changed since the plan was made: generate it again to include them.</p>}
              {missed > 0 && <p className="unknownLine">{missed} past session{missed > 1 ? "s were" : " was"} not marked done. Regenerate the plan to reschedule those hours.</p>}
              {shortfalls.map((exam) => (
                <p className="failedLine" key={exam.id}>
                  {exam.subject}: {exam.unscheduled_hours} h do not fit before the exam. Allow more hours per day, or accept a shorter preparation.
                </p>
              ))}

              {plan.days.length === 0 ? (
                <p className="muted">
                  {upcoming.length ? "Choose how many hours you can study per day and generate your plan." : "Add an upcoming exam to generate a plan."}
                </p>
              ) : (
                <>
                  <div className="progressLine">
                    <strong>{plan.progress.percent}% done</strong>
                    <span className="muted">{plan.progress.done_hours} of {plan.progress.total_hours} hours</span>
                  </div>
                  <div className="bar large"><i style={{ width: `${plan.progress.percent}%` }} /></div>
                  <ul className="planDays">
                    {plan.days.map((day) => (
                      <li key={day.day} className={day.day === plan.today ? "today" : day.day < plan.today ? "past" : ""}>
                        <span className="planDay">{day.day === plan.today ? "Today" : dayLabel(day.day)}</span>
                        <div className="planTasks">
                          {day.tasks.map((task) => (
                            <label key={task.id} className={`planTask${task.done ? " done" : ""}${task.missed ? " missed" : ""}`}>
                              <input type="checkbox" checked={task.done} disabled={busy} onChange={(e) => toggle(task.id, e.target.checked)} />
                              {task.subject} {task.hours}h
                            </label>
                          ))}
                        </div>
                        <span className="muted">{day.total_hours} h</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </section>
          </>
        )}
      </main>
    </>
  );
}
