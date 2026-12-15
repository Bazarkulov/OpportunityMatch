"use client";
import { CSSProperties, FormEvent, Fragment, PointerEvent as ReactPointerEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import ThemeToggle from "@/components/ThemeToggle";
import HeroConstellation from "@/components/HeroConstellation";

// The headline appears word by word; the two module words get the moving gradient.
const HEADLINE = ["Find", "opportunities", "and", "plan", "your", "exams", "in", "one", "place."];
const GLOW = new Set(["opportunities", "exams"]);

const FEATURES = [
  { title: "Eligibility", text: "See what qualifies and what remains uncertain." },
  { title: "Relevance", text: "Weighted ranking based on skills, interests, and fit." },
  { title: "Study planner", text: "Exam dates and difficulty become a daily study schedule." },
];

// Feature cards lean toward the pointer and a soft light follows it.
function tilt(e: ReactPointerEvent<HTMLDivElement>) {
  const card = e.currentTarget;
  const box = card.getBoundingClientRect();
  const x = (e.clientX - box.left) / box.width;
  const y = (e.clientY - box.top) / box.height;
  card.style.setProperty("--mx", `${x * 100}%`);
  card.style.setProperty("--my", `${y * 100}%`);
  card.style.setProperty("--rx", `${(0.5 - y) * 10}deg`);
  card.style.setProperty("--ry", `${(x - 0.5) * 12}deg`);
}

function untilt(e: ReactPointerEvent<HTMLDivElement>) {
  for (const name of ["--mx", "--my", "--rx", "--ry"]) e.currentTarget.style.removeProperty(name);
}

export default function Login() {
  const router = useRouter();
  const [register, setRegister] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    setError("");

    const data = new FormData(e.currentTarget);

    try {
      const result = await api<{ access_token: string }>(`/api/auth/${register ? "register" : "login"}`, {
        method: "POST",
        body: JSON.stringify({
          email: data.get("email"),
          password: data.get("password"),
        }),
      });

      localStorage.setItem("token", result.access_token);
      router.push(register ? "/profile" : "/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="authPage">
      <ThemeToggle className="floating" />
      <div className="authAurora" aria-hidden="true"><span /><span /><span /></div>
      <HeroConstellation tone="night" />
      <section className="hero">
        <span className="eyebrow">StudentHub · your student life, organized</span>
        <h1 className="authHeadline">
          {HEADLINE.map((word, i) => (
            <Fragment key={word}>
              <span className={GLOW.has(word) ? "word glow" : "word"} style={{ "--i": i } as CSSProperties}>{word}</span>{" "}
            </Fragment>
          ))}
        </h1>
        <p>
          StudentHub ranks real internships and scholarships around your profile, and ExamSprint turns your exam dates into a day-by-day study plan.
        </p>

        <div className="featureList" aria-label="StudentHub modules">
          {FEATURES.map((feature) => (
            <div className="feature" key={feature.title} onPointerMove={tilt} onPointerLeave={untilt}>
              <strong>{feature.title}</strong>
              <span>{feature.text}</span>
            </div>
          ))}
        </div>
      </section>

      <form className="authCard" onSubmit={submit}>
        <h2 key={register ? "h-register" : "h-login"} className="swapIn">{register ? "Create your account" : "Welcome back"}</h2>
        <p key={register ? "s-register" : "s-login"} className="authSub swapIn">{register ? "Free, and it takes a minute." : "Log in to see your calendar, plan and matches."}</p>

        <label>
          Email
          <input name="email" type="email" required autoComplete="email" placeholder="you@example.com" />
        </label>

        <label>
          Password
          <input
            name="password"
            type="password"
            minLength={8}
            required
            autoComplete={register ? "new-password" : "current-password"}
            placeholder={register ? "At least 8 characters" : "Enter your password"}
          />
        </label>

        {register && (
          <ol className="nextSteps" aria-label="What happens next">
            <li><b>1</b>Create your account</li>
            <li><b>2</b>Tell us your studies, skills and goals (about two minutes, can be skipped)</li>
            <li><b>3</b>Get ranked opportunities, a study plan and your calendar</li>
          </ol>
        )}

        {error && <p className="error" role="alert">{error}</p>}

        <div className="actions">
          <button type="submit" disabled={busy}>
            {busy ? "Please wait…" : register ? "Register" : "Log in"}
          </button>
          <button
            className="secondary"
            type="button"
            onClick={() => setRegister(!register)}
          >
            {register ? "Already have an account? Log in" : "New here? Create an account"}
          </button>
        </div>
      </form>
    </main>
  );
}
