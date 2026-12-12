"use client";
import { CSSProperties, FormEvent, KeyboardEvent, ReactNode, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, ApiError, errorMessage, Profile, requireAuth } from "@/lib/api";
import {
  ACADEMIC_YEARS, COUNTRIES, DEGREES, INTEREST_SUGGESTIONS, LANGUAGE_LEVELS, LANGUAGE_SUGGESTIONS, LOCATION_SUGGESTIONS,
  MAJORS, OPPORTUNITY_TYPES, SKILL_SUGGESTIONS,
} from "@/lib/options";

type LanguageRow = { name: string; level: string };

const EMPTY: Profile = {
  degree_level: null, university: null, major: null, academic_year: null, nationality: null, gpa: null, gpa_scale: 4,
  languages: {}, skills: [], interests: [], preferred_opportunity_types: [], preferred_locations: [], remote_preference: null, extra_data: {},
};

const GPA_SCALES = [4, 4.3, 4.5, 5, 10, 100];

const SECTIONS = [
  { id: "about", title: "About you" },
  { id: "studies", title: "Studies" },
  { id: "languages", title: "Languages" },
  { id: "skills", title: "Skills & interests" },
  { id: "goals", title: "What you are looking for" },
] as const;

const orNull = (value: string | null) => (value ?? "").trim() || null;

/** Keep a value that is not in the option list (e.g. typed in an older version) selectable. */
function withCurrent(options: string[], current: string | null) {
  return current && !options.includes(current) ? [...options, current] : options;
}

function languageRows(saved: Profile): LanguageRow[] {
  const rows = Object.entries(saved.languages).map(([name, level]) => ({ name, level }));
  return rows.length ? rows : [{ name: "English", level: "" }];
}

/** The profile as the API stores it, built from the form state. */
function toBody(profile: Profile, languages: LanguageRow[]): Profile {
  return {
    ...profile,
    university: orNull(profile.university),
    academic_year: orNull(profile.academic_year),
    major: orNull(profile.major),
    languages: Object.fromEntries(languages.filter((l) => l.name.trim() && l.level).map((l) => [l.name.trim(), l.level])),
  };
}

const filled = (value: unknown) =>
  !(value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0)
    || (typeof value === "object" && !Array.isArray(value) && Object.keys(value as object).length === 0));

