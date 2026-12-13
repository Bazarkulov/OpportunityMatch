"use client";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Nav from "@/components/Nav";
import Icon from "@/components/Icon";
import TrackButton from "@/components/TrackButton";
import { MiniRing, OpportunityChips, orgInitial, STATUS_TEXT } from "@/components/OpportunityCard";
import { api, Application, errorMessage, Opportunity, Recommendation, requireAuth } from "@/lib/api";
import { daysUntil } from "@/lib/format";

type Sort = "deadline" | "match" | "recent";
type Show = "all" | "untracked" | "tracked";
type Urgency = "week" | "month" | "later" | "none" | "closed";

const GROUPS: { key: Urgency; title: string; hint: string }[] = [
  { key: "week", title: "Closing this week", hint: "Apply first" },
  { key: "month", title: "Closing this month", hint: "Plan these next" },
  { key: "later", title: "Later", hint: "More than a month away" },
  { key: "none", title: "No deadline published", hint: "Check the listing for dates" },
  { key: "closed", title: "Closed", hint: "The deadline has passed" },
];

function urgency(deadline: string | null): Urgency {
  if (!deadline) return "none";
  const days = daysUntil(deadline);
  if (days < 0) return "closed";
  if (days <= 7) return "week";
  if (days <= 30) return "month";
  return "later";
}

type Row = { opportunity: Opportunity; rec?: Recommendation; app?: Application; order: number };

export default function Saved() {
  const router = useRouter();
  const [items, setItems] = useState<Opportunity[]>([]);
  const [recs, setRecs] = useState<Map<string, Recommendation>>(new Map());
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sort, setSort] = useState<Sort>("deadline");
  const [show, setShow] = useState<Show>("all");
  const [removed, setRemoved] = useState<{ opportunity: Opportunity; index: number } | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Application[]>("/api/applications").then(setApplications).catch(() => setApplications([]));
    // Match scores are a bonus: without a profile the shortlist still loads.
    api<Recommendation[]>("/api/recommendations?include_ineligible=true&limit=500")
      .then((list) => setRecs(new Map(list.map((r) => [r.opportunity.id, r]))))
      .catch(() => undefined);
    api<Opportunity[]>("/api/saved")
      .then(setItems)
      .catch((e) => setError(errorMessage(e, "Could not load your saved opportunities.")))
      .finally(() => setLoading(false));
  }, [router]);

  const rows: Row[] = useMemo(() => items.map((opportunity, order) => ({
    opportunity, order,
    rec: recs.get(opportunity.id),
    app: applications?.find((a) => a.opportunity_id === opportunity.id),
  })), [items, recs, applications]);

  const visibleRows = useMemo(() => {
    const shown = rows.filter((r) => show === "all" || (show === "tracked" ? r.app : !r.app));
    const byDeadline = (a: Row, b: Row) => (a.opportunity.deadline ?? "9999").localeCompare(b.opportunity.deadline ?? "9999");
    const byMatch = (a: Row, b: Row) => (b.rec?.match.overall_score ?? -1) - (a.rec?.match.overall_score ?? -1);
    return [...shown].sort(sort === "deadline" ? byDeadline : sort === "match" ? byMatch : (a, b) => a.order - b.order);
  }, [rows, show, sort]);

  const counts = {
    saved: rows.length,
    week: rows.filter((r) => urgency(r.opportunity.deadline) === "week").length,
    eligible: rows.filter((r) => r.rec?.eligibility.status === "eligible").length,
    tracked: rows.filter((r) => r.app).length,
  };

  async function remove(opportunity: Opportunity) {
    setError("");
    try {
      await api(`/api/saved/${opportunity.id}`, { method: "DELETE" });
      setRemoved({ opportunity, index: items.findIndex((x) => x.id === opportunity.id) });
      setItems((current) => current.filter((x) => x.id !== opportunity.id));
    } catch (e) {
      setError(errorMessage(e, "Could not remove this opportunity."));
    }
  }

  async function undo() {
    if (!removed) return;
    try {
      await api(`/api/saved/${removed.opportunity.id}`, { method: "POST" });
      setItems((current) => [...current.slice(0, removed.index), removed.opportunity, ...current.slice(removed.index)]);
      setRemoved(null);
    } catch (e) {
      setError(errorMessage(e, "Could not restore this opportunity."));
    }
  }

  function trackedNow(app: Application) {
    setApplications((current) => [...(current ?? []), app]);
  }

  const groups = sort === "deadline"
    ? GROUPS.map((g) => ({ ...g, rows: visibleRows.filter((r) => urgency(r.opportunity.deadline) === g.key) })).filter((g) => g.rows.length)
    : [{ key: "all", title: "", hint: "", rows: visibleRows }];

  return <><Nav /><main className="page savedPage">
    <div className="pageTitle"><span className="eyebrow">Opportunities · Saved</span><h1>Your shortlist.</h1><p>Everything you bookmarked, ordered by what closes first. Track a listing once you start applying to follow it on the Applications board.</p></div>
    {loading && <p>Loading your shortlist…</p>}
    {error && <p className="error" role="alert">{error}</p>}

    {removed && <div className="undoBar" role="status">
      <span>Removed <b>{removed.opportunity.title}</b> from your shortlist.</span>
      <button type="button" className="secondary" onClick={undo}>Undo</button>
      <button type="button" className="iconRemove" aria-label="Dismiss" onClick={() => setRemoved(null)}><Icon name="close" size={16} /></button>
    </div>}

    {!loading && !error && !items.length && <div className="empty savedEmpty">
      <span className="emptyIcon"><Icon name="bookmark" size={28} /></span>
      <h2>Nothing saved yet</h2>
      <p>Tap the bookmark on any opportunity in Discover to keep it here, sorted by deadline.</p>
      <Link className="button" href="/feed">Discover opportunities</Link>
    </div>}

    {items.length > 0 && <>
      <section className="savedStats" aria-label="Summary">
        <div><b>{counts.saved}</b><span>Saved</span></div>
        <div className={counts.week ? "hot" : ""}><b>{counts.week}</b><span>Closing this week</span></div>
        <div><b>{counts.eligible}</b><span>Eligible</span></div>
        <div><b>{counts.tracked}</b><span>Being tracked</span></div>
      </section>

      <div className="savedToolbar">
        <div className="statusTabs" role="tablist" aria-label="Show">
          {([["all", "All", counts.saved], ["untracked", "Not tracked yet", counts.saved - counts.tracked], ["tracked", "Tracked", counts.tracked]] as const).map(([key, label, n]) => (
            <button key={key} type="button" role="tab" aria-selected={show === key} className={`statusTab${show === key ? " active" : ""}`} onClick={() => setShow(key)}>{label}<b>{n}</b></button>
          ))}
        </div>
        <label className="sortSelect"><span>Sort by</span>
          <select value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
            <option value="deadline">Deadline (soonest)</option>
            <option value="match">Best match</option>
            <option value="recent">Recently saved</option>
          </select>
        </label>
      </div>

      {!visibleRows.length && <div className="empty filterEmpty"><h2>Nothing here</h2><p>{show === "tracked" ? "You are not tracking any saved listing yet." : "Every saved listing is already being tracked."}</p><button className="secondary" onClick={() => setShow("all")}>Show all</button></div>}

      {groups.map((group) => <section className="savedGroup" key={group.key}>
        {group.title && <div className={`savedGroupHead ${group.key}`}><h2>{group.title}</h2><span>{group.hint} · {group.rows.length}</span></div>}
        <ul className="savedList">
          {group.rows.map((row) => <SavedItem key={row.opportunity.id} row={row} onRemove={() => remove(row.opportunity)} onTracked={trackedNow} />)}
        </ul>
      </section>)}
    </>}
  </main></>;
}

