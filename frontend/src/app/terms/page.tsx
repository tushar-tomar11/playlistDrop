import Link from "next/link";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

export default function TermsPage() {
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
          <h1 className="font-display text-3xl text-foreground">Terms of Use</h1>
          <p className="mt-4 text-muted">
            Use PlaylistDrop only with public playlists and content you are legally authorized to download.
          </p>
          <ul className="mt-4 list-disc space-y-2 pl-5 text-muted">
            <li>You are responsible for ensuring your downloads comply with applicable copyright laws and platform terms.</li>
            <li>Jobs are processed locally and automatically expire after their retention window.</li>
            <li>PlaylistDrop is provided as-is without warranty of uninterrupted third-party availability.</li>
          </ul>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