export default function ProfilePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>(EMPTY);
  const [languages, setLanguages] = useState<LanguageRow[]>([{ name: "English", level: "" }]);
  const [savedBody, setSavedBody] = useState("");
  const [isNew, setIsNew] = useState(false);
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<{ email: string }>("/api/auth/me").then((me) => setEmail(me.email)).catch(() => {});
    api<Profile>("/api/profile")
      .then(load)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) {
          setIsNew(true);
          setSavedBody(JSON.stringify(toBody(EMPTY, [{ name: "English", level: "" }])));
        } else {
          setMessage({ text: errorMessage(e), ok: false });
        }
      })
      .finally(() => setLoading(false));
  }, [router]);

  function load(saved: Profile) {
    const rows = languageRows(saved);
    setProfile(saved);
    setLanguages(rows);
    setSavedBody(JSON.stringify(toBody(saved, rows)));
  }

  function update<K extends keyof Profile>(key: K, value: Profile[K]) {
    setProfile((current) => ({ ...current, [key]: value }));
    setMessage(null);
  }

  function updateLanguage(index: number, change: Partial<LanguageRow>) {
    setLanguages((rows) => rows.map((row, i) => (i === index ? { ...row, ...change } : row)));
    setMessage(null);
  }

  const body = useMemo(() => toBody(profile, languages), [profile, languages]);
  const dirty = !loading && JSON.stringify(body) !== savedBody;
  const name = typeof profile.extra_data.name === "string" ? profile.extra_data.name : "";

  // Same fields and weights as the dashboard's "profile complete" (backend/recommendations.py).
  const checks = {
    about: [filled(body.nationality)],
    studies: [filled(body.degree_level), filled(body.major), filled(body.university), filled(body.academic_year), filled(body.gpa)],
    languages: [filled(body.languages)],
    skills: [filled(body.skills), filled(body.interests)],
    goals: [filled(body.preferred_opportunity_types), filled(body.preferred_locations)],
  };
  const all = Object.values(checks).flat();
  const percent = Math.round((100 * all.filter(Boolean).length) / all.length);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      load(await api<Profile>("/api/profile", { method: "PUT", body: JSON.stringify(body) }));
      setMessage({ text: isNew ? "Profile created. Your recommendations are ready." : "Saved. Your recommendations are updated.", ok: true });
      setIsNew(false);
    } catch (e) {
      setMessage({ text: errorMessage(e, "Could not save your profile."), ok: false });
    } finally {
      setBusy(false);
    }
  }

  const initials = (name || email || "?").split(/[\s@._-]+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("");

  return (
    <>
      <Nav />
      <main className="page wide profilePage">
        <div className="pageTitle">
          <span className="eyebrow">Your profile</span>
          <h1>{isNew ? "Let’s set up your profile." : "Tell us what fits you."}</h1>
          <p>StudentHub uses your profile to check which opportunities you can apply for and to rank them by fit.
            Fields marked <span className="eligTag">Eligibility</span> decide whether you can apply; anything left empty
            makes a check &ldquo;uncertain&rdquo;, never a &ldquo;no&rdquo;.</p>
        </div>

        {isNew && !loading && (
          <div className="welcomeBanner">
            <div>
              <strong>Welcome to StudentHub!</strong>
              <span>It takes about two minutes. You can change everything later, and the exam planner, calendar and to-do work without a profile.</span>
            </div>
            <Link className="linkButton" href="/dashboard">Skip for now →</Link>
          </div>
        )}

        {loading ? <p>Loading your profile…</p> : (
          <div className="profileLayout">
            <aside className="profileSide" aria-label="Profile progress">
              <div className="avatar" aria-hidden="true">{initials}</div>
              <strong className="sideName">{name || "Your name"}</strong>
              {email && <span className="muted sideEmail">{email}</span>}

              <div className="ring" style={{ "--p": percent } as CSSProperties} role="img" aria-label={`Profile ${percent}% complete`}>
                <span><b>{percent}%</b>complete</span>
              </div>

              <ol className="sectionChecklist">
                {SECTIONS.map((s, i) => {
                  const done = checks[s.id].every(Boolean);
                  const some = checks[s.id].some(Boolean);
                  return (
                    <li key={s.id} className={done ? "done" : some ? "partial" : ""}>
                      <a href={`#${s.id}`}><i>{done ? "✓" : i + 1}</i>{s.title}</a>
                    </li>
                  );
                })}
              </ol>
            </aside>

            <form className="profileSections" onSubmit={submit}>
              <Section n={1} id="about" title="About you" hint="Your name is only shown to you. Nationality decides scholarships with country rules.">
                <div className="fieldGrid two">
                  <label><span className="fieldLabel">Your name <small>optional</small></span>
                    <input value={name} maxLength={80} placeholder="e.g. Aida Bekova"
                      onChange={(e) => update("extra_data", { ...profile.extra_data, name: e.target.value })} />
                  </label>
                  <label><span className="fieldLabel">Nationality <span className="eligTag">Eligibility</span></span>
                    <select value={profile.nationality ?? ""} onChange={(e) => update("nationality", e.target.value || null)}>
                      <option value="">Not specified</option>
                      {withCurrent(COUNTRIES, profile.nationality).map((x) => <option key={x} value={x}>{x}</option>)}
                    </select>
                  </label>
                </div>
              </Section>

              <Section n={2} id="studies" title="Studies" hint="Degree, major and GPA are compared with each listing's requirements.">
                <Field label="Degree level" eligibility>
                  <Choices options={withCurrent(DEGREES, profile.degree_level)} value={profile.degree_level}
                    onChange={(v) => update("degree_level", v)} label="Degree level" />
                </Field>
                <div className="fieldGrid two">
                  <label><span className="fieldLabel">Major <span className="eligTag">Eligibility</span></span>
                    <input list="major-options" value={profile.major ?? ""} placeholder="Start typing, e.g. Computer Science"
                      onChange={(e) => update("major", e.target.value)} />
                    <datalist id="major-options">{MAJORS.map((x) => <option key={x} value={x} />)}</datalist>
                  </label>
                  <label>University
                    <input value={profile.university ?? ""} placeholder="University name" onChange={(e) => update("university", e.target.value)} />
                  </label>
                </div>
                <Field label="Academic year">
                  <Choices options={withCurrent(ACADEMIC_YEARS, profile.academic_year)} value={profile.academic_year}
                    onChange={(v) => update("academic_year", v)} label="Academic year" />
                </Field>
                <div className="gpaRow">
                  <label><span className="fieldLabel">GPA <span className="eligTag">Eligibility</span></span>
                    <input type="number" step="0.01" min="0" max={profile.gpa_scale ?? undefined} value={profile.gpa ?? ""} placeholder="e.g. 3.7"
                      onChange={(e) => update("gpa", e.target.value === "" ? null : Number(e.target.value))} />
                  </label>
                  <span className="gpaOf">out of</span>
                  <label>Scale
                    <select value={profile.gpa_scale ?? 4} onChange={(e) => update("gpa_scale", Number(e.target.value))}>
                      {GPA_SCALES.map((x) => <option key={x} value={x}>{x}</option>)}
                    </select>
                  </label>
                  {profile.gpa !== null && profile.gpa_scale ? (
                    <div className="gpaMeter" aria-hidden="true">
                      <div className="bar"><i style={{ width: `${Math.min(100, (100 * profile.gpa) / profile.gpa_scale)}%` }} /></div>
                      <span className="muted">{Math.round((100 * profile.gpa) / profile.gpa_scale)}% of the scale</span>
                    </div>
                  ) : null}
                </div>
              </Section>

              <Section n={3} id="languages" title="Languages" eligibility hint="Some listings require a language at a certain level.">
                <div className="languageList">
                  {languages.map((row, index) => (
                    <div className="languageCard" key={index}>
                      <input aria-label="Language" list="language-options" value={row.name} placeholder="Language"
                        onChange={(e) => updateLanguage(index, { name: e.target.value })} />
                      <Choices options={withCurrent(LANGUAGE_LEVELS, row.level || null)} value={row.level || null} small
                        onChange={(v) => updateLanguage(index, { level: v ?? "" })} label={`Level of ${row.name || "this language"}`} />
                      <button type="button" className="iconRemove" aria-label={`Remove ${row.name || "language"}`}
                        onClick={() => setLanguages((rows) => rows.filter((_, i) => i !== index))}>×</button>
                    </div>
                  ))}
                  <datalist id="language-options">{LANGUAGE_SUGGESTIONS.map((x) => <option key={x} value={x} />)}</datalist>
                </div>
                <button type="button" className="secondary addRow" onClick={() => setLanguages((rows) => [...rows, { name: "", level: "" }])}>+ Add a language</button>
              </Section>

              <Section n={4} id="skills" title="Skills & interests" hint="Used for the match score. Press Enter or a comma after each one, or pick a suggestion.">
                <Field label="Skills">
                  <TagInput values={profile.skills} onChange={(v) => update("skills", v)} suggestions={SKILL_SUGGESTIONS} placeholder="e.g. Python" label="Skills" />
                </Field>
                <Field label="Interests">
                  <TagInput values={profile.interests} onChange={(v) => update("interests", v)} suggestions={INTEREST_SUGGESTIONS} placeholder="e.g. Robotics" label="Interests" />
                </Field>
              </Section>

              <Section n={5} id="goals" title="What you are looking for" hint="Matching types and places rank higher in your feed.">
                <Field label="Opportunity types">
                  <Choices multiple options={withCurrentList(OPPORTUNITY_TYPES, profile.preferred_opportunity_types)}
                    values={profile.preferred_opportunity_types} onToggle={(v) => update("preferred_opportunity_types", v)} label="Opportunity types" />
                </Field>
                <Field label="Locations">
                  <TagInput values={profile.preferred_locations} onChange={(v) => update("preferred_locations", v)} suggestions={LOCATION_SUGGESTIONS} placeholder="e.g. Seoul" label="Locations" />
                </Field>
                <Field label="Remote work">
                  <div className="segmented" role="group" aria-label="Remote work">
                    {([[null, "No preference"], [true, "Prefer remote"], [false, "Prefer on-site"]] as const).map(([v, text]) => (
                      <button key={text} type="button" className={profile.remote_preference === v ? "active" : ""} aria-pressed={profile.remote_preference === v}
                        onClick={() => update("remote_preference", v)}>{text}</button>
                    ))}
                  </div>
                </Field>
              </Section>

              <div className={`saveBar${dirty ? " dirty" : ""}`}>
                <span className={message ? (message.ok ? "success" : "error") : "muted"} role="status">
                  {message ? message.text : dirty ? "You have unsaved changes." : isNew ? "Fill in what you can, then save." : "All changes saved."}
                </span>
                <div className="saveActions">
                  <Link className="linkButton" href="/dashboard">{isNew ? "Skip for now" : "Back to home"}</Link>
                  <button disabled={busy || (!dirty && !isNew)}>{busy ? "Saving…" : isNew ? "Create my profile" : "Save changes"}</button>
                </div>
              </div>
            </form>
          </div>
        )}
      </main>
    </>
  );
}

