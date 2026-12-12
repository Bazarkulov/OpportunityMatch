"use client";
import { useState } from "react";
import Link from "next/link";
import { api, Application, errorMessage } from "@/lib/api";
import { STATUS_LABELS } from "@/lib/calendar";

/** "Track application" for a listing, or its current status in the application tracker. */
export default function TrackButton({ opportunityId, application, onTracked }: {
  opportunityId: string; application?: Application; onTracked?: (app: Application) => void;
}) {
  const [tracked, setTracked] = useState<Application | undefined>(application);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = tracked ?? application;

  if (current) {
    return <Link className="button secondary trackLink" href="/applications">Application: {STATUS_LABELS[current.status]} →</Link>;
  }

  async function track() {
    setBusy(true); setError("");
    try {
      const app = await api<Application>("/api/applications", { method: "POST", body: JSON.stringify({ opportunity_id: opportunityId }) });
      setTracked(app);
      onTracked?.(app);
    } catch (e) {
      setError(errorMessage(e, "Could not start tracking."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className="secondary" disabled={busy} onClick={track}>{busy ? "Adding…" : "Track application"}</button>
      {error && <span className="error" role="alert">{error}</span>}
    </>
  );
}
