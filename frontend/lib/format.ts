/** Whole days from today until a YYYY-MM-DD date (negative when it has passed). */
export function daysUntil(isoDate: string): number {
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  return Math.round((new Date(`${isoDate}T00:00:00`).getTime() - start) / 86_400_000);
}

export function deadlineLabel(deadline: string | null): string {
  if (!deadline) return "Deadline not published";
  const days = daysUntil(deadline);
  if (days < 0) return `Closed ${deadline}`;
  if (days === 0) return "Closes today";
  if (days === 1) return "Closes tomorrow";
  if (days <= 30) return `Closes in ${days} days`;
  return `Deadline ${deadline}`;
}

export function isClosingSoon(deadline: string | null, withinDays = 14): boolean {
  return deadline !== null && daysUntil(deadline) >= 0 && daysUntil(deadline) <= withinDays;
}

/** Today's date on the student's computer as YYYY-MM-DD (the server may be in another time zone). */
export function localToday(): string {
  return isoDate(new Date());
}

/** A local date as YYYY-MM-DD (not toISOString, which converts to UTC and can shift the day). */
export function isoDate(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

/** "Mon 15 Dec" for a YYYY-MM-DD date. */
export function dayLabel(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
}

export function examCountdown(daysLeft: number): string {
  if (daysLeft < 0) return "Finished";
  if (daysLeft === 0) return "Exam today";
  if (daysLeft === 1) return "Tomorrow";
  return `In ${daysLeft} days`;
}
