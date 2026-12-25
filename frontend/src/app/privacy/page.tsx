import Link from "next/link";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";

export default function PrivacyPage() {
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
          <h1 className="font-display text-3xl text-foreground">Privacy</h1>
          <p className="mt-4 text-muted">
            PlaylistDrop is designed to run on a machine you control. It does not create user accounts.
          </p>
          <ul className="mt-4 list-disc space-y-2 pl-5 text-muted">
            <li>An anonymous session cookie named pd_session identifies your jobs in memory only.</li>
            <li>Playlist URLs you submit are sent to the local API so it can fetch public metadata.</li>
            <li>Temporary audio files live on disk until they expire or the process is stopped.</li>
            <li>Job IDs may be stored in your browser sessionStorage so a refresh can resume the current job.</li>
            <li>There is no analytics, advertising, or third-party account linking in this version.</li>
          </ul>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
