// Types mirror backend/schemas.py; `api()` is the only place that talks to the backend.
// Development: http://localhost:8000 (frontend/.env.local). Production build in the Dockerfile sets it to ""
// because the backend serves the website itself, so API calls go to the same address.
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export type Profile = {
  id?: string; user_id?: string;
  degree_level: string | null; university: string | null; major: string | null; academic_year: string | null;
  nationality: string | null; gpa: number | null; gpa_scale: number | null;
  languages: Record<string, string>; skills: string[]; interests: string[];
  preferred_opportunity_types: string[]; preferred_locations: string[]; remote_preference: boolean | null;
  extra_data: Record<string, unknown>;
};

export type Opportunity = {
  id: string; title: string; organization: string; description: string; opportunity_type: string | null;
  source: string; source_url: string; sample: boolean; location: string | null; remote: boolean | null;
  deadline: string | null; published_at: string | null; discovered_at: string; funding_status: string | null;
  degree_requirements: string[] | null; major_requirements: string[] | null;
  nationality_restrictions: string[] | null; excluded_nationalities: string[] | null;
  minimum_gpa: number | null; gpa_scale: number | null; language_requirements: Record<string, string> | null;
  required_skills: string[] | null; preferred_skills: string[] | null; fields: string[] | null; keywords: string[] | null;
  active: boolean; saved: boolean;
};

export type EligibilityStatus = "eligible" | "ineligible" | "uncertain";

export type Recommendation = {
  opportunity: Opportunity;
  eligibility: { status: EligibilityStatus; passed: string[]; failed: string[]; unknown: string[] };
  match: {
    overall_score: number;
    components: { name: string; score: number; weight: number; explanation: string }[];
    matched_characteristics: string[];
    missing_preferred_characteristics: string[];
    explanation: string;
  };
};

export type Dashboard = {
  profile: { has_profile: boolean; percent: number; missing: string[]; missing_for_eligibility: string[] };
  counts: { eligible: number; uncertain: number; ineligible: number; saved: number; closing_soon: number };
  closing_soon_days: number;
  closing_soon: Recommendation[];
  top_matches: Recommendation[];
};

// --- ExamSprint study planner (backend/routers/planner.py) ---

export type Exam = {
  id: string; subject: string; course_id: string | null; exam_date: string; difficulty: number; importance: number; days_left: number;
  target_hours: number; planned_hours: number; done_hours: number; unscheduled_hours: number;
};

export type StudyTask = { id: string; exam_id: string; subject: string; day: string; hours: number; done: boolean; missed: boolean };

export type StudyPlan = {
  today: string;
  exams: Exam[];
  days: { day: string; total_hours: number; break_minutes: number; tasks: StudyTask[] }[];
  days_off: string[];
  progress: { done_hours: number; total_hours: number; percent: number };
  generated: boolean;
  outdated: boolean;
  daily_limit: number;
  break_minutes: number;
  recommendations: string[];
};

export type DayOff = { id: string; day: string; reason: string | null };
export type Availability = { weekday_hours: number[]; days_off: DayOff[]; daily_limit: number; break_minutes: number };

export type StudyStats = {
  today: string;
  streak_days: number;
  done_hours_total: number;
  done_hours_last_7_days: number;
  sessions_done: number;
  sessions_missed: number;
  daily: { day: string; planned_hours: number; done_hours: number }[];
  exams: { exam_id: string; subject: string; exam_date: string; days_left: number; target_hours: number;
    planned_hours: number; done_hours: number; readiness_percent: number }[];
};

// --- Courses, to-do, applications, calendar ---

export type Course = { id: string; name: string; code: string | null; instructor: string | null; exam_count: number; open_task_count: number };

export type TaskCategory = "assignment" | "meeting" | "errand" | "housework" | "personal" | "other";
export type TaskPriority = "low" | "normal" | "high";

export type Task = {
  id: string; title: string; category: TaskCategory; priority: TaskPriority;
  due_date: string | null; start_time: string | null; end_time: string | null;
  location: string | null; notes: string | null; course_id: string | null; course_name: string | null; done: boolean;
};

export type ApplicationStatus = "planning" | "applied" | "interview" | "offer" | "rejected";

export type Application = {
  id: string; opportunity_id: string | null; title: string; organization: string; url: string | null;
  status: ApplicationStatus; deadline: string | null; applied_on: string | null; notes: string | null;
  sample: boolean; updated_at: string;
};

export type CalendarKind = "exam" | "study" | "task" | "application" | "deadline" | "day_off";

export type CalendarItem = {
  id: string; kind: CalendarKind; category: string | null; title: string; subtitle: string | null;
  day: string; start_time: string | null; end_time: string | null; done: boolean; link: string;
};

/** An API failure that keeps the HTTP status, so pages can tell "no profile yet" (409) from other errors. */
export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export function token() {
  return typeof window === "undefined" ? null : localStorage.getItem("token");
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const auth = token();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (auth) headers.set("Authorization", `Bearer ${auth}`);

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...options, headers, cache: "no-store" });
  } catch {
    throw new ApiError(`Cannot reach the StudentHub server at ${API_URL}. Check that the backend is running.`, 0);
  }

  if (response.status === 401 && auth && !path.startsWith("/api/auth/")) {
    // The saved login expired or is no longer valid: clear it and send the user back to log in.
    localStorage.removeItem("token");
    // A full page load is intended here: api() is not a component, and it drops all in-memory state.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign("/login");
    throw new ApiError("Your session has expired. Please log in again.", 401);
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) detail = String(body.detail[0].msg).replace(/^Value error, /, "");
    } catch {}
    throw new ApiError(detail, response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

/** Download a file from the API (with the login token) and save it under `filename`. */
export async function apiDownload(path: string, filename: string) {
  const response = await fetch(`${API_URL}${path}`, { headers: { Authorization: `Bearer ${token() ?? ""}` }, cache: "no-store" });
  if (!response.ok) throw new ApiError(`Download failed (${response.status})`, response.status);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function errorMessage(error: unknown, fallback = "Something went wrong.") {
  return error instanceof Error ? error.message : fallback;
}

export function requireAuth(router: { replace: (path: string) => void }) {
  if (!token()) router.replace("/login");
}
