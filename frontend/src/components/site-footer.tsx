import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t-2 border-border bg-surface">
      <div className="mx-auto flex max-w-5xl flex-col gap-3 px-4 py-6 text-sm text-muted sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2 font-mono text-xs">
          <span className="rounded bg-accent/15 px-1.5 py-0.5 font-semibold text-accent">
            SIDE B
          </span>
          <span>Authorized use only. Tapes stay local on this machine and auto-expire.</span>
        </div>
        <nav className="flex gap-5 font-mono text-xs uppercase tracking-wider" aria-label="Legal">
          <Link href="/privacy" className="hover:text-accent">
            Privacy
          </Link>
          <Link href="/terms" className="hover:text-accent">
            Terms
          </Link>
          <Link href="/abuse" className="hover:text-accent">
            Report abuse
          </Link>
        </nav>
      </div>
      <div className="retro-stripe h-1 w-full opacity-80" aria-hidden />
    </footer>
  );
}
