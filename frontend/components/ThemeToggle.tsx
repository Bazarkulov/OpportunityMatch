"use client";
import { useSyncExternalStore } from "react";
import Icon from "@/components/Icon";
import { THEME_EVENT, THEME_KEY } from "@/lib/theme";

type Theme = "light" | "dark";

function subscribe(onChange: () => void) {
  window.addEventListener(THEME_EVENT, onChange);
  return () => window.removeEventListener(THEME_EVENT, onChange);
}

const currentTheme = (): Theme => (document.documentElement.dataset.theme === "dark" ? "dark" : "light");

/** Switches between the light and dark theme and remembers the choice in this browser. */
export default function ThemeToggle({ className = "" }: { className?: string }) {
  // The server render (and hydration) assume light; the inline script in app/layout.tsx has already set the real theme.
  const theme = useSyncExternalStore(subscribe, currentTheme, () => "light" as Theme);
  const next: Theme = theme === "dark" ? "light" : "dark";

  function toggle() {
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(THEME_KEY, next); } catch { /* private mode: the choice lasts for this page only */ }
    window.dispatchEvent(new Event(THEME_EVENT));
  }

  return (
    <button type="button" className={`themeToggle ${className}`.trim()} onClick={toggle}
      aria-label={`Switch to ${next} mode`} title={`Switch to ${next} mode`}>
      <Icon name={theme === "dark" ? "sun" : "day_off"} size={18} />
    </button>
  );
}
