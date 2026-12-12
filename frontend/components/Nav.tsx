"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

export default function Nav() {
  const router = useRouter();
  const pathname = usePathname();

  function logout() {
    localStorage.removeItem("token");
    router.push("/login");
  }

  const navItems = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/feed", label: "Discover" },
    { href: "/saved", label: "Saved" },
    { href: "/planner", label: "Study planner" },
    { href: "/profile", label: "Profile" },
  ];

  return (
    <header>
      <Link className="brand" href="/dashboard">StudentHub</Link>
      <nav>
        {navItems.map(({ href, label }) => (
          <Link key={href} href={href} className={pathname.replace(/\/$/, "") === href ? "active" : ""}>
            {label}
          </Link>
        ))}
        <button className="linkButton" type="button" onClick={logout}>
          Log out
        </button>
      </nav>
    </header>
  );
}
