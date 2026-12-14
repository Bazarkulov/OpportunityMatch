"use client";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, Availability, DayOff, errorMessage, requireAuth } from "@/lib/api";
import { dayLabel, localToday } from "@/lib/format";
import { useAction } from "@/lib/usePlan";

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

/** ExamSprint "Availability" tab: study hours per weekday and days off, used when the plan is generated. */
export default function AvailabilityPage() {
  const router = useRouter();
  const [availability, setAvailability] = useState<Availability | null>(null);
  const [hours, setHours] = useState<number[]>([]);
  const [dailyLimit, setDailyLimit] = useState(6);
  const [breakMinutes, setBreakMinutes] = useState(10);
  const [loadError, setLoadError] = useState("");
  const [saved, setSaved] = useState(false);
  const [dayOff, setDayOff] = useState({ day: "", reason: "" });
  const save = useAction();
  const off = useAction();
  const today = localToday();

  useEffect(() => {
    requireAuth(router);
    api<Availability>("/api/planner/availability")
      .then((value) => { setAvailability(value); setHours(value.weekday_hours); setDailyLimit(value.daily_limit); setBreakMinutes(value.break_minutes); })
      .catch((e) => setLoadError(errorMessage(e, "Could not load your availability.")));
  }, [router]);

  function saveHours(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    save.run(() => api<Availability>("/api/planner/availability", { method: "PUT", body: JSON.stringify({ weekday_hours: hours, daily_limit: dailyLimit, break_minutes: breakMinutes }) }),
      (value) => { setAvailability(value); setDailyLimit(value.daily_limit); setBreakMinutes(value.break_minutes); setSaved(true); });
  }

  async function addDayOff(event: FormEvent) {
    event.preventDefault();
    const ok = await off.run(async () => {
      await api<DayOff>(`/api/planner/days-off?today=${today}`, { method: "POST", body: JSON.stringify({ day: dayOff.day, reason: dayOff.reason || null }) });
      return api<Availability>("/api/planner/availability");
    }, setAvailability);
    if (ok) setDayOff({ day: "", reason: "" });
  }

  function removeDayOff(item: DayOff) {
    off.run(async () => {
      await api(`/api/planner/days-off/${item.id}`, { method: "DELETE" });
      return api<Availability>("/api/planner/availability");
    }, setAvailability);
  }

  const weekly = hours.reduce((sum, h) => sum + h, 0);

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Exam planner · Availability</span>
          <h1>When can you study?</h1>
          <p>The plan never puts more hours on a day than you allow here, and nothing on your days off. Regenerate the plan after a change.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your availability</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!availability && !loadError && <p>Loading your availability…</p>}

        {availability && (
          <>
            <section className="panel">
              <div className="panelHeader"><h2>Study hours per weekday</h2><span className="muted">{weekly} h per week</span></div>
              <form onSubmit={saveHours}>
                <div className="weekdayGrid">
                  <label>Maximum study hours per day<input type="number" min={1} max={12} value={dailyLimit} onChange={(e) => { setDailyLimit(Math.min(12, Math.max(1, Number(e.target.value) || 1))); setSaved(false); }} /></label>
                  <label>Break between study hours (minutes)<input type="number" min={0} max={60} step={5} value={breakMinutes} onChange={(e) => { setBreakMinutes(Math.min(60, Math.max(0, Number(e.target.value) || 0))); setSaved(false); }} /></label>
                </div>
                <p className="muted">The daily maximum caps each weekday’s hours. Breaks are shown as protected time between hourly study blocks; the planner schedules study by day, not by clock time.</p>
                <div className="weekdayGrid">
                  {WEEKDAYS.map((name, index) => (
                    <label key={name}>
                      {name}
                      <input type="number" min={0} max={12} value={hours[index]}
                        onChange={(e) => {
                          const next = [...hours];
                          next[index] = Math.min(12, Math.max(0, Math.round(Number(e.target.value) || 0)));
                          setHours(next); setSaved(false);
                        }} />
                    </label>
                  ))}
                </div>
                <div className="formActions">
                  <button type="submit" disabled={save.busy}>Save hours</button>
                  {saved && <span className="check">Saved. Regenerate your study plan to apply it.</span>}
                </div>
              </form>
              {save.error && <p className="error" role="alert">{save.error}</p>}
            </section>

            <section className="panel">
              <div className="panelHeader"><h2>Days off</h2><span className="muted">No study is planned on these dates</span></div>
              <form className="dayOffForm" onSubmit={addDayOff}>
                <label>
                  Date
                  <input type="date" min={today} value={dayOff.day} onChange={(e) => setDayOff({ ...dayOff, day: e.target.value })} required />
                </label>
                <label>
                  Reason (optional)
                  <input value={dayOff.reason} maxLength={120} placeholder="e.g. Part-time job" onChange={(e) => setDayOff({ ...dayOff, reason: e.target.value })} />
                </label>
                <button type="submit" disabled={off.busy}>Add day off</button>
              </form>
              {off.error && <p className="error" role="alert">{off.error}</p>}
              {availability.days_off.length === 0 ? (
                <p className="muted">No days off.</p>
              ) : (
                <ul className="examList">
                  {availability.days_off.map((item) => (
                    <li key={item.id} className="dayOffRow">
                      <strong>{dayLabel(item.day)}</strong>
                      <span className="muted">{item.reason || "No reason given"}</span>
                      <button type="button" className="linkButton" disabled={off.busy} onClick={() => removeDayOff(item)}>Remove</button>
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
