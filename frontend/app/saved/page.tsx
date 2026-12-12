"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Nav from "@/components/Nav";
import TrackButton from "@/components/TrackButton";
import { api, Application, errorMessage, Opportunity, requireAuth } from "@/lib/api";
import { deadlineLabel, isClosingSoon } from "@/lib/format";

export default function Saved() {
  const router = useRouter();
  const [items, setItems] = useState<Opportunity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [applications, setApplications] = useState<Application[] | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Application[]>("/api/applications").then(setApplications).catch(() => setApplications([]));
    api<Opportunity[]>("/api/saved")
      .then(setItems)
      .catch((e) => setError(errorMessage(e, "Could not load your saved opportunities.")))
      .finally(() => setLoading(false));
  }, [router]);

  async function remove(id: string) {
    setError("");
    try {
      await api(`/api/saved/${id}`, { method: "DELETE" });
      setItems((current) => current.filter((x) => x.id !== id));
    } catch (e) {
      setError(errorMessage(e, "Could not remove this opportunity."));
    }
  }

  return <><Nav /><main className="page">
    <div className="pageTitle"><span className="eyebrow">Opportunities · Saved</span><h1>Saved opportunities.</h1><p>Your shortlist. When you start applying, track it to follow it on the Applications board.</p></div>
    {loading && <p>Loading your shortlist…</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {!loading && !error && !items.length && <div className="empty"><h2>Your shortlist is empty</h2><Link className="button" href="/feed">Explore recommendations</Link></div>}
    <section className="cards">{items.map((o) => <article className="card" key={o.id}>
      <span className="eyebrow">{o.opportunity_type || "Opportunity"}</span>
      {o.sample && <span className="sampleBadge">Sample listing</span>}
      <h2><Link href={`/opportunity/?id=${o.id}`}>{o.title}</Link></h2>
      <p className="organization">{o.organization}</p>
      <div className="meta"><span>{o.location || "Location not published"}</span><span className={isClosingSoon(o.deadline) ? "deadlineBadge" : ""}>{deadlineLabel(o.deadline)}</span></div>
      <div className="actions"><Link className="button secondary" href={`/opportunity/?id=${o.id}`}>View details</Link><button onClick={() => remove(o.id)}>Remove</button></div>
      {applications && <div className="trackRow"><TrackButton opportunityId={o.id} application={applications.find((a) => a.opportunity_id === o.id)} /></div>}
    </article>)}</section>
  </main></>;
}
