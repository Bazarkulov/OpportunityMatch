"use client";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, ApiError, errorMessage, Profile, requireAuth } from "@/lib/api";
import { COUNTRIES, DEGREES, LANGUAGE_LEVELS, MAJORS, OPPORTUNITY_TYPES } from "@/lib/options";

type LanguageRow = { name: string; level: string };

const EMPTY: Profile = {
  degree_level: null, university: null, major: null, academic_year: null, nationality: null, gpa: null, gpa_scale: 4,
  languages: {}, skills: [], interests: [], preferred_opportunity_types: [], preferred_locations: [], remote_preference: null, extra_data: {},
};

const toList = (value: string) => value.split(",").map((x) => x.trim()).filter(Boolean);
const toText = (values: string[]) => values.join(", ");
const orNull = (value: string) => value.trim() || null;

/** Keep a value that is not in the option list (e.g. typed in an older version) selectable. */
function withCurrent(options: string[], current: string | null) {
  return current && !options.includes(current) ? [...options, current] : options;
}

export default function ProfilePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>(EMPTY);
  const [languages, setLanguages] = useState<LanguageRow[]>([{ name: "English", level: "" }]);
  const [lists, setLists] = useState({ skills: "", interests: "", types: "", locations: "" });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  useEffect(() => {
    requireAuth(router);
    api<Profile>("/api/profile")
      .then(load)
      .catch((e) => { if (!(e instanceof ApiError && e.status === 404)) setMessage({ text: errorMessage(e), ok: false }); })
      .finally(() => setLoading(false));
  }, [router]);

  function load(saved: Profile) {
    setProfile(saved);
    const rows = Object.entries(saved.languages).map(([name, level]) => ({ name, level }));
    setLanguages(rows.length ? rows : [{ name: "English", level: "" }]);
    setLists({
      skills: toText(saved.skills), interests: toText(saved.interests),
      types: toText(saved.preferred_opportunity_types), locations: toText(saved.preferred_locations),
    });
  }

  function update<K extends keyof Profile>(key: K, value: Profile[K]) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  function updateLanguage(index: number, change: Partial<LanguageRow>) {
    setLanguages((rows) => rows.map((row, i) => (i === index ? { ...row, ...change } : row)));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const body: Profile = {
      ...profile,
      university: orNull(profile.university ?? ""),
      academic_year: orNull(profile.academic_year ?? ""),
      major: orNull(profile.major ?? ""),
      languages: Object.fromEntries(languages.filter((l) => l.name.trim() && l.level).map((l) => [l.name.trim(), l.level])),
      skills: toList(lists.skills),
      interests: toList(lists.interests),
      preferred_opportunity_types: toList(lists.types),
      preferred_locations: toList(lists.locations),
    };
    try {
      load(await api<Profile>("/api/profile", { method: "PUT", body: JSON.stringify(body) }));
      setMessage({ text: "Profile saved. Your recommendations are updated.", ok: true });
    } catch (e) {
      setMessage({ text: errorMessage(e, "Could not save your profile."), ok: false });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Nav />
      <main className="page narrow">
        <div className="pageTitle">
          <span className="eyebrow">Your matching profile</span>
          <h1>Tell us what fits.</h1>
          <p>Fields marked ✓ are used to check eligibility. Anything you leave empty makes a check uncertain. It never counts against you.</p>
        </div>

        {loading ? <p>Loading your profile…</p> : (
          <form className="profileForm" onSubmit={submit}>
            <h2 className="formSection">Studies</h2>
            <div className="grid">
              <label>Degree level ✓
                <select value={profile.degree_level ?? ""} onChange={(e) => update("degree_level", e.target.value || null)}>
                  <option value="">Not specified</option>
                  {withCurrent(DEGREES, profile.degree_level).map((x) => <option key={x} value={x}>{x}</option>)}
                </select>
              </label>
              <label>Major ✓
                <input list="major-options" value={profile.major ?? ""} onChange={(e) => update("major", e.target.value)} placeholder="Computer Science" />
                <datalist id="major-options">{MAJORS.map((x) => <option key={x} value={x} />)}</datalist>
              </label>
              <label>University
                <input value={profile.university ?? ""} onChange={(e) => update("university", e.target.value)} />
              </label>
              <label>Academic year
                <input value={profile.academic_year ?? ""} onChange={(e) => update("academic_year", e.target.value)} placeholder="Third year" />
              </label>
              <label>GPA ✓
                <input type="number" step="0.01" min="0" value={profile.gpa ?? ""}
                       onChange={(e) => update("gpa", e.target.value === "" ? null : Number(e.target.value))} />
              </label>
              <label>GPA scale
                <select value={profile.gpa_scale ?? 4} onChange={(e) => update("gpa_scale", Number(e.target.value))}>
                  {[4, 4.3, 4.5, 5, 10, 100].map((x) => <option key={x} value={x}>out of {x}</option>)}
                </select>
              </label>
            </div>

            <h2 className="formSection">Background</h2>
            <label>Nationality ✓
              <select value={profile.nationality ?? ""} onChange={(e) => update("nationality", e.target.value || null)}>
                <option value="">Not specified</option>
                {withCurrent(COUNTRIES, profile.nationality).map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
            <fieldset className="languages">
              <legend>Languages ✓</legend>
              {languages.map((row, index) => (
                <div className="languageRow" key={index}>
                  <input aria-label="Language" value={row.name} onChange={(e) => updateLanguage(index, { name: e.target.value })} placeholder="Language" />
                  <select aria-label="Level" value={row.level} onChange={(e) => updateLanguage(index, { level: e.target.value })}>
                    <option value="">Choose level</option>
                    {withCurrent(LANGUAGE_LEVELS, row.level || null).map((x) => <option key={x} value={x}>{x}</option>)}
                  </select>
                  <button type="button" className="linkButton" onClick={() => setLanguages((rows) => rows.filter((_, i) => i !== index))}>Remove</button>
                </div>
              ))}
              <button type="button" className="linkButton" onClick={() => setLanguages((rows) => [...rows, { name: "", level: "" }])}>+ Add language</button>
            </fieldset>

            <h2 className="formSection">What you are looking for</h2>
            <label>Skills <small>comma-separated</small>
              <input value={lists.skills} onChange={(e) => setLists({ ...lists, skills: e.target.value })} placeholder="Python, SQL, Machine Learning" />
            </label>
            <label>Interests <small>comma-separated</small>
              <input value={lists.interests} onChange={(e) => setLists({ ...lists, interests: e.target.value })} placeholder="AI, robotics, climate policy" />
            </label>
            <label>Preferred opportunity types <small>comma-separated, e.g. {OPPORTUNITY_TYPES.slice(0, 4).join(", ")}</small>
              <input value={lists.types} onChange={(e) => setLists({ ...lists, types: e.target.value })} placeholder="Internship, Scholarship" />
            </label>
            <label>Preferred locations <small>comma-separated</small>
              <input value={lists.locations} onChange={(e) => setLists({ ...lists, locations: e.target.value })} placeholder="Seoul, Germany, Remote" />
            </label>
            <label>Remote work
              <select value={profile.remote_preference === null ? "either" : profile.remote_preference ? "yes" : "no"}
                      onChange={(e) => update("remote_preference", e.target.value === "either" ? null : e.target.value === "yes")}>
                <option value="either">No preference</option>
                <option value="yes">Prefer remote</option>
                <option value="no">Prefer on-site</option>
              </select>
            </label>

            {message && <p className={message.ok ? "success" : "error"} role="status">{message.text}</p>}
            <div className="actions">
              <button disabled={busy}>{busy ? "Saving…" : "Save profile"}</button>
              <button type="button" className="secondary" onClick={() => router.push("/dashboard")}>Go to dashboard</button>
            </div>
          </form>
        )}
      </main>
    </>
  );
}
