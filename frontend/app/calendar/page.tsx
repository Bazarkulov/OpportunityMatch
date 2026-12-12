"use client";
import { CSSProperties, FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Icon from "@/components/Icon";
import Nav from "@/components/Nav";
import { api, apiDownload, CalendarItem, errorMessage, requireAuth, TaskCategory } from "@/lib/api";
import { addDays, FILTERS, filterKey, itemType, KIND_TYPES, minutes, parseDate, startOfWeek, TASK_TYPES, timeRange } from "@/lib/calendar";
import { isoDate, localToday } from "@/lib/format";

type View = "month" | "week" | "agenda";
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const HOUR_PX = 52;

/** Whole weeks (Monday first) covering the month of `anchor`. */
function monthDays(anchor: Date): Date[] {
  const first = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
  const last = new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0);
  const days: Date[] = [];
  for (let d = startOfWeek(first); d <= last || days.length % 7 !== 0; d = addDays(d, 1)) days.push(d);
  return days;
}

function rangeFor(view: View, anchor: Date): Date[] {
  if (view === "month") return monthDays(anchor);
  if (view === "week") return Array.from({ length: 7 }, (_, i) => addDays(startOfWeek(anchor), i));
  return Array.from({ length: 30 }, (_, i) => addDays(anchor, i));
}

function longDay(iso: string) {
  return parseDate(iso).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
}

/** Side-by-side lanes for timed items that overlap within one day. */
function layoutTimed(items: CalendarItem[]) {
  const timed = items.filter((i) => i.start_time).map((i) => {
    const start = minutes(i.start_time!);
    return { item: i, start, end: i.end_time ? minutes(i.end_time) : start + 60, lane: 0, lanes: 1 };
  }).sort((a, b) => a.start - b.start || a.end - b.end);
  let cluster: typeof timed = [];
  let clusterEnd = -1;
  const close = () => { const lanes = Math.max(...cluster.map((c) => c.lane)) + 1; cluster.forEach((c) => { c.lanes = lanes; }); };
  for (const block of timed) {
    if (cluster.length && block.start >= clusterEnd) { close(); cluster = []; }
    const used = new Set(cluster.filter((c) => c.end > block.start).map((c) => c.lane));
    while (used.has(block.lane)) block.lane += 1;
    cluster.push(block);
    clusterEnd = Math.max(clusterEnd, block.end);
  }
  if (cluster.length) close();
  return timed;
}