function withCurrentList(options: string[], current: string[]) {
  return [...options, ...current.filter((x) => !options.includes(x))];
}

function Section({ n, id, title, hint, eligibility, children }: {
  n: number; id: string; title: string; hint: string; eligibility?: boolean; children: ReactNode;
}) {
  return (
    <section className="profileSection" id={id} aria-labelledby={`${id}-title`}>
      <div className="sectionHead">
        <span className="sectionNum">{n}</span>
        <div>
          <h2 id={`${id}-title`}>{title} {eligibility && <span className="eligTag">Eligibility</span>}</h2>
          <p className="muted">{hint}</p>
        </div>
      </div>
      <div className="sectionBody">{children}</div>
    </section>
  );
}

/** A labelled group that is not a single input (chips, tags), so it uses a div instead of <label>. */
function Field({ label, eligibility, children }: { label: string; eligibility?: boolean; children: ReactNode }) {
  return (
    <div className="field">
      <span className="fieldLabel">{label} {eligibility && <span className="eligTag">Eligibility</span>}</span>
      {children}
    </div>
  );
}

type ChoicesProps =
  | { multiple?: false; options: string[]; value: string | null; onChange: (v: string | null) => void; label: string; small?: boolean }
  | { multiple: true; options: string[]; values: string[]; onToggle: (v: string[]) => void; label: string; small?: boolean };

