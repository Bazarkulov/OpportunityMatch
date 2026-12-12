"use client";
import { CSSProperties, Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import Icon from "@/components/Icon";
import Nav from "@/components/Nav";
import TrackButton from "@/components/TrackButton";
import { api, ApiError, Application, errorMessage, Opportunity, Recommendation, requireAuth } from "@/lib/api";
import { deadlineLabel, isClosingSoon } from "@/lib/format";

const LONG_DESCRIPTION = 1400;

const VERDICT = {
  eligible: { title: "You can apply", text: "Every requirement this listing publishes matches your profile." },
  uncertain: { title: "Probably, but check", text: "Nothing rules you out, but some requirements are not published or your profile is missing them." },
  ineligible: { title: "Not eligible", text: "A published requirement does not match your profile." },
} as const;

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
  const [fullText, setFullText] = useState(false);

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

  const o = opportunity;
  const e = recommendation?.eligibility;
  const matched = new Set((recommendation?.match.matched_characteristics ?? []).map((x) => x.toLowerCase()));
  const blocks = tidyDescription(o.description);
  const long = o.description.length > LONG_DESCRIPTION;
  const shown = long && !fullText ? clip(blocks, LONG_DESCRIPTION) : blocks;
  const requirements = [
    { label: "Degree", icon: "cap", value: listText(o.degree_requirements) },
    { label: "Field of study", icon: "study", value: listText(o.major_requirements) },
    { label: "Nationality", icon: "globe", value: nationalityText(o) },
    { label: "Minimum GPA", icon: "star", value: o.minimum_gpa === null ? null : `${o.minimum_gpa} / ${o.gpa_scale ?? 4}` },
    { label: "Languages", icon: "meeting", value: o.language_requirements === null ? null
      : Object.entries(o.language_requirements).map(([lang, level]) => `${lang} (${level})`).join(", ") || "No requirement" },
  ];
  const skills = [
    { label: "Required skills", values: o.required_skills ?? [] },
    { label: "Nice to have", values: o.preferred_skills ?? [] },
  ].filter((group) => group.values.length);

  return <><Nav /><main className="page wide oppPage">
    <Link className="backLink" href="/feed/"><Icon name="arrowLeft" size={16} /> Back to Discover</Link>

    <section className="oppHero">
      <div className="orgTile" aria-hidden="true">{o.organization.trim()[0]?.toUpperCase() ?? "?"}</div>
      <div className="oppHeroBody">
        <div className="oppBadges">
          <span className="eyebrow">{o.opportunity_type || "Opportunity"}</span>
          {e && <span className={`status ${e.status}`}>{e.status === "ineligible" ? "not eligible" : e.status}</span>}
          {o.saved && <span className="savedBadge">Saved</span>}
          {o.sample && <span className="sampleBadge" title="Demonstration data, not a real listing">Sample listing</span>}
        </div>
        <h1>{o.title}</h1>
        <p className="oppOrg"><Icon name="building" size={16} /> {o.organization}</p>
        <div className="infoChips">
          <span><Icon name="errand" size={15} /> {o.location || "Location not published"}</span>
          <span><Icon name="globe" size={15} /> {o.remote === null ? "Remote: not stated" : o.remote ? "Remote" : "On-site"}</span>
          <span className={isClosingSoon(o.deadline) ? "soon" : ""}><Icon name="clock" size={15} /> {deadlineLabel(o.deadline)}</span>
          {o.funding_status && <span><Icon name="money" size={15} /> {o.funding_status}</span>}
        </div>
      </div>
      <div className="oppActions">
        <a className="button" href={o.source_url} target="_blank" rel="noreferrer">Apply on the original site <Icon name="external" size={15} /></a>
        <button className="secondary" disabled={busy} onClick={toggle}>{busy ? "Saving…" : o.saved ? "Saved ✓" : "Save for later"}</button>
        {applications && <TrackButton opportunityId={o.id} application={applications.find((a) => a.opportunity_id === o.id)} />}
        {saveError && <p className="error" role="alert">{saveError}</p>}
      </div>
    </section>

    {o.sample && <p className="sampleNote">Sample listing: demonstration data with a fictional organization. The link is a placeholder.</p>}

    <div className="oppLayout">
      <div className="oppMain">
        <section className="panel">
          <div className="panelHeader"><h2>What they ask for</h2><span className="muted">As published in the listing</span></div>
          <div className="reqGrid">
            {requirements.map((r) => (
              <div key={r.label} className={`reqTile${r.value === null ? " unknown" : ""}`}>
                <span className="reqLabel"><Icon name={r.icon} size={15} /> {r.label}</span>
                <strong>{r.value ?? "Not published"}</strong>
              </div>
            ))}
          </div>
          {skills.map((group) => (
            <div key={group.label} className="skillGroup">
              <h3>{group.label}</h3>
              <div className="skillChips">
                {group.values.map((s) => (
                  <span key={s} className={matched.has(s.toLowerCase()) ? "have" : ""}>
                    {matched.has(s.toLowerCase()) && <Icon name="check" size={13} />}{s}
                  </span>
                ))}
              </div>
            </div>
          ))}
          {skills.length > 0 && matched.size > 0 && <p className="muted legendNote"><span className="haveDot" /> Highlighted: in your profile</p>}
        </section>

        <section className="panel">
          <div className="panelHeader"><h2>About this opportunity</h2></div>
          <div className={`description${long && !fullText ? " clipped" : ""}`}>
            {shown.map((b, i) => b.kind === "h" ? <h3 key={i}>{b.text}</h3>
              : b.kind === "li" ? <p key={i} className="descItem">{b.text}</p>
              : <p key={i}>{b.text}</p>)}
          </div>
          {long && (
            <button type="button" className="secondary readMore" onClick={() => setFullText(!fullText)}>
              {fullText ? "Show less" : "Read the full description"}
            </button>
          )}
          <p className="sourceLine">
            Source: {o.source === "curated" ? "curated list" : o.source.replace(":", " · ")}
            {o.published_at && <> · published {new Date(o.published_at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}</>}
            {" · "}<a href={o.source_url} target="_blank" rel="noreferrer">original posting <Icon name="external" size={12} /></a>
          </p>
        </section>
      </div>

      <aside className="oppSide">
        {needsProfile && <div className="profileNudge">
          <h2>See how well this fits you</h2>
          <p>Create your profile to get a match score and an eligibility check for this opportunity.</p>
          <Link className="button" href="/profile">Set up profile</Link>
        </div>}

        {recommendation && e && <>
          <div className="matchTop">
            <div className="ring" style={{ "--p": Math.round(recommendation.match.overall_score) } as CSSProperties}
              role="img" aria-label={`${Math.round(recommendation.match.overall_score)}% profile match`}>
              <span><b>{Math.round(recommendation.match.overall_score)}%</b>match</span>
            </div>
            <p className="muted">{recommendation.match.explanation}</p>
          </div>

          <div className={`verdict ${e.status}`}>
            <strong>{VERDICT[e.status].title}</strong>
            <span>{VERDICT[e.status].text}</span>
            <ul>
              {e.failed.map((x) => <li key={x} className="failedLine">× {x}</li>)}
              {e.unknown.map((x) => <li key={x} className="unknownLine">? {x}</li>)}
              {e.passed.map((x) => <li key={x} className="check">✓ {x}</li>)}
            </ul>
          </div>

          <div className="scoreParts">
            <h3>Why it matches</h3>
            {recommendation.match.components.map((c) => <div className="component" key={c.name}>
              <div><span>{c.name.replaceAll("_", " ")}</span><b>{Math.round(c.score)}%</b></div>
              <div className="bar"><i style={{ width: `${c.score}%` }} /></div>
              <small>{c.explanation}</small>
            </div>)}
          </div>

          {recommendation.match.missing_preferred_characteristics.length > 0 && (
            <div className="missingBox">
              <h3>Not in your profile yet</h3>
              <div className="skillChips">{recommendation.match.missing_preferred_characteristics.map((x) => <span key={x}>{x}</span>)}</div>
              <Link className="linkButton" href="/profile">Update profile →</Link>
            </div>
          )}
        </>}
      </aside>
    </div>
  </main></>;
}

/** null = not published, [] = explicitly no restriction. */
function listText(values: string[] | null) {
  if (values === null) return null;
  return values.length ? values.join(", ") : "No restriction";
}

function nationalityText(o: Opportunity) {
  if (o.nationality_restrictions === null && o.excluded_nationalities === null) return null;
  const parts = [];
  if (o.nationality_restrictions?.length) parts.push(`Only: ${o.nationality_restrictions.join(", ")}`);
  if (o.excluded_nationalities?.length) parts.push(`Not open to: ${o.excluded_nationalities.join(", ")}`);
  return parts.join(" · ") || "No restriction";
}

type Block = { kind: "h" | "p" | "li"; text: string };

/** Job boards send text with hard line breaks inside sentences. Join those lines back together, and
 *  turn short title lines into headings and bullet lines into list items, so the text reads well. */
function tidyDescription(text: string): Block[] {
  const lines = text.split(/\r?\n/).map((l) => l.replace(/\s+/g, " ").trim());
  const blocks: Block[] = [];
  for (const line of lines) {
    if (!line) continue;
    const bullet = /^[•·*\-–]\s+/.test(line);
    const last = blocks[blocks.length - 1];
    if (!bullet && last && last.kind !== "h" && /^[a-z(,;]/.test(line) && !/[.!?:]$/.test(last.text)) {
      last.text = `${last.text} ${line}`;
    } else if (bullet) {
      blocks.push({ kind: "li", text: line.replace(/^[•·*\-–]\s+/, "") });
    } else {
      blocks.push({ kind: "p", text: line });
    }
  }
  // A short line without end punctuation, followed by more text, is a heading ("About the role").
  return blocks.map((b, i) => (b.kind === "p" && b.text.length <= 60 && !/[.!?,;]$/.test(b.text) && i < blocks.length - 1
    ? { ...b, kind: "h" } : b));
}

/** The first blocks up to about `limit` characters, for the collapsed view. */
function clip(blocks: Block[], limit: number): Block[] {
  const out: Block[] = [];
  let used = 0;
  for (const b of blocks) {
    if (used >= limit) break;
    out.push(used + b.text.length > limit ? { ...b, text: `${b.text.slice(0, limit - used).trimEnd()}…` } : b);
    used += b.text.length;
  }
  return out;
}
