"use client";
import { CSSProperties, FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Icon from "@/components/Icon";
import Nav from "@/components/Nav";
import { api, Course, errorMessage, requireAuth, Task, TaskCategory, TaskPriority } from "@/lib/api";
import { addDays, parseDate, TASK_TYPES, timeRange } from "@/lib/calendar";
import { dayLabel, isoDate, localToday } from "@/lib/format";

type Draft = {
  title: string; category: TaskCategory; priority: TaskPriority; due_date: string; start_time: string; end_time: string;
  location: string; notes: string; course_id: string;
};
const EMPTY: Draft = { title: "", category: "assignment", priority: "normal", due_date: "", start_time: "", end_time: "", location: "", notes: "", course_id: "" };
const VIEWS = [
  { key: "open", label: "To do" },
  { key: "today", label: "Today" },
  { key: "overdue", label: "Overdue" },
  { key: "done", label: "Done" },
] as const;
type ViewKey = (typeof VIEWS)[number]["key"];

function groupOf(task: Task, today: string, tomorrow: string, weekEnd: string): string {
  if (!task.due_date) return "No date";
  if (task.due_date < today) return "Overdue";
  if (task.due_date === today) return "Today";
  if (task.due_date === tomorrow) return "Tomorrow";
  if (task.due_date <= weekEnd) return "Next 7 days";
  return "Later";
}
const GROUP_ORDER = ["Overdue", "Today", "Tomorrow", "Next 7 days", "Later", "No date"];

/** To-do list: assignments, meetings, errands, housework... Dated tasks also appear on the calendar. */
export default function TodoPage() {
  const router = useRouter();
  const [tasks, setTasks] = useState<Task[] | null>(null);
  const [courses, setCourses] = useState<Course[]>([]);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<Draft>({ ...EMPTY, due_date: localToday() });
  const [editing, setEditing] = useState<Task | null>(null);
  const [view, setView] = useState<ViewKey>("open");
  const [category, setCategory] = useState<TaskCategory | "all">("all");
  const [showMore, setShowMore] = useState(false);

  const today = localToday();
  const tomorrow = isoDate(addDays(parseDate(today), 1));
  const weekEnd = isoDate(addDays(parseDate(today), 7));

  useEffect(() => {
    requireAuth(router);
    api<Task[]>("/api/tasks").then(setTasks).catch((e) => setLoadError(errorMessage(e, "Could not load your tasks.")));
    api<Course[]>("/api/courses").then(setCourses).catch(() => setCourses([]));
  }, [router]);

  async function reload() {
    setTasks(await api<Task[]>("/api/tasks"));
  }

  async function act(action: () => Promise<unknown>) {
    setBusy(true); setError("");
    try {
      await action();
      await reload();
      return true;
    } catch (e) {
      setError(errorMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  function body(d: Draft, done = false) {
    return JSON.stringify({
      title: d.title, category: d.category, priority: d.priority, due_date: d.due_date || null,
      start_time: d.due_date && d.start_time ? d.start_time : null,
      end_time: d.due_date && d.start_time && d.end_time ? d.end_time : null,
      location: d.location || null, notes: d.notes || null, course_id: d.course_id || null, done,
    });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const ok = await act(() => editing
      ? api(`/api/tasks/${editing.id}`, { method: "PUT", body: body(draft, editing.done) })
      : api("/api/tasks", { method: "POST", body: body(draft) }));
    if (ok) { setDraft({ ...EMPTY, due_date: draft.due_date, category: draft.category }); setEditing(null); }
  }

  function startEdit(task: Task) {
    setEditing(task);
    setShowMore(true);
    setDraft({
      title: task.title, category: task.category, priority: task.priority, due_date: task.due_date ?? "",
      start_time: task.start_time?.slice(0, 5) ?? "", end_time: task.end_time?.slice(0, 5) ?? "",
      location: task.location ?? "", notes: task.notes ?? "", course_id: task.course_id ?? "",
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const all = tasks ?? [];
  const shown = all.filter((t) => (category === "all" || t.category === category) && (
    view === "done" ? t.done
      : view === "today" ? !t.done && t.due_date === today
        : view === "overdue" ? !t.done && !!t.due_date && t.due_date < today
          : !t.done));
  const groups = new Map<string, Task[]>();
  for (const task of shown) {
    const group = view === "done" ? "Done" : groupOf(task, today, tomorrow, weekEnd);
    groups.set(group, [...(groups.get(group) ?? []), task]);
  }
  const counts = {
    open: all.filter((t) => !t.done).length,
    today: all.filter((t) => !t.done && t.due_date === today).length,
    overdue: all.filter((t) => !t.done && t.due_date && t.due_date < today).length,
    done: all.filter((t) => t.done).length,
  };

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Calendar · To-do</span>
          <h1>Everything you need to do.</h1>
          <p>Assignments, meetings, errands and housework. Tasks with a date show on your calendar.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your tasks</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}

        <section className="panel">
          <div className="panelHeader">
            <h2>{editing ? "Edit task" : "New task"}</h2>
            <button type="button" className="linkButton" onClick={() => setShowMore(!showMore)}>{showMore ? "Fewer options" : "More options"}</button>
          </div>
          <form className="taskForm" onSubmit={submit}>
            <div className="categoryPicker" role="radiogroup" aria-label="Category">
              {Object.values(TASK_TYPES).map((t) => (
                <button key={t.key} type="button" role="radio" aria-checked={draft.category === t.key}
                  className={`categoryOption${draft.category === t.key ? " on" : ""}`} style={{ "--c": t.color } as CSSProperties}
                  onClick={() => setDraft({ ...draft, category: t.key as TaskCategory })}>
                  <Icon name={t.icon} size={15} /> {t.label}
                </button>
              ))}
            </div>
            <div className="taskMain">
              <label className="grow">
                What
                <input value={draft.title} maxLength={200} required placeholder={draft.category === "assignment" ? "e.g. Lab report 3" : "e.g. Team meeting"}
                  onChange={(e) => setDraft({ ...draft, title: e.target.value })} />
              </label>
              <label>
                Date
                <input type="date" value={draft.due_date} onChange={(e) => setDraft({ ...draft, due_date: e.target.value })} />
              </label>
              <label>
                From
                <input type="time" value={draft.start_time} disabled={!draft.due_date} onChange={(e) => setDraft({ ...draft, start_time: e.target.value })} />
              </label>
              <label>
                To
                <input type="time" value={draft.end_time} disabled={!draft.start_time} onChange={(e) => setDraft({ ...draft, end_time: e.target.value })} />
              </label>
            </div>
            {showMore && (
              <div className="taskMore">
                <label>
                  Priority
                  <select value={draft.priority} onChange={(e) => setDraft({ ...draft, priority: e.target.value as TaskPriority })}>
                    <option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option>
                  </select>
                </label>
                <label>
                  Course
                  <select value={draft.course_id} onChange={(e) => setDraft({ ...draft, course_id: e.target.value })}>
                    <option value="">No course</option>
                    {courses.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                </label>
                <label>
                  Where
                  <input value={draft.location} maxLength={200} placeholder="e.g. Library, room 3" onChange={(e) => setDraft({ ...draft, location: e.target.value })} />
                </label>
                <label className="span">
                  Notes
                  <textarea value={draft.notes} maxLength={5000} rows={2} onChange={(e) => setDraft({ ...draft, notes: e.target.value })} />
                </label>
              </div>
            )}
            <div className="formActions">
              <button type="submit" disabled={busy}>{editing ? "Save changes" : "Add task"}</button>
              {editing && <button type="button" className="secondary" onClick={() => { setEditing(null); setDraft({ ...EMPTY, due_date: today }); }}>Cancel</button>}
              {!draft.due_date && <span className="muted">No date: the task stays in your list but not on the calendar.</span>}
            </div>
            {error && <p className="error" role="alert">{error}</p>}
          </form>
        </section>

        <div className="todoToolbar">
          <div className="segmented" role="tablist" aria-label="Show">
            {VIEWS.map((v) => (
              <button key={v.key} type="button" role="tab" aria-selected={view === v.key} className={view === v.key ? "active" : ""} onClick={() => setView(v.key)}>
                {v.label} <b>{counts[v.key]}</b>
              </button>
            ))}
          </div>
          <select aria-label="Category filter" className="compactSelect" value={category} onChange={(e) => setCategory(e.target.value as TaskCategory | "all")}>
            <option value="all">All categories</option>
            {Object.values(TASK_TYPES).map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
          </select>
        </div>

        {tasks && shown.length === 0 && (
          <div className="empty"><h2>{view === "done" ? "Nothing done yet" : "Nothing to do here"}</h2><p>{view === "overdue" ? "No overdue tasks. Nice." : "Add a task above."}</p></div>
        )}

        {[...GROUP_ORDER, "Done"].filter((g) => groups.has(g)).map((group) => (
          <section key={group} className="taskGroup">
            <h3 className={group === "Overdue" ? "overdue" : ""}>{group} <span>{groups.get(group)!.length}</span></h3>
            <ul>
              {groups.get(group)!.map((task) => {
                const type = TASK_TYPES[task.category];
                return (
                  <li key={task.id} className={`taskRow${task.done ? " done" : ""}`} style={{ "--c": type.color } as CSSProperties}>
                    <button type="button" className={`tick${task.done ? " on" : ""}`} disabled={busy}
                      aria-label={task.done ? `Mark ${task.title} as not done` : `Mark ${task.title} as done`} aria-pressed={task.done}
                      onClick={() => act(() => api(`/api/tasks/${task.id}/done`, { method: "PATCH", body: JSON.stringify({ done: !task.done }) }))}>
                      <Icon name="check" size={14} />
                    </button>
                    <span className="itemIcon" title={type.label}><Icon name={type.icon} size={15} /></span>
                    <div className="taskBody">
                      <strong>{task.title}</strong>
                      <span className="taskMeta">
                        <span>{type.label}</span>
                        {task.due_date && <span>{task.due_date === today ? "Today" : dayLabel(task.due_date)}{task.start_time ? `, ${timeRange(task)}` : ""}</span>}
                        {task.course_name && <span>{task.course_name}</span>}
                        {task.location && <span>{task.location}</span>}
                      </span>
                      {task.notes && <span className="taskNotes">{task.notes}</span>}
                    </div>
                    {task.priority === "high" && <span className="priorityTag">High</span>}
                    <div className="rowActions">
                      <button type="button" className="linkButton" onClick={() => startEdit(task)}>Edit</button>
                      <button type="button" className="linkButton" disabled={busy}
                        onClick={() => { if (window.confirm(`Delete "${task.title}"?`)) act(() => api(`/api/tasks/${task.id}`, { method: "DELETE" })); }}>Delete</button>
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </main>
    </>
  );
}
