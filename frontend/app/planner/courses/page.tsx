"use client";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, Course, errorMessage, requireAuth } from "@/lib/api";

type Draft = { name: string; code: string; instructor: string };
const EMPTY: Draft = { name: "", code: "", instructor: "" };

/** Courses: just names (and optionally a code and instructor), used by exams and to-do tasks. */
export default function CoursesPage() {
  const router = useRouter();
  const [courses, setCourses] = useState<Course[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [editing, setEditing] = useState<string | null>(null);
  const [edit, setEdit] = useState<Draft>(EMPTY);

  useEffect(() => {
    requireAuth(router);
    api<Course[]>("/api/courses").then(setCourses).catch((e) => setLoadError(errorMessage(e, "Could not load your courses.")));
  }, [router]);

  async function act(action: () => Promise<unknown>) {
    setBusy(true); setError("");
    try {
      await action();
      setCourses(await api<Course[]>("/api/courses"));
      return true;
    } catch (e) {
      setError(errorMessage(e));
      return false;
    } finally {
      setBusy(false);
    }
  }

  const payload = (d: Draft) => JSON.stringify({ name: d.name, code: d.code || null, instructor: d.instructor || null });

  async function add(event: FormEvent) {
    event.preventDefault();
    if (await act(() => api("/api/courses", { method: "POST", body: payload(draft) }))) setDraft(EMPTY);
  }

  async function save(id: string) {
    if (await act(() => api(`/api/courses/${id}`, { method: "PUT", body: payload(edit) }))) setEditing(null);
  }

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Exam planner · Courses</span>
          <h1>Your courses this semester.</h1>
          <p>Add your courses once. You can then pick them when you add an exam or an assignment.</p>
        </div>

        {loadError && <div className="empty"><h2>Could not load your courses</h2><p>{loadError}</p><button onClick={() => window.location.reload()}>Try again</button></div>}

        <section className="panel">
          <div className="panelHeader"><h2>Add a course</h2></div>
          <form className="courseForm" onSubmit={add}>
            <label>Course name<input value={draft.name} required maxLength={120} placeholder="e.g. Software Engineering" onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></label>
            <label>Code (optional)<input value={draft.code} maxLength={30} placeholder="e.g. ISE4133" onChange={(e) => setDraft({ ...draft, code: e.target.value })} /></label>
            <label>Instructor (optional)<input value={draft.instructor} maxLength={120} placeholder="e.g. Prof. Kim" onChange={(e) => setDraft({ ...draft, instructor: e.target.value })} /></label>
            <button type="submit" disabled={busy}>Add course</button>
          </form>
          {error && <p className="error" role="alert">{error}</p>}
        </section>

        {courses && courses.length === 0 && <div className="empty"><h2>No courses yet</h2><p>Add the courses you take this semester above.</p></div>}

        <div className="courseGrid">
          {courses?.map((course) => editing === course.id ? (
            <article key={course.id} className="courseCard editing">
              <input aria-label="Course name" value={edit.name} maxLength={120} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
              <input aria-label="Code" value={edit.code} maxLength={30} placeholder="Code" onChange={(e) => setEdit({ ...edit, code: e.target.value })} />
              <input aria-label="Instructor" value={edit.instructor} maxLength={120} placeholder="Instructor" onChange={(e) => setEdit({ ...edit, instructor: e.target.value })} />
              <div className="rowActions">
                <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
                <button type="button" disabled={busy || !edit.name.trim()} onClick={() => save(course.id)}>Save</button>
              </div>
            </article>
          ) : (
            <article key={course.id} className="courseCard">
              {course.code && <span className="courseCode">{course.code}</span>}
              <h3>{course.name}</h3>
              <span className="muted">{course.instructor || "No instructor added"}</span>
              <div className="courseStats">
                <span><b>{course.exam_count}</b> {course.exam_count === 1 ? "exam" : "exams"}</span>
                <span><b>{course.open_task_count}</b> open {course.open_task_count === 1 ? "task" : "tasks"}</span>
              </div>
              <div className="rowActions">
                <button type="button" className="linkButton" onClick={() => { setEditing(course.id); setEdit({ name: course.name, code: course.code ?? "", instructor: course.instructor ?? "" }); }}>Edit</button>
                <button type="button" className="linkButton" disabled={busy}
                  onClick={() => { if (window.confirm(`Delete ${course.name}? Its exams and tasks are kept.`)) act(() => api(`/api/courses/${course.id}`, { method: "DELETE" })); }}>Delete</button>
              </div>
            </article>
          ))}
        </div>
      </main>
    </>
  );
}
