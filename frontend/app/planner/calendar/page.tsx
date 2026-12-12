"use client";
import { useState } from "react";
import Nav from "@/components/Nav";
import { apiDownload, StudyTask } from "@/lib/api";
import { isoDate } from "@/lib/format";
import { useAction, usePlan } from "@/lib/usePlan";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** The days shown for a month: whole weeks, Monday first. */
function monthGrid(year: number, month: number): Date[] {
  const first = new Date(year, month, 1);
  const start = new Date(year, month, 1 - ((first.getDay() + 6) % 7));
  const last = new Date(year, month + 1, 0);
  const days: Date[] = [];
  for (let d = new Date(start); d <= last || days.length % 7 !== 0; d.setDate(d.getDate() + 1)) days.push(new Date(d));
  return days;
}

/** ExamSprint "Calendar" tab: the plan on a month calendar, plus an .ics export. */
export default function CalendarPage() {
  const { plan, loadError } = usePlan();
  const download = useAction();
  const now = new Date();
  const [month, setMonth] = useState({ year: now.getFullYear(), month: now.getMonth() });

  const tasksByDay = new Map<string, StudyTask[]>();
  plan?.days.forEach((d) => tasksByDay.set(d.day, d.tasks));
  const examsByDay = new Map<string, string[]>();
  plan?.exams.forEach((e) => examsByDay.set(e.exam_date, [...(examsByDay.get(e.exam_date) ?? []), e.subject]));
  const daysOff = new Set(plan?.days_off ?? []);

  const shift = (delta: number) => setMonth(({ year, month: m }) => {
    const d = new Date(year, m + delta, 1);
    return { year: d.getFullYear(), month: d.getMonth() };
  });
  const title = new Date(month.year, month.month, 1).toLocaleDateString("en-GB", { month: "long", year: "numeric" });

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Exam planner · Calendar</span>
          <h1>Your session on a calendar.</h1>
          <p>Exams and study sessions by date. Export them to Google Calendar, Apple Calendar or Outlook.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your calendar</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!plan && !loadError && <p>Loading your calendar…</p>}

        {plan && (
          <section className="panel">
            <div className="panelHeader">
              <div className="monthSwitch">
                <button type="button" className="secondary" aria-label="Previous month" onClick={() => shift(-1)}>←</button>
                <h2>{title}</h2>
                <button type="button" className="secondary" aria-label="Next month" onClick={() => shift(1)}>→</button>
                <button type="button" className="linkButton" onClick={() => setMonth({ year: now.getFullYear(), month: now.getMonth() })}>Today</button>
              </div>
              <button type="button" disabled={download.busy || (plan.exams.length === 0 && plan.days.length === 0)}
                onClick={() => download.run(() => apiDownload("/api/planner/calendar.ics", "studenthub-study-plan.ics"))}>
                Export to calendar (.ics)
              </button>
            </div>
            {download.error && <p className="error" role="alert">{download.error}</p>}

            <div className="calendar" role="grid" aria-label={title}>
              {WEEKDAYS.map((name) => <div key={name} className="calendarHead" role="columnheader">{name}</div>)}
              {monthGrid(month.year, month.month).map((date) => {
                const key = isoDate(date);
                const tasks = tasksByDay.get(key) ?? [];
                const exams = examsByDay.get(key) ?? [];
                const classes = ["calendarDay",
                  date.getMonth() !== month.month ? "otherMonth" : "",
                  key === plan.today ? "today" : "",
                  daysOff.has(key) ? "off" : ""].filter(Boolean).join(" ");
                return (
                  <div key={key} className={classes} role="gridcell">
                    <span className="calendarDate">{date.getDate()}</span>
                    {exams.map((subject) => <span key={subject} className="calendarExam">Exam: {subject}</span>)}
                    {tasks.map((t) => (
                      <span key={t.id} className={`calendarTask${t.done ? " done" : ""}${t.missed ? " missed" : ""}`}>
                        {t.done ? "✓ " : ""}{t.subject} {t.hours}h
                      </span>
                    ))}
                    {daysOff.has(key) && <span className="dayOffTag">Day off</span>}
                  </div>
                );
              })}
            </div>
            <p className="muted calendarLegend">
              <span className="calendarExam">Exam</span> <span className="calendarTask">Study session</span>{" "}
              <span className="calendarTask done">✓ Done</span> <span className="calendarTask missed">Missed</span>
            </p>
          </section>
        )}
      </main>
    </>
  );
}
