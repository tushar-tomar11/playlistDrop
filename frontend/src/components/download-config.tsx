"use client";

import { Disc3 } from "lucide-react";
import { estimateAudioSize, estimateCopy } from "@/lib/estimate";
import { coerceQuality, formatLabel, qualitiesFor, qualityLabel, type AudioFormat } from "@/lib/formats";
import type { TrackPreview } from "@/lib/types";

export function DownloadConfig({
  selectedTracks,
  format,
  quality,
  includeMetadata,
  authorized,
  busy,
  onFormat,
  onQuality,
  onMetadata,
  onAuthorized,
  onStart,
}: {
  selectedTracks: TrackPreview[];
  format: AudioFormat;
  quality: string;
  includeMetadata: boolean;
  authorized: boolean;
  busy: boolean;
  onFormat: (f: AudioFormat) => void;
  onQuality: (q: string) => void;
  onMetadata: (v: boolean) => void;
  onAuthorized: (v: boolean) => void;
  onStart: () => void;
}) {
  const qualities = qualitiesFor(format);
  const estimate = estimateAudioSize(
    selectedTracks.map((t) => t.duration_seconds),
    format,
    quality,
  );

  return (
    <section
      className="cassette-card h-fit overflow-hidden rounded-xl"
      aria-labelledby="config-heading"
    >
      <div className="bg-deck-body px-4 py-3 text-deck-text">
        <p className="font-mono text-[10px] tracking-widest text-brass uppercase">
          Stereo Deck Controls
        </p>
        <h2 id="config-heading" className="font-display text-xl">
          Download settings
        </h2>
      </div>

      <div className="p-4">
        <fieldset>
          <legend className="font-mono text-xs font-semibold tracking-wider text-muted uppercase">
            Media type
          </legend>
          <div className="mt-2 flex gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-md border border-teal/40 bg-teal/10 px-3 py-1.5 font-mono text-xs font-semibold text-teal">
              <Disc3 className="h-3.5 w-3.5" aria-hidden />
              Stereo Audio
            </span>
          </div>
        </fieldset>

        <div className="mt-4 space-y-3">
          <label className="block text-sm">
            <span className="font-mono text-xs font-semibold tracking-wider text-muted uppercase">
              Format
            </span>
            <select
              className="mt-1 h-10 w-full rounded-lg border border-border bg-background px-3 font-mono text-sm"
              value={format}
              onChange={(e) => {
                const next = e.target.value as AudioFormat;
                onFormat(next);
                onQuality(coerceQuality(next, quality));
              }}
            >
              {(["original", "mp3", "m4a"] as const).map((f) => (
                <option key={f} value={f}>
                  {formatLabel(f)}
                </option>
              ))}
            </select>
          </label>

          <label className="block text-sm">
            <span className="font-mono text-xs font-semibold tracking-wider text-muted uppercase">
              Quality
            </span>
            <select
              className="mt-1 h-10 w-full rounded-lg border border-border bg-background px-3 font-mono text-sm"
              value={quality}
              onChange={(e) => onQuality(e.target.value)}
            >
              {qualities.map((q) => (
                <option key={q} value={q}>
                  {qualityLabel(format, q)}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="mt-4 flex items-center gap-2.5 text-sm">
          <input
            type="checkbox"
            className="h-4 w-4 accent-[var(--accent)]"
            checked={includeMetadata}
            onChange={(e) => onMetadata(e.target.checked)}
          />
          <span>Write title &amp; artist tags when supported</span>
        </label>

        <div className="mt-4 rounded-lg border border-border bg-surface-elevated px-3 py-2.5 font-mono text-xs text-muted">
          <strong className="text-foreground">
            {selectedTracks.length} track{selectedTracks.length === 1 ? "" : "s"}
          </strong>{" "}
          selected. {estimateCopy(estimate)}
        </div>

        <label className="mt-4 flex items-start gap-2.5 text-xs leading-5 text-muted">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 accent-[var(--accent)]"
            checked={authorized}
            onChange={(e) => onAuthorized(e.target.checked)}
          />
          <span>
            I confirm I am authorized to download this content and will use PlaylistDrop only for that purpose.
          </span>
        </label>

        <button
          type="button"
          className="deck-btn mt-5 h-11 w-full rounded-lg bg-accent text-sm font-semibold text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
          disabled={busy || !authorized || selectedTracks.length === 0}
          onClick={onStart}
        >
          {busy ? "Starting…" : "Start download"}
        </button>
      </div>
    </section>
  );
}
