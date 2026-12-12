"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import OpportunityCard from "@/components/OpportunityCard";
import { api, Dashboard, errorMessage, requireAuth, StudyPlan } from "@/lib/api";
import { dayLabel, deadlineLabel, examCountdown, localToday } from "@/lib/format";

export default function DashboardPage() {
  const router = useRouter();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState("");
  const [study, setStudy] = useState<StudyPlan | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Dashboard>("/api/dashboard").then(setData).catch((e) => setError(errorMessage(e, "Could not load your dashboard.")));
    // The study panel is optional: if it fails, the rest of the dashboard still shows.
    api<StudyPlan>(`/api/planner/plan?today=${localToday()}`).then(setStudy).catch(() => setStudy(null));
  }, [router]);

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Dashboard</span>
          <h1>Your student life at a glance.</h1>
          <p>Today&rsquo;s study sessions, what you qualify for, what closes soon, and what would make your matches more certain.</p>
        </div>

        {error && <div className="empty"><h2>Could not load your dashboard</h2><p>{error}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!data && !error && <p>Loading your dashboard…</p>}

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
              <Link className="summaryCard" href="/feed"><span className="label">Eligible</span><strong>{data.counts.eligible}</strong></Link>
              <Link className="summaryCard" href="/feed"><span className="label">Eligibility uncertain</span><strong>{data.counts.uncertain}</strong></Link>
              <div className="summaryCard"><span className="label">Closing in {data.closing_soon_days} days</span><strong>{data.counts.closing_soon}</strong></div>
              <Link className="summaryCard" href="/saved"><span className="label">Saved</span><strong>{data.counts.saved}</strong></Link>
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
        <Link className="linkButton" href="/planner">Open study planner →</Link>
      </div>
      {!nextExam ? (
        <p className="muted">No upcoming exams. Add your exam session in the study planner to get a day-by-day plan.</p>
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
            <p className="muted">{plan.days.length ? "No study sessions planned for today." : "Generate your plan in the study planner."}</p>
          )}
        </>
      )}
    </section>
  );
}
