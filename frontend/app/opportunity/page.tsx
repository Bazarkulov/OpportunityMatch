"use client";
import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import Nav from "@/components/Nav";
import TrackButton from "@/components/TrackButton";
import { api, ApiError, Application, errorMessage, Opportunity, Recommendation, requireAuth } from "@/lib/api";
import { deadlineLabel } from "@/lib/format";

// The page lives at /opportunity/?id=<id> (a query string, not /opportunities/<id>) so the site can be
// exported as static files; useSearchParams needs a Suspense boundary in a static build.
export default function DetailPage() {
  return <Suspense fallback={<><Nav /><main className="page"><p>Loading opportunity…</p></main></>}><Detail /></Suspense>;
}

function Detail() {
  const id = useSearchParams().get("id") ?? "";
  const router = useRouter();
  const [opportunity, setOpportunity] = useState<Opportunity | null>(null);
  const [recommendation, setRecommendation] = useState<Recommendation | null>(null);
  const [needsProfile, setNeedsProfile] = useState(false);
  const [error, setError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [busy, setBusy] = useState(false);
  const [applications, setApplications] = useState<Application[] | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Application[]>("/api/applications").then(setApplications).catch(() => setApplications([]));
    api<Opportunity>(`/api/opportunities/${id}`).then(setOpportunity).catch((e) => setError(errorMessage(e)));
    // The match is optional: without a profile the listing is still shown.
    api<Recommendation>(`/api/recommendations/${id}`)
      .then(setRecommendation)
      .catch((e) => { if (e instanceof ApiError && e.status === 409) setNeedsProfile(true); });
  }, [id, router]);

  async function toggle() {
    if (!opportunity) return;
    setBusy(true); setSaveError("");
    try {
      await api(`/api/saved/${id}`, { method: opportunity.saved ? "DELETE" : "POST" });
      setOpportunity({ ...opportunity, saved: !opportunity.saved });
    } catch (e) {
      setSaveError(errorMessage(e, "Could not update saved status."));
    } finally {
      setBusy(false);
    }
  }

  if (error) return <><Nav /><main className="page"><p className="error">{error}</p></main></>;
  if (!opportunity) return <><Nav /><main className="page"><p>Loading opportunity…</p></main></>;
  const e = recommendation?.eligibility;

  return <><Nav /><main className="page detail">
    <section className="detailMain">
      <span className="eyebrow">{opportunity.opportunity_type || "Opportunity"}</span>
      <h1>{opportunity.title}</h1>
      <p className="organization">{opportunity.organization}</p>
      <div className="meta">
        <span>{opportunity.location || "Location unknown"}</span>
        <span>{opportunity.remote === null ? "Remote status unknown" : opportunity.remote ? "Remote" : "On-site / unspecified"}</span>
        <span>{deadlineLabel(opportunity.deadline)}</span>
        {opportunity.funding_status && <span>{opportunity.funding_status}</span>}
      </div>
      {opportunity.sample && <p className="sampleNote">Sample listing: demonstration data with a fictional organization. The link below is a placeholder.</p>}
      <div className="actions">
        <a className="button" href={opportunity.source_url} target="_blank" rel="noreferrer">View original & apply ↗</a>
        <button className="secondary" disabled={busy} onClick={toggle}>{busy ? "Saving…" : opportunity.saved ? "Saved ✓" : "Save opportunity"}</button>
        {applications && <TrackButton opportunityId={opportunity.id} application={applications.find((a) => a.opportunity_id === opportunity.id)} />}
      </div>
      {saveError && <p className="error" role="alert">{saveError}</p>}
      <hr />
      <h2>Description</h2>
      <div className="description">{opportunity.description}</div>
      <h2>Published requirements</h2>
      <dl className="requirements">
        <dt>Degrees</dt><dd>{listText(opportunity.degree_requirements)}</dd>
        <dt>Fields</dt><dd>{listText(opportunity.major_requirements)}</dd>
        <dt>Nationality</dt><dd>{nationalityText(opportunity)}</dd>
        <dt>GPA</dt><dd>{opportunity.minimum_gpa === null ? "Not published" : `${opportunity.minimum_gpa} / ${opportunity.gpa_scale ?? 4}`}</dd>
        <dt>Languages</dt><dd>{opportunity.language_requirements === null ? "Not published" : Object.entries(opportunity.language_requirements).map((x) => x.join(": ")).join(", ") || "No requirement"}</dd>
      </dl>
    </section>
    <aside>
      {needsProfile && <div className="empty">
        <h2>See how well this fits you</h2>
        <p>Create your matching profile to get a match score and an eligibility check for this opportunity.</p>
        <Link className="button" href="/profile">Set up profile</Link>
      </div>}
      {recommendation && <>
        <div className="matchHero"><strong>{Math.round(recommendation.match.overall_score)}%</strong><span>profile match</span></div>
        <h3>Why it matches</h3>
        {recommendation.match.components.map((c) => <div className="component" key={c.name}>
          <div><span>{c.name.replaceAll("_", " ")}</span><b>{Math.round(c.score)}</b></div>
          <div className="bar"><i style={{ width: `${c.score}%` }} /></div>
          <small>{c.explanation}</small>
        </div>)}
        <h3>Eligibility: <span className={`status ${e?.status}`}>{e?.status}</span></h3>
        {e?.passed.map((x) => <p className="check" key={x}>✓ {x}</p>)}
        {e?.failed.map((x) => <p className="failedLine" key={x}>× {x}</p>)}
        {e?.unknown.map((x) => <p className="unknownLine" key={x}>? {x}</p>)}
      </>}
    </aside>
  </main></>;
}

/** null = not published, [] = explicitly no restriction. */
function listText(values: string[] | null) {
  if (values === null) return "Not published";
  return values.length ? values.join(", ") : "No restriction";
}

function nationalityText(o: Opportunity) {
  if (o.nationality_restrictions === null && o.excluded_nationalities === null) return "Not published";
  const parts = [];
  if (o.nationality_restrictions?.length) parts.push(`Only: ${o.nationality_restrictions.join(", ")}`);
  if (o.excluded_nationalities?.length) parts.push(`Not open to: ${o.excluded_nationalities.join(", ")}`);
  return parts.join(" · ") || "No restriction";
}
