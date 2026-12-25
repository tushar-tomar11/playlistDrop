"use client";

import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";

function getTheme(): "light" | "dark" {
  try {
    const stored = localStorage.getItem("pd-theme");
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    /* ignore */
  }
  if (typeof window !== "undefined" && window.matchMedia("(prefers-color-scheme: dark)").matches) {
    return "dark";
  }
  return "light";
}

function subscribe(onStoreChange: () => void) {
  window.addEventListener("storage", onStoreChange);
  window.addEventListener("pd-theme", onStoreChange);
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  mq.addEventListener("change", onStoreChange);
  return () => {
    window.removeEventListener("storage", onStoreChange);
    window.removeEventListener("pd-theme", onStoreChange);
    mq.removeEventListener("change", onStoreChange);
  };
}

function applyTheme(theme: "light" | "dark") {
  document.documentElement.classList.toggle("dark", theme === "dark");
  try {
    localStorage.setItem("pd-theme", theme);
  } catch {
    /* ignore */
  }
  window.dispatchEvent(new Event("pd-theme"));
}

export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, getTheme, () => "dark");
  const other = theme === "dark" ? "light" : "dark";

  return (
    <button
      type="button"
      className="inline-flex h-10 w-10 items-center justify-center rounded-md border border-border bg-surface text-foreground hover:border-accent"
      aria-label={`Switch to ${other} theme`}
      onClick={() => applyTheme(other)}
    >
      {theme === "dark" ? <Sun className="h-4 w-4" aria-hidden /> : <Moon className="h-4 w-4" aria-hidden />}
    </button>
  );
}
