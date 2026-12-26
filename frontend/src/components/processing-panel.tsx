"use client";

import { AlertTriangle, Radio, Square } from "lucide-react";
import { useEffect, useState } from "react";
import { CassetteAudioPlayer } from "@/components/cassette-audio-player";
import { CassetteDeck, type DeckMode } from "@/components/cassette-deck";
import { getTrackFailureInfo } from "@/lib/error-reasons";
import { formatDuration } from "@/lib/time";
import type { JobSnapshot } from "@/lib/types";

const TERMINAL = new Set(["COMPLETED", "PARTIALLY_COMPLETED", "FAILED", "CANCELLED", "EXPIRED"]);

export function ProcessingPanel({
  job,
  connection,
  onCancel,
  cancelling,
}: {
  job: JobSnapshot;
  connection: "sse" | "poll" | "offline";
  onCancel: () => void;
  cancelling: boolean;
}) {
  const tracks = job.tracks;
  const done = tracks.filter((t) => t.state === "COMPLETED").length;
  const failedTracks = tracks.filter((t) => t.state === "FAILED");
  const failed = failedTracks.length;
  const total = tracks.length || 1;
  const canCancel = !TERMINAL.has(job.status) && job.status !== "CANCEL_REQUESTED";

  const activeTrack = tracks.find(
    (t) => t.state === "DOWNLOADING" || t.state === "CONVERTING",
  );

  const deckMode: DeckMode =
    job.status === "PACKAGING"
      ? "packaging"
      : failed > 0
        ? "jammed"
        : "dubbing";

  const pct = Math.round(((done + failed) / total) * 100);

  return (
    <section
      className="cassette-card space-y-5 rounded-xl p-5"
      aria-labelledby="proc-heading"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-mono text-xs font-semibold tracking-widest text-teal uppercase">
            Hi-Fi Stereo Dubbing Deck
          </p>
          <h2 id="proc-heading" className="font-display mt-0.5 text-2xl text-foreground">
            Processing
          </h2>
          <p className="mt-1 flex items-center gap-2 font-mono text-xs text-muted">
            <Radio className="h-3.5 w-3.5 text-accent" aria-hidden />
            <span>
              Stage: {job.stage.replaceAll("_", " ")} · {connectionLabel(connection)}
            </span>
          </p>
        </div>
        {canCancel ? (
          <button
            type="button"
            className="deck-btn inline-flex h-10 items-center gap-2 rounded-lg border-2 border-border bg-surface-elevated px-4 font-mono text-xs font-semibold tracking-wider text-foreground uppercase hover:border-danger hover:text-danger disabled:opacity-50"
            onClick={onCancel}
            disabled={cancelling}
          >
            <Square className="h-3.5 w-3.5 fill-current" aria-hidden />
            {cancelling ? "Cancelling…" : "Cancel"}
          </button>
        ) : null}
      </div>

      {/* Animated 1980s-90s Retro Indian Cassette Deck */}
      <CassetteDeck
        mode={deckMode}
        completed={done}
        failed={failed}
        total={tracks.length}
        format={job.output_format}
        quality={job.quality}
        activeTrackTitle={activeTrack?.title ?? null}
      />

      {/* Built-in Retro Indian Lo-Fi Radio + Live Completed Track Player */}
      <CassetteAudioPlayer tracks={tracks} active={!TERMINAL.has(job.status)} />

      {/* Tape progress meter */}
      <div>
        <div
          className="h-3 overflow-hidden rounded-full border border-border bg-surface-elevated"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={total}
          aria-valuenow={done}
          aria-label="Tracks completed"
        >
          <div
            className="retro-stripe h-full transition-[width] duration-300"
            style={{ width: `${Math.max(pct, done > 0 ? 4 : 0)}%` }}
          />
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-sm">
          <p className="font-medium" aria-live="polite">
            {done} of {tracks.length} completed
            {failed ? ` · ${failed} failed` : ""}
            {job.eta_seconds != null
              ? ` · about ${formatDuration(job.eta_seconds)} remaining`
              : ""}
          </p>
          <span className="font-mono text-xs text-muted">
            {job.progress != null ? `${job.progress}%` : "Dubbing…"}
          </span>
        </div>
        {job.progress == null ? (
          <p className="mt-1 text-xs text-muted">
            Percent complete is shown only when the server reports it.
          </p>
        ) : null}
      </div>

      {/* Live Tape Jam alert when any tracks have failed so far */}
      {failedTracks.length > 0 ? (
        <div
          role="alert"
          className="rounded-lg border-2 border-danger/50 bg-danger/10 p-3.5"
        >
          <div className="flex items-center gap-2 font-mono text-xs font-semibold tracking-wider text-danger uppercase">
            <AlertTriangle className="h-4 w-4" aria-hidden />
            <span>
              Tape Jam · {failedTracks.length} track{failedTracks.length === 1 ? "" : "s"} failed
            </span>
          </div>
          <ul className="mt-2 space-y-1.5 text-xs">
            {failedTracks.map((t) => {
              const info = getTrackFailureInfo(t);
              return (
                <li key={t.entry_id} className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="font-medium text-foreground">{t.title ?? t.entry_id}</span>
                  <span className="text-danger">{info?.message ?? "Track failed."}</span>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {/* Track-by-track J-card status list */}
      <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-background/50">
        {tracks.map((t, idx) => {
          const failInfo = t.state === "FAILED" ? getTrackFailureInfo(t) : null;
          return (
            <li
              key={t.entry_id}
              className="flex flex-col gap-1 px-3.5 py-2.5 text-sm sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <span className="font-mono text-xs text-muted">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <span className="truncate font-medium">{t.title ?? t.entry_id}</span>
              </div>
              <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                {failInfo ? (
                  <span className="text-xs text-danger">{failInfo.message}</span>
                ) : null}
                <span
                  className={`shrink-0 rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${statePillClass(
                    t.state,
                  )}`}
                >
                  {t.state}
                </span>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function statePillClass(state: string): string {
  switch (state) {
    case "COMPLETED":
      return "bg-teal/15 text-teal";
    case "FAILED":
      return "bg-danger/15 text-danger";
    case "DOWNLOADING":
    case "CONVERTING":
      return "bg-accent/15 text-accent";
    default:
      return "bg-surface-elevated text-muted";
  }
}

function connectionLabel(connection: "sse" | "poll" | "offline") {
  if (connection === "sse") return "live updates";
  if (connection === "poll") return "polling fallback";
  return "connection lost — retrying";
}

export function useNow(intervalMs = 1000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(id);
  }, [intervalMs]);
  return now;
}
