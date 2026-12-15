"use client";
import { CSSProperties, useEffect, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import HeroConstellation from "@/components/HeroConstellation";
import Icon from "@/components/Icon";
import Nav from "@/components/Nav";
import OpportunityCard from "@/components/OpportunityCard";
import { api, CalendarItem, Dashboard, errorMessage, requireAuth, StudyPlan } from "@/lib/api";
import { addDays, itemType, parseDate, timeRange } from "@/lib/calendar";
import { dayLabel, deadlineLabel, examCountdown, isoDate, localToday } from "@/lib/format";

export default function DashboardPage() {
  const router = useRouter();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");
  const [study, setStudy] = useState<StudyPlan | null>(null);
  const [upcoming, setUpcoming] = useState<CalendarItem[] | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Dashboard>("/api/dashboard").then(setData).catch((e) => setError(errorMessage(e, "Could not load your dashboard.")));
    // The study panel is optional: if it fails, the rest of the dashboard still shows.
    api<StudyPlan>(`/api/planner/plan?today=${localToday()}`).then(setStudy).catch(() => setStudy(null));
    const today = localToday();
    const weekEnd = isoDate(addDays(parseDate(today), 6));
    api<CalendarItem[]>(`/api/calendar?start=${today}&end=${weekEnd}`).then(setUpcoming).catch(() => setUpcoming(null));
  }, [router]);

  return (
    <>
      <Nav />
      <main className="page home">
        <HomeHero upcoming={upcoming} study={study} />

        {error && <div className="empty"><h2>Could not load your dashboard</h2><p>{error}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!data && !error && <p>Loading your dashboard…</p>}

        {upcoming && <ComingUp items={upcoming} />}
        {study && <StudyPanel plan={study} />}

        {data && !data.profile.has_profile && (
          <div className="empty">
            <h2>Start with your profile</h2>
            <p>Your degree, major, nationality, GPA and languages decide what you can apply for. It takes about two minutes.</p>
            <Link className="button" href="/profile">Create my profile</Link>
          </div>
        )}

        {data && data.profile.has_profile && (
          <>
            <section className="summaryRow" aria-label="Summary">
              <Link className="summaryCard" href="/feed"><span className="label">Eligible</span><strong><CountUp value={data.counts.eligible} /></strong></Link>
              <Link className="summaryCard" href="/feed"><span className="label">Eligibility uncertain</span><strong><CountUp value={data.counts.uncertain} /></strong></Link>
              <div className="summaryCard"><span className="label">Closing in {data.closing_soon_days} days</span><strong><CountUp value={data.counts.closing_soon} /></strong></div>
              <Link className="summaryCard" href="/saved"><span className="label">Saved</span><strong><CountUp value={data.counts.saved} /></strong></Link>
            </section>

            <section className="panel">
              <div className="panelHeader">
                <h2>Profile {data.profile.percent}% complete</h2>
                <Link className="linkButton" href="/profile">Edit profile</Link>
              </div>
              <div className="bar large"><i style={{ width: `${data.profile.percent}%` }} /></div>
              {data.profile.missing_for_eligibility.length > 0 ? (
                <p className="unknownLine">
                  Add <strong>{data.profile.missing_for_eligibility.join(", ")}</strong> to turn &ldquo;uncertain&rdquo; checks into clear answers.
                </p>
              ) : data.profile.missing.length > 0 ? (
                <p className="muted">Optional: add {data.profile.missing.join(", ")} to improve match scores.</p>
              ) : (
                <p className="check">Your profile is complete.</p>
              )}
            </section>

            <section className="panel">
              <div className="panelHeader">
                <h2>Closing soon</h2>
                <span className="muted">Deadlines in the next {data.closing_soon_days} days that you can apply for</span>
              </div>
              {data.closing_soon.length === 0 ? (
                <p className="muted">No deadlines in the next {data.closing_soon_days} days. Most job-board listings do not publish a deadline.</p>
              ) : (
                <ul className="deadlineList">
                  {data.closing_soon.map(({ opportunity, eligibility, match }) => (
                    <li key={opportunity.id}>
                      <span className="deadlineBadge">{deadlineLabel(opportunity.deadline)}</span>
                      <Link href={`/opportunity/?id=${opportunity.id}`} className="deadlineTitle">{opportunity.title}</Link>
                      <span className="muted">{opportunity.organization}</span>
                      <span className={`status ${eligibility.status}`}>{eligibility.status}</span>
                      <span className="muted">{Math.round(match.overall_score)}% match</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <div className="panelHeader">
              <h2>Top matches</h2>
              <Link className="linkButton" href="/feed">See all recommendations →</Link>
            </div>
            <section className="cards">
              {data.top_matches.map((item) => <OpportunityCard key={item.opportunity.id} item={item} />)}
            </section>
          </>
        )}
      </main>
    </>
  );
}

/** ExamSprint summary: next exam, today's sessions and overall progress. */
function StudyPanel({ plan }: { plan: StudyPlan }) {
  const nextExam = plan.exams.find((e) => e.days_left >= 0);
  const todayTasks = plan.days.find((d) => d.day === plan.today)?.tasks ?? [];
  return (
    <section className="panel">
      <div className="panelHeader">
        <h2>Study plan</h2>
        <Link className="linkButton" href="/planner">Open exam planner →</Link>
      </div>
      {!nextExam ? (
        <p className="muted">No upcoming exams. Add your exam session in the exam planner to get a day-by-day plan.</p>
      ) : (
        <>
          <p>
            Next exam: <strong>{nextExam.subject}</strong>, {dayLabel(nextExam.exam_date)}{" "}
            <span className="deadlineBadge">{examCountdown(nextExam.days_left)}</span>
          </p>
          {plan.days.length > 0 && (
            <>
              <div className="progressLine">
                <strong>{plan.progress.percent}% done</strong>
                <span className="muted">{plan.progress.done_hours} of {plan.progress.total_hours} hours</span>
              </div>
              <div className="bar large"><i style={{ width: `${plan.progress.percent}%` }} /></div>
            </>
          )}
          {todayTasks.length > 0 ? (
            <ul className="studyToday" aria-label="Today's study sessions">
              <li className="label">Today</li>
              {todayTasks.map((t) => <li key={t.id} className={t.done ? "done" : ""}>{t.subject} {t.hours}h</li>)}
            </ul>
          ) : (
            <p className="muted">{plan.days.length ? "No study sessions planned for today." : "Generate your plan in the exam planner."}</p>
          )}
        </>
      )}
    </section>
  );
}

/** The next 7 days from every module: exams, study, to-do tasks, deadlines. */
function ComingUp({ items }: { items: CalendarItem[] }) {
  const today = localToday();
  const tomorrow = isoDate(addDays(parseDate(today), 1));
  const shown = items.filter((i) => i.kind !== "day_off" && !(i.kind === "study" && i.day !== today));
  const days = [...new Set(shown.map((i) => i.day))];
  return (
    <section className="panel">
      <div className="panelHeader">
        <h2>Coming up this week</h2>
        <Link className="linkButton" href="/calendar">Open calendar →</Link>
      </div>
      {shown.length === 0 ? (
        <p className="muted">Nothing planned for the next 7 days. Add tasks in <Link href="/todo">To-do</Link> or exams in the <Link href="/planner/exams">Exam planner</Link>.</p>
      ) : (
        <div className="comingUp">
          {days.map((day) => (
            <div key={day} className="comingDay">
              <span className="comingDate">{day === today ? "Today" : day === tomorrow ? "Tomorrow" : dayLabel(day)}</span>
              <ul>
                {shown.filter((i) => i.day === day).map((item) => {
                  const type = itemType(item);
                  return (
                    <li key={item.id} className={item.done ? "done" : ""} style={{ "--c": type.color } as CSSProperties}>
                      <span className="itemIcon"><Icon name={type.icon} size={14} /></span>
                      <Link href={item.link}><strong>{item.title}</strong></Link>
                      <span className="muted">{[timeRange(item), item.subtitle].filter(Boolean).join(" · ")}</span>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

// --- Home hero -------------------------------------------------------------------------------------

const noSubscribe = () => () => {};

/** The visitor's local hour and date. Null while prerendering, so the static HTML never shows the build time. */
function useClientNow() {
  const hour = useSyncExternalStore(noSubscribe, () => new Date().getHours(), () => null);
  const today = useSyncExternalStore(noSubscribe, localToday, () => null);
  return { hour, today };
}

function greetingFor(hour: number | null): string {
  if (hour === null) return "Welcome back";
  if (hour < 5) return "Working late";
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function plural(n: number, word: string) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

/** Greeting, a one-line summary of today, quick actions and a ring with today's progress. */
function HomeHero({ upcoming, study }: { upcoming: CalendarItem[] | null; study: StudyPlan | null }) {
  const { hour, today } = useClientNow();
  const todays = (upcoming ?? []).filter((i) => i.day === today && i.kind !== "day_off");
  const done = todays.filter((i) => i.done).length;
  const sessions = todays.filter((i) => i.kind === "study").length;
  const tasks = todays.filter((i) => i.kind === "task").length;
  const nextExam = study?.exams.find((e) => e.days_left >= 0);

  const parts: string[] = [];
  if (sessions) parts.push(plural(sessions, "study session"));
  if (tasks) parts.push(plural(tasks, "task"));
  let summary = upcoming === null
    ? "Your study plan, tasks, deadlines and opportunities in one place."
    : parts.length ? `Today: ${parts.join(" and ")}.` : "Nothing planned for today, a good day to get ahead.";
  if (nextExam) summary += ` Next exam: ${nextExam.subject}, ${examCountdown(nextExam.days_left).toLowerCase()}.`;

  return (
    <section className="homeHero" aria-label="Today">
      <div className="heroAurora" aria-hidden="true"><span /><span /><span /></div>
      <HeroConstellation />
      <div className="heroText">
        <span className="eyebrow">{today ? `Home · ${new Date(`${today}T00:00:00`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}` : "Home"}</span>
        <h1><span className="heroGreeting">{greetingFor(hour)}</span>.</h1>
        <p>{summary}</p>
        <div className="heroActions">
          <Link className="button" href="/todo">+ Add a task</Link>
          <Link className="button secondary" href="/planner">Study plan</Link>
          <Link className="button secondary" href="/feed">Find opportunities</Link>
        </div>
      </div>
      {upcoming !== null && todays.length > 0 && <TodayRing done={done} total={todays.length} />}
    </section>
  );
}

const RING = 2 * Math.PI * 52;

/** One icon per module circles the ring: study, exams, tasks and applications. */
const ORBIT = [
  { icon: "study", color: "var(--c-study)" },
  { icon: "exam", color: "var(--c-exam)" },
  { icon: "assignment", color: "var(--c-assignment)" },
  { icon: "application", color: "var(--c-application)" },
];

/** A ring that draws itself to the share of today's items that are done. */
function TodayRing({ done, total }: { done: number; total: number }) {
  const offset = RING * (1 - done / total);
  return (
    <div className="todayRing" role="img" aria-label={`${done} of ${total} things done today`}>
      <div className="ringOrbit" aria-hidden="true">
        {ORBIT.map(({ icon, color }, i) => (
          <span key={icon} style={{ "--a": `${i * 90}deg`, "--c": color } as CSSProperties}>
            <Icon name={icon} size={15} />
          </span>
        ))}
      </div>
      <svg viewBox="0 0 120 120" width="148" height="148">
        <defs>
          <linearGradient id="ringGradient" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="var(--primary-bright)" />
            <stop offset="100%" stopColor="var(--accent)" />
          </linearGradient>
        </defs>
        <circle className="ringTrack" cx="60" cy="60" r="52" />
        <circle className="ringValue" cx="60" cy="60" r="52" strokeDasharray={RING}
                style={{ strokeDashoffset: offset, "--full": RING } as CSSProperties} />
      </svg>
      <div className="ringLabel"><strong>{done}/{total}</strong><span>done today</span></div>
    </div>
  );
}

/** Counts up from 0 to `value` when it first appears (skipped when the visitor prefers reduced motion). */
function CountUp({ value }: { value: number }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const start = performance.now();
    const duration = 900;
    let frame = requestAnimationFrame(function step(now) {
      const t = reduce ? 1 : Math.min(1, (now - start) / duration);
      setShown(Math.round(value * (1 - Math.pow(1 - t, 3))));
      if (t < 1) frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [value]);
  return <>{shown}</>;
}
