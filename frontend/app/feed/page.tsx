"use client";
import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Icon from "@/components/Icon";
import Nav from "@/components/Nav";
import OpportunityCard from "@/components/OpportunityCard";
import { api, ApiError, errorMessage, Recommendation, requireAuth } from "@/lib/api";
import { daysUntil } from "@/lib/format";

type SortOrder = "relevance" | "newest" | "deadline";
type Status = "" | "eligible" | "uncertain" | "saved" | "ineligible";
type Deadline = "" | "7" | "30" | "none";

const PAGE_SIZE = 30;
const STATUS_TABS: { value: Status; label: string }[] = [
  { value: "", label: "All" },
  { value: "eligible", label: "Eligible" },
  { value: "uncertain", label: "Uncertain" },
  { value: "saved", label: "Saved" },
  { value: "ineligible", label: "Not eligible" },
];
const DEADLINES: { value: Deadline; label: string }[] = [
  { value: "", label: "Any time" },
  { value: "7", label: "Within 7 days" },
  { value: "30", label: "Within 30 days" },
  { value: "none", label: "No deadline published" },
];
const SORTS: { value: SortOrder; label: string }[] = [
  { value: "relevance", label: "Best match" },
  { value: "deadline", label: "Closing soon" },
  { value: "newest", label: "Newest" },
];

const lower = (value: string) => value.trim().toLocaleLowerCase();