export default function CalendarPage() {
  const router = useRouter();
  const today = localToday();
  const [view, setView] = useState<View>("month");
  const [anchor, setAnchor] = useState(() => parseDate(localToday()));
  const [selected, setSelected] = useState(today);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [data, setData] = useState<{ key: string; items: CalendarItem[] } | null>(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState(false);
  const [quick, setQuick] = useState({ title: "", category: "assignment" as TaskCategory, start: "", end: "" });
  const [quickError, setQuickError] = useState("");

  const days = rangeFor(view, anchor);
  const start = isoDate(days[0]);
  const end = isoDate(days[days.length - 1]);
  const key = `${start}:${end}:${version}`;

  useEffect(() => {
    requireAuth(router);
    api<CalendarItem[]>(`/api/calendar?start=${start}&end=${end}`)
      .then((items) => { setData({ key: `${start}:${end}:${version}`, items }); setError(""); })
      .catch((e) => setError(errorMessage(e, "Could not load your calendar.")));
  }, [router, start, end, version]);

  const items = data?.items ?? [];
  const loading = data?.key !== key;
  const visible = items.filter((i) => !hidden.has(filterKey(i)));
  const byDay = new Map<string, CalendarItem[]>();
  for (const item of visible) byDay.set(item.day, [...(byDay.get(item.day) ?? []), item]);
  const selectedItems = items.filter((i) => i.day === selected);
  const daysOff = new Set(items.filter((i) => i.kind === "day_off").map((i) => i.day));

  function move(step: number) {
    if (view === "month") setAnchor(new Date(anchor.getFullYear(), anchor.getMonth() + step, 1));
    else setAnchor(addDays(anchor, step * (view === "week" ? 7 : 30)));
  }

  function goToday() {
    setAnchor(parseDate(today));
    setSelected(today);
  }

  function pick(iso: string) {
    setSelected(iso);
    setQuickError("");
  }

  function toggleFilter(name: string) {
    const next = new Set(hidden);
    if (next.has(name)) next.delete(name); else next.add(name);
    setHidden(next);
  }

  async function toggleDone(item: CalendarItem) {
    setBusy(true);
    try {
      if (item.kind === "task") {
        await api(`/api/tasks/${item.id.slice(5)}/done`, { method: "PATCH", body: JSON.stringify({ done: !item.done }) });
      } else if (item.kind === "study") {
        await api(`/api/planner/tasks/${item.id.slice(6)}?today=${today}`, { method: "PATCH", body: JSON.stringify({ done: !item.done }) });
      }
      setVersion((v) => v + 1);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function addQuick(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setQuickError("");
    try {
      await api("/api/tasks", {
        method: "POST",
        body: JSON.stringify({ title: quick.title, category: quick.category, due_date: selected,
          start_time: quick.start || null, end_time: quick.start && quick.end ? quick.end : null }),
      });
      setQuick({ ...quick, title: "", start: "", end: "" });
      setVersion((v) => v + 1);
    } catch (e) {
      setQuickError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  const title = view === "month"
    ? anchor.toLocaleDateString("en-GB", { month: "long", year: "numeric" })
    : view === "week"
      ? `${days[0].toLocaleDateString("en-GB", { day: "numeric", month: "short" })} – ${days[6].toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}`
      : `Next 30 days from ${days[0].toLocaleDateString("en-GB", { day: "numeric", month: "short" })}`;

  return (
    <>
      <Nav />
      <main className="page wide calendarPage">
        <div className="calToolbar">
          <div className="calTitle">
            <span className="eyebrow">Calendar</span>
            <h1>{title}</h1>
          </div>
          <div className="calControls">
            <div className="calNav">
              <button type="button" className="iconButton" aria-label="Previous" onClick={() => move(-1)}><Icon name="chevronLeft" size={18} /></button>
              <button type="button" className="secondary todayButton" onClick={goToday}>Today</button>
              <button type="button" className="iconButton" aria-label="Next" onClick={() => move(1)}><Icon name="chevronRight" size={18} /></button>
            </div>
            <div className="segmented" role="tablist" aria-label="Calendar view">
              {(["month", "week", "agenda"] as View[]).map((v) => (
                <button key={v} type="button" role="tab" aria-selected={view === v} className={view === v ? "active" : ""}
                  onClick={() => { setView(v); setAnchor(parseDate(selected)); }}>
                  {v[0].toUpperCase() + v.slice(1)}
                </button>
              ))}
            </div>
            <button type="button" className="secondary exportButton" disabled={busy}
              onClick={() => apiDownload("/api/calendar/export.ics", "studenthub-calendar.ics").catch((e) => setError(errorMessage(e)))}>
              <Icon name="download" /> Export
            </button>
          </div>
        </div>

        <div className="filterChips" role="group" aria-label="Show on calendar">
          {FILTERS.map((f) => {
            const count = items.filter((i) => filterKey(i) === f.key).length;
            const on = !hidden.has(f.key);
            return (
              <button key={f.key} type="button" aria-pressed={on} className={`chip${on ? " on" : ""}`}
                style={{ "--c": f.color } as CSSProperties} onClick={() => toggleFilter(f.key)}>
                <span className="chipIcon"><Icon name={f.icon} size={14} /></span>{f.label}<b>{count}</b>
              </button>
            );
          })}
          {loading && <span className="muted calLoading">Loading…</span>}
        </div>
        {error && <p className="error" role="alert">{error}</p>}

        <div className="calLayout">
          <section className="calMain" aria-label="Calendar">
            {view === "month" && (
              <div className="monthGrid">
                {WEEKDAYS.map((d, i) => <div key={d} className={`monthHead${i > 4 ? " weekend" : ""}`}>{d}</div>)}
                {days.map((date) => {
                  const iso = isoDate(date);
                  const dayItems = (byDay.get(iso) ?? []).filter((i) => i.kind !== "day_off");
                  const classes = ["monthCell",
                    date.getMonth() !== anchor.getMonth() ? "outside" : "",
                    date.getDay() === 0 || date.getDay() === 6 ? "weekend" : "",
                    iso === today ? "isToday" : "", iso === selected ? "isSelected" : "",
                    daysOff.has(iso) && !hidden.has("day_off") ? "isOff" : ""].filter(Boolean).join(" ");
                  return (
                    <div key={iso} className={classes} onClick={() => pick(iso)} role="button" tabIndex={0}
                      aria-label={`${longDay(iso)}, ${dayItems.length} items`} onKeyDown={(e) => { if (e.key === "Enter") pick(iso); }}>
                      <div className="cellHead">
                        <span className="dateNum">{date.getDate()}</span>
                        {daysOff.has(iso) && !hidden.has("day_off") && <span className="offLabel"><Icon name="day_off" size={12} /> Off</span>}
                      </div>
                      {dayItems.slice(0, 3).map((item) => <Pill key={item.id} item={item} />)}
                      {dayItems.length > 3 && <span className="moreLink">+{dayItems.length - 3} more</span>}
                    </div>
                  );
                })}
              </div>
            )}

            {view === "week" && <WeekView days={days} byDay={byDay} today={today} selected={selected} onPick={pick} daysOff={hidden.has("day_off") ? new Set() : daysOff} />}

            {view === "agenda" && (
              <div className="agenda">
                {days.filter((d) => byDay.has(isoDate(d))).length === 0 && !loading && (
                  <p className="muted agendaEmpty">Nothing in the next 30 days. Add a task, an exam or an application deadline.</p>
                )}
                {days.map((date) => {
                  const iso = isoDate(date);
                  const dayItems = byDay.get(iso);
                  if (!dayItems) return null;
                  return (
                    <div key={iso} className={`agendaDay${iso === selected ? " isSelected" : ""}`} onClick={() => pick(iso)}>
                      <div className="agendaDate">
                        <span className="agendaNum">{date.getDate()}</span>
                        <span>{date.toLocaleDateString("en-GB", { weekday: "short", month: "short" })}</span>
                        {iso === today && <span className="todayTag">Today</span>}
                      </div>
                      <ul>
                        {dayItems.map((item) => <ItemRow key={item.id} item={item} compact />)}
                      </ul>
                    </div>
                  );
                })}
              </div>
            )}

            <div className="calLegend" aria-label="Legend">
              {[KIND_TYPES.exam, KIND_TYPES.study, ...Object.values(TASK_TYPES), KIND_TYPES.application].map((t) => (
                <span key={t.key} style={{ "--c": t.color } as CSSProperties}><i className="legendIcon"><Icon name={t.icon} size={12} /></i>{t.label}</span>
              ))}
            </div>
          </section>

          <aside className="dayPanel" aria-label={`Selected day: ${longDay(selected)}`}>
            <div className="dayPanelHead">
              <h2>{longDay(selected)}</h2>
              {selected === today && <span className="todayTag">Today</span>}
            </div>
            {selectedItems.length === 0 ? (
              <p className="muted">{data ? "Nothing planned for this day." : "Loading…"}</p>
            ) : (
              <ul className="dayItems">
                {selectedItems.map((item) => (
                  <ItemRow key={item.id} item={item} onToggle={item.kind === "task" || item.kind === "study" ? () => toggleDone(item) : undefined} busy={busy} />
                ))}
              </ul>
            )}

            <form className="quickAdd" onSubmit={addQuick}>
              <h3><Icon name="plus" /> Add to this day</h3>
              <input aria-label="Task title" placeholder="e.g. Submit lab report" value={quick.title} maxLength={200} required
                onChange={(e) => setQuick({ ...quick, title: e.target.value })} />
              <div className="quickRow">
                <select aria-label="Category" value={quick.category} onChange={(e) => setQuick({ ...quick, category: e.target.value as TaskCategory })}>
                  {Object.values(TASK_TYPES).map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
                </select>
                <input aria-label="Start time" type="time" value={quick.start} onChange={(e) => setQuick({ ...quick, start: e.target.value })} />
                <input aria-label="End time" type="time" value={quick.end} disabled={!quick.start} onChange={(e) => setQuick({ ...quick, end: e.target.value })} />
              </div>
              <button type="submit" disabled={busy}>Add task</button>
              {quickError && <p className="error" role="alert">{quickError}</p>}
              <Link className="linkButton" href="/todo">More options in To-do →</Link>
            </form>
          </aside>
        </div>
      </main>
    </>
  );
}

function Pill({ item }: { item: CalendarItem }) {
  const type = itemType(item);
  return (
    <span className={`calPill${item.done ? " done" : ""}`} style={{ "--c": type.color } as CSSProperties} title={`${type.label}: ${item.title}`}>
      <Icon name={type.icon} size={12} />
      {item.start_time && <b>{item.start_time.slice(0, 5)}</b>}
      <span className="pillText">{item.title}</span>
    </span>
  );
}

function ItemRow({ item, onToggle, busy, compact }: { item: CalendarItem; onToggle?: () => void; busy?: boolean; compact?: boolean }) {
  const type = itemType(item);
  return (
    <li className={`itemRow${item.done ? " done" : ""}${compact ? " compact" : ""}`} style={{ "--c": type.color } as CSSProperties}>
      <span className="itemIcon"><Icon name={type.icon} size={compact ? 14 : 16} /></span>
      <div className="itemBody">
        <strong>{item.title}</strong>
        <span className="muted">{[timeRange(item), item.subtitle ?? type.label].filter(Boolean).join(" · ")}</span>
      </div>
      {onToggle && (
        <button type="button" className={`tick${item.done ? " on" : ""}`} disabled={busy} onClick={onToggle}
          aria-label={item.done ? `Mark ${item.title} as not done` : `Mark ${item.title} as done`} aria-pressed={item.done}>
          <Icon name="check" size={14} />
        </button>
      )}
      {!compact && <Link className="itemOpen" href={item.link} aria-label={`Open ${item.title}`}><Icon name="chevronRight" size={16} /></Link>}
    </li>
  );
}

function WeekView({ days, byDay, today, selected, onPick, daysOff }: {
  days: Date[]; byDay: Map<string, CalendarItem[]>; today: string; selected: string; onPick: (iso: string) => void; daysOff: Set<string>;
}) {
  const all = days.flatMap((d) => byDay.get(isoDate(d)) ?? []);
  const timed = all.filter((i) => i.start_time);
  const firstHour = Math.min(7, ...timed.map((i) => Math.floor(minutes(i.start_time!) / 60)));
  const lastHour = Math.max(22, ...timed.map((i) => Math.ceil((i.end_time ? minutes(i.end_time) : minutes(i.start_time!) + 60) / 60)));
  const hours = Array.from({ length: lastHour - firstHour }, (_, i) => firstHour + i);
  const now = new Date();
  const nowMinutes = now.getHours() * 60 + now.getMinutes();

  return (
    <div className="weekView" style={{ "--hours": hours.length, "--hour": `${HOUR_PX}px` } as CSSProperties}>
      <div className="weekCorner" />
      {days.map((d) => {
        const iso = isoDate(d);
        return (
          <button key={iso} type="button" className={`weekHead${iso === today ? " isToday" : ""}${iso === selected ? " isSelected" : ""}`} onClick={() => onPick(iso)}>
            <span>{WEEKDAYS[(d.getDay() + 6) % 7]}</span><b>{d.getDate()}</b>
          </button>
        );
      })}

      <div className="allDayLabel">All day</div>
      {days.map((d) => {
        const iso = isoDate(d);
        const untimed = (byDay.get(iso) ?? []).filter((i) => !i.start_time && i.kind !== "day_off");
        return (
          <div key={iso} className={`allDayCell${daysOff.has(iso) ? " isOff" : ""}`} onClick={() => onPick(iso)}>
            {untimed.map((item) => <Pill key={item.id} item={item} />)}
          </div>
        );
      })}

      <div className="hourLabels">
        {hours.map((h) => <span key={h} style={{ top: (h - firstHour) * HOUR_PX }}>{String(h).padStart(2, "0")}:00</span>)}
      </div>
      {days.map((d) => {
        const iso = isoDate(d);
        return (
          <div key={iso} className={`dayColumn${daysOff.has(iso) ? " isOff" : ""}${iso === today ? " isToday" : ""}`} onClick={() => onPick(iso)}>
            {layoutTimed(byDay.get(iso) ?? []).map(({ item, start, end, lane, lanes }) => {
              const type = itemType(item);
              const style = {
                "--c": type.color,
                top: ((start - firstHour * 60) / 60) * HOUR_PX,
                height: Math.max(26, ((end - start) / 60) * HOUR_PX - 3),
                left: `calc(${(100 / lanes) * lane}% + 3px)`,
                width: `calc(${100 / lanes}% - 6px)`,
              } as CSSProperties;
              return (
                <div key={item.id} className={`timedBlock${end - start < 50 ? " short" : ""}${item.done ? " done" : ""}`} style={style} title={`${item.title} ${timeRange(item)}`}>
                  <span className="blockTitle"><Icon name={type.icon} size={12} /> {item.title}</span>
                  <span className="blockTime">{timeRange(item)}</span>
                </div>
              );
            })}
            {iso === today && nowMinutes >= firstHour * 60 && nowMinutes <= lastHour * 60 && (
              <div className="nowLine" style={{ top: ((nowMinutes - firstHour * 60) / 60) * HOUR_PX }} aria-hidden="true" />
            )}
          </div>
        );
      })}
    </div>
  );
}
