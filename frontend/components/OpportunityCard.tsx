"use client";
import Link from "next/link";
import { CSSProperties, useRef, useState } from "react";
import Icon from "@/components/Icon";
import { api, EligibilityStatus, errorMessage, Opportunity, Recommendation } from "@/lib/api";
import { deadlineLabel, isClosingSoon } from "@/lib/format";

export const STATUS_TEXT: Record<EligibilityStatus, string> = {
  eligible: "Eligible",
  uncertain: "Check eligibility",
  ineligible: "Not eligible",
};

/** The first letter of the organization, for the coloured tile on cards. */
export function orgInitial(organization: string) {
  return organization.trim()[0]?.toUpperCase() ?? "?";
}

/** Location, deadline and funding as small chips (the deadline is highlighted when it is close). */
export function OpportunityChips({ opportunity, deadline = true }: { opportunity: Opportunity; deadline?: boolean }) {
  const soon = isClosingSoon(opportunity.deadline);
  return (
    <div className="infoChips compact">
      <span><Icon name={opportunity.remote ? "globe" : "pin"} size={14} />{opportunity.location || (opportunity.remote ? "Remote" : "Location not published")}</span>
      {deadline && <span className={soon ? "soon" : ""}><Icon name="clock" size={14} />{deadlineLabel(opportunity.deadline)}</span>}
      {opportunity.funding_status && <span><Icon name="money" size={14} />{opportunity.funding_status}</span>}
    </div>
  );
}

/** A small match-score ring (the same look as the big one on the detail page). */
export function MiniRing({ score }: { score: number }) {
  return (
    <div className="miniRing" style={{ "--p": score } as CSSProperties} role="img" aria-label={`${score}% profile match`}>
      <b>{score}<small>%</small></b>
    </div>
  );
}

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
  const dialogRef = useRef<HTMLDialogElement>(null);
  const opportunity = item.opportunity;
  const { status, passed, failed, unknown } = item.eligibility;
  const score = Math.round(item.match.overall_score);
  const matched = item.match.matched_characteristics;
  const href = `/opportunity/?id=${opportunity.id}`;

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
    <article className={`card oppCard ${status}`}>
      <div className="oppCardHead">
        <div className="orgTile small" aria-hidden="true">{orgInitial(opportunity.organization)}</div>
        <div className="oppCardKind">
          <span className="typeTag">{opportunity.opportunity_type || "Opportunity"}</span>
          <span className={`statusPill ${status}`}><i />{STATUS_TEXT[status]}</span>
        </div>
        <button
          type="button"
          className={`bookmark${saved ? " on" : ""}`}
          disabled={busy}
          onClick={toggle}
          aria-pressed={saved}
          aria-label={saved ? "Remove from saved" : "Save for later"}
          title={saved ? "Saved: click to remove" : "Save for later"}
        >
          <Icon name="bookmark" size={18} />
        </button>
      </div>

      <div className="oppCardTitle">
        <h2><Link href={href}>{opportunity.title}</Link></h2>
        <p className="organization">
          <span>{opportunity.organization}</span>
          {opportunity.sample && <span className="sampleBadge" title="Demonstration data, not a real listing">Sample</span>}
        </p>
      </div>

      <OpportunityChips opportunity={opportunity} />

      {failed.length > 0 && (
        <ul className="cardWarn">
          {failed.slice(0, 2).map((reason) => <li key={reason}>{reason}</li>)}
          {failed.length > 2 && <li className="more">+{failed.length - 2} more</li>}
        </ul>
      )}

      <div className="matchRow">
        <MiniRing score={score} />
        <div className="matchRowText">
          <span className="scoreLabel">Profile match</span>
          {matched.length ? (
            <div className="skillChips mini">
              {matched.slice(0, 3).map((value) => <span className="have" key={value}>{value}</span>)}
              {matched.length > 3 && <span>+{matched.length - 3}</span>}
            </div>
          ) : (
            <p>Based on your overall profile.</p>
          )}
        </div>
      </div>

      <button type="button" className="whyMatch" onClick={() => dialogRef.current?.showModal()}>
        Why this match? <Icon name="arrowRight" size={14} />
      </button>

      {/* The breakdown opens in a pop-up so the card (and its row) keep their size. */}
      <dialog
        ref={dialogRef}
        className="matchDialog"
        aria-labelledby={`why-${opportunity.id}`}
        onClick={(e) => { if (e.target === e.currentTarget) e.currentTarget.close(); }}
      >
        <div className="matchDialogBody">
          <div className="matchDialogHead">
            <div className="orgTile small" aria-hidden="true">{orgInitial(opportunity.organization)}</div>
            <div>
              <p className="eyebrowSmall">Why this match?</p>
              <h3 id={`why-${opportunity.id}`}>{opportunity.title}</h3>
              <p className="organization">{opportunity.organization}</p>
            </div>
            <button type="button" className="iconButton" onClick={() => dialogRef.current?.close()} aria-label="Close">
              <Icon name="close" size={18} />
            </button>
          </div>

          <div className="matchDialogScore">
            <MiniRing score={score} />
            <div>
              <span className={`statusPill ${status}`}><i />{STATUS_TEXT[status]}</span>
              <p className="explanationIntro">{item.match.explanation}</p>
            </div>
          </div>

          <section>
            <h4>Score breakdown</h4>
            {item.match.components.map((component) => (
              <div className="component" key={component.name}>
                <div>
                  <span>{component.name.replaceAll("_", " ")}</span>
                  <b>{Math.round(component.score)}%</b>
                </div>
                <div className="bar"><i style={{ width: `${component.score}%` }} /></div>
              </div>
            ))}
          </section>

          {item.match.missing_preferred_characteristics.length > 0 && (
            <section className="missingLine">
              <h4>Missing from your profile</h4>
              <div className="skillChips mini">
                {item.match.missing_preferred_characteristics.map((value) => <span key={value}>{value}</span>)}
              </div>
            </section>
          )}

          {(passed.length > 0 || failed.length > 0 || unknown.length > 0) && (
            <section>
              <h4>Eligibility</h4>
              <ul className="eligList">
                {passed.map((reason) => <li className="check" key={reason}>✓ {reason}</li>)}
                {failed.map((reason) => <li className="failedLine" key={reason}>× {reason}</li>)}
                {unknown.map((reason) => <li className="unknownLine" key={reason}>? {reason}</li>)}
              </ul>
            </section>
          )}

          <div className="matchDialogFoot">
            <button type="button" className="secondary" onClick={() => dialogRef.current?.close()}>Close</button>
            <Link className="button" href={href}>View details <Icon name="arrowRight" size={16} /></Link>
          </div>
        </div>
      </dialog>

      {error && <p className="error" role="alert">{error}</p>}

      <Link className="button secondary viewLink" href={href}>
        View details <Icon name="arrowRight" size={16} />
      </Link>
    </article>
  );
}
