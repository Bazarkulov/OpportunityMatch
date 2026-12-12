"use client";
import { DragEvent, FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, Application, ApplicationStatus, errorMessage, requireAuth } from "@/lib/api";
import { STATUS_LABELS } from "@/lib/calendar";
import { dayLabel, deadlineLabel } from "@/lib/format";

const STATUSES: ApplicationStatus[] = ["planning", "applied", "interview", "offer", "rejected"];
const HINTS: Record<ApplicationStatus, string> = {
  planning: "Preparing documents",
  applied: "Sent, waiting for an answer",
  interview: "Invited to the next step",
  offer: "Accepted",
  rejected: "Not this time",
};

/** Application tracker: a board from "Planning" to "Offer" or "Rejected". Cards can be dragged between columns. */
export default function ApplicationsPage() {
  const router = useRouter();
  const [apps, setApps] = useState<Application[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState(false);
  const [draft, setDraft] = useState({ title: "", organization: "", url: "", deadline: "", status: "planning" as ApplicationStatus });
  const [notesFor, setNotesFor] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [dragOver, setDragOver] = useState<ApplicationStatus | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Application[]>("/api/applications").then(setApps).catch((e) => setLoadError(errorMessage(e, "Could not load your applications.")));
  }, [router]);

  async function act(action: () => Promise<unknown>) {
    setBusy(true); setError("");
    try {
      await action();
      setApps(await api<Application[]>("/api/applications"));
      return true;
    } catch (e) {
      setError(errorMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  const patch = (id: string, fields: object) => act(() => api(`/api/applications/${id}`, { method: "PATCH", body: JSON.stringify(fields) }));

  async function add(event: FormEvent) {
    event.preventDefault();
    const ok = await act(() => api("/api/applications", {
      method: "POST",
      body: JSON.stringify({ title: draft.title, organization: draft.organization, url: draft.url || null,
        deadline: draft.deadline || null, status: draft.status }),
    }));
    if (ok) { setDraft({ title: "", organization: "", url: "", deadline: "", status: "planning" }); setAdding(false); }
  }

  function drop(event: DragEvent, status: ApplicationStatus) {
    event.preventDefault();
    setDragOver(null);
    const id = event.dataTransfer.getData("text/plain");
    const app = apps?.find((a) => a.id === id);
    if (app && app.status !== status) patch(id, { status });
  }

  const all = apps ?? [];
  const active = all.filter((a) => ["applied", "interview"].includes(a.status)).length;

  return (
    <>
      <Nav />
      <main className="page wide">
        <div className="pageTitle">
          <span className="eyebrow">Opportunities · Applications</span>
          <h1>Track every application.</h1>
          <p>Move each application from planning to an answer. Track listings from Discover or Saved, or add any application by hand. Deadlines show on your calendar.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your applications</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}

        {apps && (
          <>
            <section className="summaryRow" aria-label="Summary">
              <div className="summaryCard"><span className="label">Applications</span><strong>{all.length}</strong></div>
              <div className="summaryCard"><span className="label">Waiting for an answer</span><strong>{active}</strong></div>
              <div className="summaryCard"><span className="label">Interviews</span><strong>{all.filter((a) => a.status === "interview").length}</strong></div>
              <div className="summaryCard"><span className="label">Offers</span><strong>{all.filter((a) => a.status === "offer").length}</strong></div>
            </section>

            <div className="boardToolbar">
              <button type="button" onClick={() => setAdding(!adding)}>{adding ? "Close" : "+ Add application"}</button>
              <Link className="linkButton" href="/feed">Find opportunities →</Link>
            </div>

            {adding && (
              <section className="panel">
                <form className="appForm" onSubmit={add}>
                  <label>Position<input value={draft.title} required maxLength={500} placeholder="e.g. Summer research intern" onChange={(e) => setDraft({ ...draft, title: e.target.value })} /></label>
                  <label>Organization<input value={draft.organization} required maxLength={300} placeholder="e.g. KAIST" onChange={(e) => setDraft({ ...draft, organization: e.target.value })} /></label>
                  <label>Link (optional)<input type="url" value={draft.url} placeholder="https://…" onChange={(e) => setDraft({ ...draft, url: e.target.value })} /></label>
                  <label>Deadline<input type="date" value={draft.deadline} onChange={(e) => setDraft({ ...draft, deadline: e.target.value })} /></label>
                  <label>Status
                    <select value={draft.status} onChange={(e) => setDraft({ ...draft, status: e.target.value as ApplicationStatus })}>
                      {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
                    </select>
                  </label>
                  <button type="submit" disabled={busy}>Add</button>
                </form>
              </section>
            )}
            {error && <p className="error" role="alert">{error}</p>}

            <div className="board">
              {STATUSES.map((status) => {
                const column = all.filter((a) => a.status === status);
                return (
                  <section key={status} className={`boardColumn status-${status}${dragOver === status ? " dragOver" : ""}`} aria-label={STATUS_LABELS[status]}
                    onDragOver={(e) => { e.preventDefault(); setDragOver(status); }} onDragLeave={() => setDragOver(null)} onDrop={(e) => drop(e, status)}>
                    <div className="boardHead">
                      <span className="statusDot" />
                      <h2>{STATUS_LABELS[status]}</h2>
                      <b>{column.length}</b>
                    </div>
                    <p className="boardHint">{HINTS[status]}</p>
                    {column.map((app) => (
                      <article key={app.id} className="appCard" draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", app.id)}>
                        <div className="appCardTop">
                          <strong>{app.opportunity_id ? <Link href={`/opportunity/?id=${app.opportunity_id}`}>{app.title}</Link> : app.title}</strong>
                          {app.sample && <span className="sampleBadge">Sample</span>}
                        </div>
                        <span className="muted">{app.organization}</span>
                        <div className="appMeta">
                          {app.deadline && <span className="deadlineBadge">{deadlineLabel(app.deadline)}</span>}
                          {app.applied_on && <span className="muted">Applied {dayLabel(app.applied_on)}</span>}
                        </div>
                        {notesFor === app.id ? (
                          <div className="appNotes">
                            <textarea rows={3} value={notes} maxLength={5000} onChange={(e) => setNotes(e.target.value)} aria-label="Notes" />
                            <div className="rowActions">
                              <button type="button" className="linkButton" onClick={() => setNotesFor(null)}>Cancel</button>
                              <button type="button" className="linkButton" disabled={busy}
                                onClick={async () => { if (await patch(app.id, { notes })) setNotesFor(null); }}>Save notes</button>
                            </div>
                          </div>
                        ) : app.notes && <p className="appNoteText">{app.notes}</p>}
                        <div className="appActions">
                          <select aria-label={`Status of ${app.title}`} value={app.status} disabled={busy} onChange={(e) => patch(app.id, { status: e.target.value })}>
                            {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
                          </select>
                          <button type="button" className="linkButton" onClick={() => { setNotesFor(app.id); setNotes(app.notes ?? ""); }}>Notes</button>
                          {app.url && <a className="linkButton" href={app.url} target="_blank" rel="noreferrer">Link ↗</a>}
                          <button type="button" className="linkButton" disabled={busy}
                            onClick={() => { if (window.confirm(`Stop tracking "${app.title}"?`)) act(() => api(`/api/applications/${app.id}`, { method: "DELETE" })); }}>Remove</button>
                        </div>
                      </article>
                    ))}
                    {column.length === 0 && <p className="boardEmpty">Drop an application here</p>}
                  </section>
                );
              })}
            </div>
          </>
        )}
      </main>
    </>
  );
}