/** Chips for picking one value (click again to clear) or several. */
function Choices(props: ChoicesProps) {
  const isOn = (x: string) => (props.multiple ? props.values.includes(x) : props.value === x);
  function pick(x: string) {
    if (props.multiple) props.onToggle(isOn(x) ? props.values.filter((v) => v !== x) : [...props.values, x]);
    else props.onChange(isOn(x) ? null : x);
  }
  return (
    <div className={`choices${props.small ? " small" : ""}`} role="group" aria-label={props.label}>
      {props.options.map((x) => (
        <button key={x} type="button" className={`choice${isOn(x) ? " on" : ""}`} aria-pressed={isOn(x)} onClick={() => pick(x)}>
          {isOn(x) && props.multiple && <span aria-hidden="true">✓ </span>}{x}
        </button>
      ))}
    </div>
  );
}

/** Free-text list as removable tags, with one-click suggestions. */
function TagInput({ values, onChange, suggestions, placeholder, label }: {
  values: string[]; onChange: (v: string[]) => void; suggestions: string[]; placeholder: string; label: string;
}) {
  const [text, setText] = useState("");
  const has = (x: string) => values.some((v) => v.toLowerCase() === x.toLowerCase());

  function add(raw: string) {
    const items = raw.split(",").map((x) => x.trim()).filter((x) => x && !has(x));
    if (items.length) onChange([...values, ...items]);
    setText("");
  }

  function onKey(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      add(text);
    } else if (e.key === "Backspace" && !text && values.length) {
      onChange(values.slice(0, -1));
    }
  }

  const open = suggestions.filter((x) => !has(x));
  return (
    <div className="tagField">
      <div className="tagBox">
        {values.map((v) => (
          <span key={v} className="tag">{v}
            <button type="button" aria-label={`Remove ${v}`} onClick={() => onChange(values.filter((x) => x !== v))}>×</button>
          </span>
        ))}
        <input aria-label={label} value={text} placeholder={values.length ? "Add more…" : placeholder}
          onChange={(e) => (e.target.value.includes(",") ? add(e.target.value) : setText(e.target.value))}
          onKeyDown={onKey} onBlur={() => text.trim() && add(text)} />
      </div>
      {open.length > 0 && (
        <div className="suggestions" aria-label={`Suggested ${label.toLowerCase()}`}>
          {open.map((x) => <button key={x} type="button" className="suggestion" onClick={() => add(x)}>+ {x}</button>)}
        </div>
      )}
    </div>
  );
}
