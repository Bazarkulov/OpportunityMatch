"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, errorMessage, requireAuth, StudyStats } from "@/lib/api";
import { dayLabel, examCountdown, localToday } from "@/lib/format";

/** A clean axis maximum: 2, 4, 6, 8, 10 or 12 hours. */
function axisMax(values: number[]) {
  return Math.max(2, Math.ceil(Math.max(...values, 1) / 2) * 2);
}

/** ExamSprint "Statistics" tab: streak, hours studied, planned vs done per day, readiness per exam. */
export default function StatsPage() {
  const router = useRouter();
  const [stats, setStats] = useState<StudyStats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    requireAuth(router);
    api<StudyStats>(`/api/planner/stats?today=${localToday()}`)
      .then(setStats)
      .catch((e) => setError(errorMessage(e, "Could not load your statistics.")));
  }, [router]);

  const max = stats ? axisMax(stats.daily.map((d) => d.planned_hours)) : 2;

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Exam planner · Statistics</span>
          <h1>How your preparation is going.</h1>
          <p>Your study streak, the hours you have done, and how ready you are for each exam.</p>
        </div>

        {error && <div className="empty"><h2>Could not load your statistics</h2><p>{error}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!stats && !error && <p>Loading your statistics…</p>}

        {stats && (
          <>
            <section className="summaryRow" aria-label="Summary">
              <div className="summaryCard"><span className="label">Study streak</span><strong>{stats.streak_days} {stats.streak_days === 1 ? "day" : "days"}</strong></div>
              <div className="summaryCard"><span className="label">Hours done, last 7 days</span><strong>{stats.done_hours_last_7_days} h</strong></div>
              <div className="summaryCard"><span className="label">Hours done in total</span><strong>{stats.done_hours_total} h</strong></div>
              <div className="summaryCard"><span className="label">Missed sessions</span><strong>{stats.sessions_missed}</strong></div>
            </section>

            <section className="panel">
              <div className="panelHeader">
                <h2>Planned and done hours</h2>
                <div className="chartLegend" aria-hidden="true">
                  <span><i className="swatch planned" />Planned</span>
                  <span><i className="swatch done" />Done</span>
                </div>
              </div>
              <p className="muted">The past week and the coming week. Hover a day for its numbers.</p>
              <div className="hoursChart" role="img" aria-label="Planned and done study hours per day for the past and coming week">
                <div className="chartGrid" aria-hidden="true">
                  {[max, max / 2, 0].map((value) => <span key={value}>{value} h</span>)}
                </div>
                <div className="chartColumns">
                  {stats.daily.map((d) => (
                    <div key={d.day} className={`chartColumn${d.day === stats.today ? " today" : ""}`} tabIndex={0}>
                      <div className="chartBars">
                        {d.planned_hours > 0 && <i className="planned" style={{ height: `${(100 * d.planned_hours) / max}%` }} />}
                        {d.done_hours > 0 && <i className="done" style={{ height: `${(100 * d.done_hours) / max}%` }} />}
                      </div>
                      <span className="chartLabel">{d.day === stats.today ? "Today" : dayLabel(d.day).split(" ").slice(0, 2).join(" ")}</span>
                      <span className="chartTip" role="tooltip">
                        <b>{dayLabel(d.day)}</b>
                        {d.planned_hours} h planned · {d.done_hours} h done
                      </span>
                    </div>
                  ))}
                </div>
              </div>
              <details className="tableView">
                <summary>Show as table</summary>
                <table>
                  <thead><tr><th>Day</th><th>Planned</th><th>Done</th></tr></thead>
                  <tbody>
                    {stats.daily.map((d) => <tr key={d.day}><td>{dayLabel(d.day)}</td><td>{d.planned_hours} h</td><td>{d.done_hours} h</td></tr>)}
                  </tbody>
                </table>
              </details>
            </section>

            <section className="panel">
              <div className="panelHeader"><h2>Exam readiness</h2><span className="muted">Hours done out of the hours each exam needs</span></div>
              {stats.exams.length === 0 ? (
                <p className="muted">No upcoming exams.</p>
              ) : (
                <ul className="readinessList">
                  {stats.exams.map((e) => (
                    <li key={e.exam_id}>
                      <div className="readinessHead">
                        <strong>{e.subject}</strong>
                        <span className="deadlineBadge">{examCountdown(e.days_left)}</span>
                        <span className="muted">{e.done_hours} of {e.target_hours} h</span>
                        <b>{e.readiness_percent}%</b>
                      </div>
                      <div className="bar large" role="meter" aria-valuenow={e.readiness_percent} aria-valuemin={0} aria-valuemax={100} aria-label={`${e.subject} readiness`}>
                        <i style={{ width: `${e.readiness_percent}%` }} />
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
