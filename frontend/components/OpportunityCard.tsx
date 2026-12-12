"use client";
import Link from "next/link";
import { useState } from "react";
import { api, errorMessage, Recommendation } from "@/lib/api";
import { deadlineLabel, isClosingSoon } from "@/lib/format";

export default function OpportunityCard({
  item,
  onSavedChange,
}: {
  item: Recommendation;
  onSavedChange?: (saved: boolean) => void;
}) {
  const [saved, setSaved] = useState(item.opportunity.saved);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const opportunity = item.opportunity;

  async function toggle() {
    setBusy(true);
    setError("");

    try {
      const nextSaved = !saved;
      await api(`/api/saved/${opportunity.id}`, { method: saved ? "DELETE" : "POST" });
      setSaved(nextSaved);
      onSavedChange?.(nextSaved);
    } catch (err) {
      setError(errorMessage(err, "Could not update saved status."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <article className="card">
      <div className="cardTop">
        <span className="eyebrow">{opportunity.opportunity_type || "Opportunity"}</span>
        <span className={`status ${item.eligibility.status}`}>{item.eligibility.status}</span>
      </div>

      <div className="badges">
        {saved && <span className="savedBadge">Saved</span>}
        {opportunity.sample && <span className="sampleBadge" title="Demonstration data, not a real listing">Sample listing</span>}
      </div>

      <h2>
        <Link href={`/opportunity/?id=${opportunity.id}`}>{opportunity.title}</Link>
      </h2>

      <p className="organization">{opportunity.organization}</p>

      <div className="meta">
        <span>{opportunity.location || "Location not published"}</span>
        <span className={isClosingSoon(opportunity.deadline) ? "deadlineBadge" : ""}>{deadlineLabel(opportunity.deadline)}</span>
        {opportunity.funding_status && <span>{opportunity.funding_status}</span>}
      </div>

      {item.eligibility.failed.map((reason) => (
        <p className="failedLine" key={reason}>× {reason}</p>
      ))}

      <div className="scoreBlock">
        <div className="scoreBadge">
          <strong>{Math.round(item.match.overall_score)}%</strong>
        </div>
        <div>
          <div className="scoreLabel">Profile match</div>
          <p>
            {item.match.matched_characteristics.length
              ? `Strong matches: ${item.match.matched_characteristics.slice(0, 3).join(", ")}`
              : "Recommendation based on your overall profile."}
          </p>
        </div>
      </div>

      <details className="matchDetails">
        <summary>Why this match?</summary>
        <p className="explanationIntro">{item.match.explanation}</p>

        {item.match.components.map((component) => (
          <div className="component" key={component.name}>
            <div>
              <span>{component.name.replaceAll("_", " ")}</span>
              <b>{Math.round(component.score)}%</b>
            </div>
            <div className="bar">
              <i style={{ width: `${component.score}%` }} />
            </div>
            <small>{component.explanation}</small>
          </div>
        ))}

        {item.match.matched_characteristics.length > 0 && (
          <p><strong>Matched:</strong> {item.match.matched_characteristics.join(", ")}</p>
        )}

        {item.match.missing_preferred_characteristics.length > 0 && (
          <p>
            <strong>Missing from your profile:</strong> {item.match.missing_preferred_characteristics.join(", ")}
          </p>
        )}

        <h3>
          Eligibility: <span className={`status ${item.eligibility.status}`}>{item.eligibility.status}</span>
        </h3>

        {item.eligibility.passed.map((reason) => (
          <p className="check" key={reason}>✓ {reason}</p>
        ))}
        {item.eligibility.failed.map((reason) => (
          <p className="failedLine" key={reason}>× {reason}</p>
        ))}
        {item.eligibility.unknown.map((reason) => (
          <p className="unknownLine" key={reason}>? {reason}</p>
        ))}
      </details>

      {error && <p className="error" role="alert">{error}</p>}

      <div className="actions">
        <Link className="button secondary" href={`/opportunity/?id=${opportunity.id}`}>
          View details
        </Link>
        <button type="button" disabled={busy} onClick={toggle}>
          {busy ? "Saving…" : saved ? "Saved ✓" : "Save"}
        </button>
      </div>
    </article>
  );
}
