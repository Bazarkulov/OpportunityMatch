"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import ThemeToggle from "@/components/ThemeToggle";

type Tab = { href: string; label: string };

/** StudentHub's modules. A module is active for every page under its `paths`; its tabs show below the header. */
const MODULES: { label: string; href: string; paths: string[]; tabs: Tab[] }[] = [
  {
    label: "Calendar",
    href: "/calendar",
    paths: ["/calendar", "/todo"],
    tabs: [
      { href: "/calendar", label: "Calendar" },
      { href: "/todo", label: "To-do" },
    ],
  },
  {
    label: "Exam planner",
    href: "/planner",
    paths: ["/planner"],
    tabs: [
      { href: "/planner", label: "Study plan" },
      { href: "/planner/exams", label: "Exams" },
      { href: "/planner/courses", label: "Courses" },
      { href: "/planner/stats", label: "Statistics" },
      { href: "/planner/availability", label: "Availability" },
    ],
  },
  {
    label: "Opportunities",
    href: "/feed",
    paths: ["/feed", "/saved", "/applications", "/opportunity"],
    tabs: [
      { href: "/feed", label: "Discover" },
      { href: "/saved", label: "Saved" },
      { href: "/applications", label: "Applications" },
    ],
  },
];

export default function Nav() {
  const router = useRouter();
  const pathname = (usePathname() || "/").replace(/\/$/, "") || "/";
  const inside = (path: string) => pathname === path || pathname.startsWith(`${path}/`);
  const currentModule = MODULES.find((module) => module.paths.some(inside));

  function logout() {
    localStorage.removeItem("token");
    router.push("/login");
  }

  return (
    <>
      <header>
        <Link className="brand" href="/dashboard">StudentHub</Link>
        <nav aria-label="Main">
          <Link href="/dashboard" className={pathname === "/dashboard" ? "active" : ""}>Home</Link>
          {MODULES.map((module) => (
            <Link key={module.label} href={module.href} className={module === currentModule ? "active" : ""}>
              {module.label}
            </Link>
          ))}
          <span className="navDivider" aria-hidden="true" />
          <ThemeToggle />
          <Link href="/profile" className={pathname === "/profile" ? "active" : ""}>Profile</Link>
          <button className="linkButton" type="button" onClick={logout}>Log out</button>
        </nav>
      </header>
      {currentModule && (
        <nav className="subNav" aria-label={currentModule.label}>
          {currentModule.tabs.map((tab) => (
            <Link key={tab.href} href={tab.href} className={pathname === tab.href ? "active" : ""}>
              {tab.label}
            </Link>
          ))}
        </nav>
      )}
    </>
  );
}
