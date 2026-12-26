"use client";

import { AlertTriangle, Download, Music, RotateCcw, Sparkles } from "lucide-react";
import { CassetteDeck, type DeckMode } from "@/components/cassette-deck";
import { useNow } from "@/components/processing-panel";
import { archiveUrl, trackFileUrl } from "@/lib/api";
import { getTrackFailureInfo } from "@/lib/error-reasons";
import { countdown, formatBytes } from "@/lib/time";
import type { JobFile, JobSnapshot } from "@/lib/types";

export function CompletionPanel({
  job,
  files,
  onRetry,
  onAnother,
  retrying,
}: {
  job: JobSnapshot;
  files: JobFile[];
  onRetry: () => void;
  onAnother: () => void;
  retrying: boolean;
}) {
  const now = useNow();
  const completedCount = job.tracks.filter((t) => t.state === "COMPLETED").length;
  const failedTracks = job.tracks.filter((t) => t.state === "FAILED");
  const failedCount = failedTracks.length;
  const canRetry =
    failedCount > 0 && (job.status === "PARTIALLY_COMPLETED" || job.status === "FAILED");
  const anyRetryable = failedTracks.some((t) => getTrackFailureInfo(t)?.retryable ?? true);

  const heading =
    job.status === "COMPLETED"
      ? "Download ready"
      : job.status === "PARTIALLY_COMPLETED"
        ? "Partial download ready"
        : job.status === "CANCELLED"
          ? "Download cancelled"
          : job.status === "EXPIRED"
            ? "Files expired"
            : "Download failed";

  const deckMode: DeckMode =
    job.status === "FAILED"
      ? "failed"
      : job.status === "COMPLETED" || job.status === "PARTIALLY_COMPLETED"
        ? "complete"
        : "idle";

  const remaining = job.expires_at ? countdown(job.expires_at, now) : null;

  return (
    <section
      className="cassette-card space-y-6 rounded-xl p-5"
      aria-labelledby="done-heading"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-mono text-xs font-semibold tracking-widest text-teal uppercase">
            {job.status === "COMPLETED"
              ? "Side A Dubbed Cleanly"
              : failedCount > 0
                ? "Tape Jam Report"
                : "Session Complete"}
          </p>
          <h2 id="done-heading" className="font-display mt-0.5 text-2xl text-foreground">
            {heading}
          </h2>
          <p className="mt-1 font-mono text-xs text-muted">
            {completedCount} of {job.tracks.length} tracks ready
            {failedCount ? ` · ${failedCount} failed` : ""}
            {remaining ? ` · expires in ${remaining}` : ""}
          </p>
        </div>

        <button
          type="button"
          className="deck-btn inline-flex h-10 items-center gap-2 rounded-lg border-2 border-border bg-surface-elevated px-4 font-mono text-xs font-semibold tracking-wider text-foreground uppercase hover:border-accent"
          onClick={onAnother}
        >
          <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden />
          New Cassette
        </button>
      </div>

      <CassetteDeck
        mode={deckMode}
        completed={completedCount}
        failed={failedCount}
        total={job.tracks.length}
        format={job.output_format}
        quality={job.quality}
      />

      {/* Primary actions */}
      <div className="flex flex-wrap items-center gap-3">
        {job.archive_available ? (
          <a
            href={job.archive_download_url || archiveUrl(job.job_id)}
            className="deck-btn inline-flex h-11 items-center gap-2 rounded-lg bg-accent px-5 text-sm font-semibold text-white hover:bg-accent-hover"
          >
            <Download className="h-4 w-4" aria-hidden />
            Download ZIP ({files.length || completedCount} track
            {(files.length || completedCount) === 1 ? "" : "s"})
          </a>
        ) : null}

        {canRetry ? (
          <button
            type="button"
            className="deck-btn inline-flex h-11 items-center gap-2 rounded-lg border-2 border-accent bg-surface-elevated px-4 text-sm font-semibold text-accent hover:bg-accent hover:text-white disabled:opacity-50"
            onClick={onRetry}
            disabled={retrying}
          >
            <RotateCcw className="h-4 w-4" aria-hidden />
            {retrying ? "Re-dubbing…" : "Retry failed tracks"}
          </button>
        ) : null}
      </div>

      {/* Dedicated Failed Tracks Breakdown with human-readable reasons */}
      {failedTracks.length > 0 ? (
        <div
          role="alert"
          className="rounded-xl border-2 border-danger/50 bg-danger/10 p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 font-mono text-xs font-semibold tracking-wider text-danger uppercase">
              <AlertTriangle className="h-4 w-4" aria-hidden />
              Failed Tracks ({failedTracks.length}) — Why they failed
            </h3>
            {!anyRetryable ? (
              <span className="rounded bg-danger/20 px-2 py-0.5 font-mono text-[10px] font-semibold text-danger uppercase">
                Source restricted
              </span>
            ) : null}
          </div>
          <ul className="mt-3 divide-y divide-danger/20">
            {failedTracks.map((t) => {
              const info = getTrackFailureInfo(t);
              return (
                <li key={t.entry_id} className="py-2.5 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-foreground">
                      {t.title ?? t.entry_id}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {info ? (
                        <span
                          className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${
                            info.retryable
                              ? "bg-brass/25 text-warning"
                              : "bg-danger/20 text-danger"
                          }`}
                        >
                          {info.retryable ? "Retryable" : "Unavailable"}
                        </span>
                      ) : null}
                      {info?.code ? (
                        <span className="rounded bg-black/10 px-1.5 py-0.5 font-mono text-[10px] text-muted dark:bg-white/10">
                          {info.code}
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-danger">
                    {info?.message ?? "This track could not be processed."}
                  </p>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {/* Individual tracks list */}
      {files.length > 0 ? (
        <div>
          <h3 className="mb-2 font-mono text-xs font-semibold tracking-wider text-muted uppercase">
            Side A Tracklist · Individual Files
          </h3>
          <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-background/50">
            {files.map((f) => (
              <li
                key={f.file_id}
                className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-2.5 text-sm"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <Music className="h-4 w-4 shrink-0 text-teal" aria-hidden />
                  <span className="truncate font-medium">{f.display_name}</span>
                </div>
                <div className="flex items-center gap-3">
                  {f.size_bytes != null ? (
                    <span className="font-mono text-xs text-muted">
                      {formatBytes(f.size_bytes)}
                    </span>
                  ) : null}
                  <a
                    href={trackFileUrl(job.job_id, f.file_id)}
                    className="rounded border border-border bg-surface px-2.5 py-1 font-mono text-xs font-medium text-teal hover:border-teal hover:bg-teal/10"
                  >
                    Save
                  </a>
                </div>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
