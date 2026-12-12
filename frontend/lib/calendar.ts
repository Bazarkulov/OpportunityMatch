import type { ApplicationStatus, CalendarItem, TaskCategory } from "@/lib/api";

/** One visual type per thing on the calendar: color (CSS variable), icon and label. */
export type ItemType = { key: string; label: string; icon: string; color: string };

export const TASK_TYPES: Record<TaskCategory, ItemType> = {
  assignment: { key: "assignment", label: "Assignment", icon: "assignment", color: "var(--c-assignment)" },
  meeting: { key: "meeting", label: "Meeting", icon: "meeting", color: "var(--c-meeting)" },
  errand: { key: "errand", label: "Errand / going out", icon: "errand", color: "var(--c-errand)" },
  housework: { key: "housework", label: "Housework", icon: "housework", color: "var(--c-housework)" },
  personal: { key: "personal", label: "Personal", icon: "personal", color: "var(--c-personal)" },
  other: { key: "other", label: "Other", icon: "other", color: "var(--c-other)" },
};

export const KIND_TYPES: Record<Exclude<CalendarItem["kind"], "task">, ItemType> = {
  exam: { key: "exam", label: "Exam", icon: "exam", color: "var(--c-exam)" },
  study: { key: "study", label: "Study session", icon: "study", color: "var(--c-study)" },
  application: { key: "application", label: "Application deadline", icon: "application", color: "var(--c-application)" },
  deadline: { key: "deadline", label: "Saved listing closes", icon: "deadline", color: "var(--c-application)" },
  day_off: { key: "day_off", label: "Day off", icon: "day_off", color: "var(--c-other)" },
};

export function itemType(item: CalendarItem): ItemType {
  return item.kind === "task" ? TASK_TYPES[(item.category as TaskCategory) ?? "other"] ?? TASK_TYPES.other : KIND_TYPES[item.kind];
}

/** Filter groups shown as chips above the calendar. */
export const FILTERS = [
  { key: "exam", label: "Exams", icon: "exam", color: "var(--c-exam)" },
  { key: "study", label: "Study", icon: "study", color: "var(--c-study)" },
  { key: "task", label: "To-do", icon: "assignment", color: "var(--c-assignment)" },
  { key: "application", label: "Applications", icon: "application", color: "var(--c-application)" },
  { key: "day_off", label: "Days off", icon: "day_off", color: "var(--c-other)" },
] as const;

export function filterKey(item: CalendarItem): string {
  return item.kind === "deadline" ? "application" : item.kind;
}

export const STATUS_LABELS: Record<ApplicationStatus, string> = {
  planning: "Planning", applied: "Applied", interview: "Interview", offer: "Offer", rejected: "Rejected",
};

/** "14:00" from "14:00:00". */
export function shortTime(value: string | null): string {
  return value ? value.slice(0, 5) : "";
}

export function timeRange(item: { start_time: string | null; end_time: string | null }): string {
  if (!item.start_time) return "";
  return item.end_time ? `${shortTime(item.start_time)}–${shortTime(item.end_time)}` : shortTime(item.start_time);
}

/** Minutes since midnight for "HH:MM(:SS)". */
export function minutes(value: string): number {
  const [h, m] = value.split(":").map(Number);
  return h * 60 + m;
}

export function addDays(date: Date, days: number): Date {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}

/** Monday of the week that contains `date`. */
export function startOfWeek(date: Date): Date {
  const start = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  return start;
}

export function parseDate(iso: string): Date {
  return new Date(`${iso}T00:00:00`);
}
