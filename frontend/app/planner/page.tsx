"use client";
import Link from "next/link";
import Nav from "@/components/Nav";
import { api, StudyPlan } from "@/lib/api";
import { dayLabel, localToday } from "@/lib/format";
import { useAction, usePlan } from "@/lib/usePlan";

/** ExamSprint "Study plan" tab: generate the plan (feature 2) and tick off sessions (feature 3). */
export default function StudyPlanPage() {
  const { plan, setPlan, loadError } = usePlan();
  const { busy, error, run } = useAction();
  const today = localToday();

  function generate() {
    run(() => api<StudyPlan>("/api/planner/plan", { method: "POST", body: JSON.stringify({ today }) }), setPlan);
  }

  function toggle(taskId: string, done: boolean) {
    run(() => api<StudyPlan>(`/api/planner/tasks/${taskId}?today=${today}`, {
      method: "PATCH", body: JSON.stringify({ done }),
    }), setPlan);
  }

  const upcoming = plan?.exams.filter((e) => e.days_left > 0) ?? [];
  const shortfalls = plan?.generated && !plan.outdated ? upcoming.filter((e) => e.unscheduled_hours > 0) : [];
  const missed = plan?.days.flatMap((d) => d.tasks).filter((t) => t.missed).length ?? 0;
  const daysOff = new Set(plan?.days_off ?? []);

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Exam planner · Study plan</span>
          <h1>Your study plan, day by day.</h1>
          <p>Generated from your exams and your weekly availability. Tick sessions off as you study.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your study plan</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!plan && !loadError && <p>Loading your study plan…</p>}

        {plan && upcoming.length === 0 && plan.days.length === 0 && (
          <div className="empty">
            <h2>Add your exams first</h2>
            <p>Enter each exam with its date and difficulty, then come back here to generate your plan.</p>
            <Link className="button" href="/planner/exams">Add exams</Link>
          </div>
        )}

        {plan && (upcoming.length > 0 || plan.days.length > 0) && (
          <section className="panel">
            <div className="panelHeader">
              <h2>{plan.progress.percent}% done</h2>
              <div className="planControls">
                <Link className="button secondary" href="/planner/availability">Study hours per day</Link>
                <button type="button" disabled={busy || upcoming.length === 0} onClick={generate}>
                  {plan.generated ? "Regenerate plan" : "Generate plan"}
                </button>
              </div>
            </div>

            {error && <p className="error" role="alert">{error}</p>}
            {plan.outdated && plan.generated && (
              <p className="unknownLine">Your exams, availability or days off changed since this plan was made. Regenerate it to include the changes.</p>
            )}
            {missed > 0 && <p className="unknownLine">{missed} past session{missed > 1 ? "s were" : " was"} not marked done. Regenerate the plan to reschedule those hours.</p>}
            {plan.recommendations.map((message) => <p className="unknownLine" key={message}>Study recommendation: {message}</p>)}
            <p className="muted">Daily limit: {plan.daily_limit} h · Break guidance: {plan.break_minutes} minutes between hourly blocks.</p>
            {shortfalls.map((exam) => (
              <p className="failedLine" key={exam.id}>
                {exam.subject}: {exam.unscheduled_hours} h do not fit before the exam. Add study hours or remove days off in Availability.
              </p>
            ))}

            {plan.days.length === 0 ? (
              <p className="muted">You have {upcoming.length} upcoming exam{upcoming.length > 1 ? "s" : ""}. Generate your plan to spread the study hours.</p>
            ) : (
              <>
                <p className="muted">{plan.progress.done_hours} of {plan.progress.total_hours} planned hours done</p>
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
                        {daysOff.has(day.day) && <span className="dayOffTag">Day off</span>}
                      </div>
                      <span className="muted">{day.total_hours} h{day.break_minutes > 0 && <><br />{day.break_minutes} min break time</>}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>
        )}
      </main>
    </>
  );
}