function SavedItem({ row, onRemove, onTracked }: { row: Row; onRemove: () => void; onTracked: (app: Application) => void }) {
  const { opportunity: o, rec, app } = row;
  const level = urgency(o.deadline);
  const date = o.deadline ? new Date(`${o.deadline}T00:00:00`) : null;
  const days = o.deadline ? daysUntil(o.deadline) : null;
  const href = `/opportunity/?id=${o.id}`;
  const matched = rec?.match.matched_characteristics ?? [];

  return <li className={`savedItem ${level}`}>
    <div className="dateTile" aria-label={date ? `Deadline ${o.deadline}` : "No deadline published"}>
      {date ? <>
        <span className="month">{date.toLocaleDateString("en-GB", { month: "short" })}</span>
        <b>{date.getDate()}</b>
        <span className="left">{days! < 0 ? "closed" : days === 0 ? "today" : `${days}d left`}</span>
      </> : <><span className="month">No</span><b>—</b><span className="left">deadline</span></>}
    </div>

    <div className="savedMain">
      <div className="savedKind">
        <span className="orgTile tiny" aria-hidden="true">{orgInitial(o.organization)}</span>
        <span className="typeTag">{o.opportunity_type || "Opportunity"}</span>
        {rec && <span className={`statusPill ${rec.eligibility.status}`}><i />{STATUS_TEXT[rec.eligibility.status]}</span>}
        {o.sample && <span className="sampleBadge" title="Demonstration data, not a real listing">Sample</span>}
      </div>
      <h3><Link href={href}>{o.title}</Link></h3>
      <p className="organization">{o.organization}</p>
      <OpportunityChips opportunity={o} deadline={false} />
      {matched.length > 0 && <div className="skillChips mini">
        {matched.slice(0, 4).map((value) => <span className="have" key={value}>{value}</span>)}
        {matched.length > 4 && <span>+{matched.length - 4}</span>}
      </div>}
    </div>

    <div className="savedSide">
      {rec && <MiniRing score={Math.round(rec.match.overall_score)} />}
      <div className="savedActions">
        <TrackButton opportunityId={o.id} application={app} onTracked={onTracked} />
        <Link className="button secondary" href={href}>Details</Link>
        <button type="button" className="iconRemove" onClick={onRemove} aria-label={`Remove ${o.title} from saved`} title="Remove from saved"><Icon name="trash" size={16} /></button>
      </div>
    </div>
  </li>;
}