/** The most common values, for suggestions. */
function topValues(values: string[], limit: number) {
  const counts = new Map<string, number>();
  for (const v of values) counts.set(v, (counts.get(v) ?? 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, limit).map(([v]) => v);
}

export default function Feed() {
  const router = useRouter();
  const [items, setItems] = useState<Recommendation[]>([]);
  const [error, setError] = useState("");
  const [needsProfile, setNeedsProfile] = useState(false);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [skill, setSkill] = useState("");
  const [location, setLocation] = useState("");
  const [type, setType] = useState("");
  const [deadline, setDeadline] = useState<Deadline>("");
  const [status, setStatus] = useState<Status>("");
  const [sort, setSort] = useState<SortOrder>("relevance");
  const [panelOpen, setPanelOpen] = useState(false);

  useEffect(() => {
    requireAuth(router);
    // Ineligible listings are loaded too, so the user can see why they are not shown by default.
    api<Recommendation[]>("/api/recommendations?include_ineligible=true&limit=500")
      .then(setItems)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 409) setNeedsProfile(true);
        else setError(errorMessage(err, "Could not load recommendations."));
      })
      .finally(() => setLoading(false));
  }, [router]);

  const statusCounts = useMemo(() => {
    const count = (test: (r: Recommendation) => boolean) => items.filter(test).length;
    return {
      "": count((r) => r.eligibility.status !== "ineligible"),
      eligible: count((r) => r.eligibility.status === "eligible"),
      uncertain: count((r) => r.eligibility.status === "uncertain"),
      saved: count((r) => r.opportunity.saved),
      ineligible: count((r) => r.eligibility.status === "ineligible"),
    } satisfies Record<Status, number>;
  }, [items]);

  // Listings in the chosen status tab; the other filters narrow this down.
  const pool = useMemo(() => items.filter(({ opportunity, eligibility }) => {
    if (status === "saved") return opportunity.saved;
    if (status === "") return eligibility.status !== "ineligible";
    return eligibility.status === status;
  }), [items, status]);

  const skillOptions = useMemo(() => topValues(items.flatMap(({ opportunity: o }) => [...(o.required_skills ?? []), ...(o.preferred_skills ?? [])]), 40), [items]);
  const locationOptions = useMemo(() => topValues(items.map(({ opportunity: o }) => o.location ?? "").filter(Boolean), 40), [items]);

  const matches = useMemo(() => {
    const s = lower(search), k = lower(skill), l = lower(location);
    return (r: Recommendation, ignoreType = false) => {
      const o = r.opportunity;
      const skills = [...(o.required_skills ?? []), ...(o.preferred_skills ?? []), ...(o.keywords ?? [])].map(lower);
      const days = o.deadline ? daysUntil(o.deadline) : null;
      const where = lower(o.location ?? "");
      return (!s || lower(`${o.title} ${o.organization}`).includes(s))
        && (!k || skills.some((v) => v.includes(k)))
        && (!l || where.includes(l) || (l === "remote" && o.remote === true))
        && (ignoreType || !type || o.opportunity_type === type)
        && (!deadline || (deadline === "none" ? days === null : days !== null && days >= 0 && days <= Number(deadline)));
    };
  }, [search, skill, location, type, deadline]);

  // Type chips count what each type would show with the other filters applied.
  const typeCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const r of pool) {
      const t = r.opportunity.opportunity_type;
      if (t && matches(r, true)) counts.set(t, (counts.get(t) ?? 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [pool, matches]);

  const filteredItems = useMemo(() => pool.filter((r) => matches(r)).sort((a, b) => {
    if (sort === "newest") {
      return new Date(b.opportunity.published_at ?? b.opportunity.discovered_at).getTime()
        - new Date(a.opportunity.published_at ?? a.opportunity.discovered_at).getTime();
    }
    if (sort === "deadline") {
      const da = a.opportunity.deadline ? daysUntil(a.opportunity.deadline) : Number.MAX_SAFE_INTEGER;
      const db = b.opportunity.deadline ? daysUntil(b.opportunity.deadline) : Number.MAX_SAFE_INTEGER;
      return da - db;
    }
    return b.match.overall_score - a.match.overall_score;
  }), [pool, matches, sort]);

  // Paging restarts at the first page whenever the filters or the sort order change.
  const filterKey = [search, skill, location, type, deadline, status, sort].join("|");
  const [paging, setPaging] = useState({ key: filterKey, visible: PAGE_SIZE });
  const visible = paging.key === filterKey ? paging.visible : PAGE_SIZE;

  const activeFilters = [
    search && { label: `“${search}”`, clear: () => setSearch("") },
    type && { label: type, clear: () => setType("") },
    skill && { label: `Skill: ${skill}`, clear: () => setSkill("") },
    location && { label: `Location: ${location}`, clear: () => setLocation("") },
    deadline && { label: DEADLINES.find((d) => d.value === deadline)!.label, clear: () => setDeadline("") },
  ].filter(Boolean) as { label: string; clear: () => void }[];
  const panelCount = [skill, location, deadline].filter(Boolean).length;

  function updateSaved(id: string, saved: boolean) {
    setItems((current) => current.map((item) =>
      item.opportunity.id === id ? { ...item, opportunity: { ...item.opportunity, saved } } : item,
    ));
  }

  function clearFilters() {
    setSearch(""); setSkill(""); setLocation(""); setType(""); setDeadline(""); setStatus(""); setSort("relevance");
  }

  return (
    <>
      <Nav />
      <main className="page">
        <div className="pageTitle">
          <span className="eyebrow">Personalized discovery</span>
          <h1>Opportunities worth your attention.</h1>
          <p>Ranked from public job boards and curated scholarships. Uncertain eligibility is shown, not hidden.</p>
        </div>

        {!loading && !error && items.length > 0 && (
          <section className="discover" aria-label="Filter and sort opportunities">
            <div className="searchRow">
              <div className="searchBox">
                <Icon name="search" size={18} />
                <input type="search" aria-label="Search by title or organization" value={search} placeholder="Search by title or organization"
                  onChange={(e) => setSearch(e.target.value)} />
              </div>
              <button type="button" className={`filterToggle${panelOpen || panelCount ? " on" : ""}`} aria-expanded={panelOpen}
                aria-controls="filter-panel" onClick={() => setPanelOpen(!panelOpen)}>
                <Icon name="filter" size={18} /> Filters {panelCount > 0 && <b>{panelCount}</b>}
              </button>
              <label className="sortSelect">
                <span>Sort</span>
                <select value={sort} onChange={(e) => setSort(e.target.value as SortOrder)}>
                  {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                </select>
              </label>
            </div>

            <div className="statusTabs" role="group" aria-label="Eligibility">
              {STATUS_TABS.map((t) => (
                <button key={t.value} type="button" className={`statusTab ${t.value || "all"}${status === t.value ? " active" : ""}`}
                  aria-pressed={status === t.value} onClick={() => setStatus(t.value)}>
                  {t.value && <i aria-hidden="true" />}{t.label} <b>{statusCounts[t.value]}</b>
                </button>
              ))}
            </div>

            {typeCounts.length > 0 && (
              <div className="typeChips" role="group" aria-label="Opportunity type">
                <button type="button" className={`choice${!type ? " on" : ""}`} aria-pressed={!type} onClick={() => setType("")}>All types</button>
                {typeCounts.map(([t, n]) => (
                  <button key={t} type="button" className={`choice${type === t ? " on" : ""}`} aria-pressed={type === t}
                    onClick={() => setType(type === t ? "" : t)}>{t} <span className="chipCount">{n}</span></button>
                ))}
              </div>
            )}

            {panelOpen && (
              <div className="filterPanel" id="filter-panel">
                <label>Skill
                  <input list="skill-options" value={skill} placeholder="e.g. Python" onChange={(e) => setSkill(e.target.value)} />
                  <datalist id="skill-options">{skillOptions.map((x) => <option key={x} value={x} />)}</datalist>
                </label>
                <div className="field">
                  <span className="fieldLabel">Location</span>
                  <div className="locationInput">
                    <input list="location-options" aria-label="Location" value={location} placeholder="City or country" onChange={(e) => setLocation(e.target.value)} />
                    <button type="button" className={`choice${lower(location) === "remote" ? " on" : ""}`}
                      onClick={() => setLocation(lower(location) === "remote" ? "" : "Remote")}><Icon name="globe" size={14} /> Remote</button>
                  </div>
                  <datalist id="location-options">{locationOptions.map((x) => <option key={x} value={x} />)}</datalist>
                </div>
                <div className="field wide">
                  <span className="fieldLabel">Deadline</span>
                  <div className="choices" role="group" aria-label="Deadline">
                    {DEADLINES.map((d) => (
                      <button key={d.value} type="button" className={`choice${deadline === d.value ? " on" : ""}`} aria-pressed={deadline === d.value}
                        onClick={() => setDeadline(d.value)}>{d.label}</button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            <div className="resultLine">
              <span><b>{filteredItems.length}</b> {filteredItems.length === 1 ? "opportunity" : "opportunities"}</span>
              {activeFilters.map((f) => (
                <button key={f.label} type="button" className="activePill" onClick={f.clear} aria-label={`Remove filter ${f.label}`}>
                  {f.label} <Icon name="close" size={12} />
                </button>
              ))}
              {(activeFilters.length > 0 || status || sort !== "relevance") && (
                <button className="linkButton" type="button" onClick={clearFilters}>Clear all</button>
              )}
            </div>

            {statusCounts.ineligible > 0 && status === "" && (
              <p className="hiddenNote">
                {statusCounts.ineligible} more {statusCounts.ineligible === 1 ? "listing is" : "listings are"} hidden because a published
                requirement does not match your profile.{" "}
                <button className="linkButton" type="button" onClick={() => setStatus("ineligible")}>Show them and why</button>
              </p>
            )}
          </section>
        )}

        {loading && <p>Building your feed…</p>}
        {needsProfile && <div className="empty"><h2>Complete your matching profile</h2><p>Recommendations are ranked against your profile, so create one first.</p><button onClick={() => router.push("/profile")}>Set up profile</button></div>}
        {error && <div className="empty"><h2>Could not load recommendations</h2><p>{error}</p><button onClick={() => window.location.reload()}>Try again</button></div>}
        {!loading && !error && !needsProfile && items.length === 0 && <div className="empty"><h2>No current matches yet</h2><p>Refresh the opportunity collection, or broaden your profile preferences.</p></div>}
        {!loading && !error && items.length > 0 && filteredItems.length === 0 && <div className="empty filterEmpty"><h2>No opportunities match these filters</h2><p>Try removing a filter to see more recommendations.</p><button className="secondary" onClick={clearFilters}>Clear filters</button></div>}
        <section className="cards">
          {filteredItems.slice(0, visible).map((item) => <OpportunityCard key={item.opportunity.id} item={item} onSavedChange={(saved) => updateSaved(item.opportunity.id, saved)} />)}
        </section>
        {filteredItems.length > visible && (
          <div className="showMore">
            <button className="secondary" onClick={() => setPaging({ key: filterKey, visible: visible + PAGE_SIZE })}>
              Show more ({filteredItems.length - visible} left)
            </button>
          </div>
        )}
      </main>
    </>
  );
}
