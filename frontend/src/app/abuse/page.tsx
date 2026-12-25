import Link from "next/link";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

export default function AbusePage() {
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <SiteHeader />
      <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-10 text-sm leading-6">
        <p className="font-mono text-xs text-muted">
          <Link href="/" className="hover:text-accent">
            ← Back to Deck
          </Link>
        </p>
        <div className="cassette-card mt-4 rounded-xl p-6">
          <h1 className="font-display text-3xl text-foreground">Report Abuse</h1>
          <p className="mt-4 text-muted">
            PlaylistDrop runs locally on the operator&apos;s own machine and does not host or redistribute media publicly.
          </p>
          <p className="mt-3 text-muted">
            If you believe a hosted deployment of PlaylistDrop is being misused, contact the administrator of that deployment directly with the relevant URLs and timestamps.
          </p>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
