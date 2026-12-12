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
