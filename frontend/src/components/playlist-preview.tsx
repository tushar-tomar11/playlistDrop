"use client";

import { useMemo, useState } from "react";
import { cn } from "@/lib/cn";
import { formatDuration } from "@/lib/time";
import type { PlaylistPreview, TrackPreview } from "@/lib/types";

type Filter = "all" | "available" | "unavailable";

export function PlaylistPreviewPanel({
  playlist,
  selected,
  onChangeSelected,
}: {
  playlist: PlaylistPreview;
  selected: Set<string>;
  onChangeSelected: (next: Set<string>) => void;
}) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");

  const availableIds = useMemo(
    () => playlist.tracks.filter((t) => t.availability === "available").map((t) => t.entry_id),
    [playlist.tracks],
  );

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return playlist.tracks.filter((t) => {
      if (filter === "available" && t.availability !== "available") return false;
      if (filter === "unavailable" && t.availability === "available") return false;
      if (!q) return true;
      const hay = `${t.title ?? ""} ${t.artist ?? ""} ${t.position}`.toLowerCase();
      return hay.includes(q);
    });
  }, [playlist.tracks, query, filter]);

  function toggle(track: TrackPreview) {
    if (track.availability !== "available") return;
    const next = new Set(selected);
    if (next.has(track.entry_id)) next.delete(track.entry_id);
    else next.add(track.entry_id);
    onChangeSelected(next);
  }

  return (
    <section
      className="cassette-card overflow-hidden rounded-xl"
      aria-labelledby="preview-heading"
    >
      <div className="retro-stripe h-1.5 w-full" aria-hidden />
      <div className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="font-mono text-[11px] font-semibold tracking-widest text-teal uppercase">
              Cassette J-Card · Side A Tracklist
            </p>
            <h2 id="preview-heading" className="font-display mt-0.5 text-2xl text-foreground">
              {playlist.title ?? "Untitled playlist"}
            </h2>
            <p className="mt-1 font-mono text-xs text-muted">
              {playlist.owner_name ? `${playlist.owner_name} · ` : ""}
              {playlist.total_available} available of {playlist.total_discovered}
              {playlist.total_known_duration_seconds != null
                ? ` · ${formatDuration(playlist.total_known_duration_seconds)}`
                : ""}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 font-mono text-xs font-medium text-foreground hover:border-accent"
              onClick={() => onChangeSelected(new Set(availableIds))}
            >
              Select all
            </button>
            <button
              type="button"
              className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 font-mono text-xs font-medium text-foreground hover:border-danger"
              onClick={() => onChangeSelected(new Set())}
            >
              Clear
            </button>
          </div>
        </div>

        {playlist.warnings.length > 0 ? (
          <div className="mt-3 rounded-lg border border-brass/50 bg-brass/10 px-3 py-2 text-xs text-warning">
            {playlist.warnings.join(" ")}
          </div>
        ) : null}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter tracks by title or artist…"
            aria-label="Filter tracks"
            className="h-10 min-w-[12rem] flex-1 rounded-lg border border-border bg-background px-3 text-sm"
          />
          <div className="flex rounded-lg border border-border bg-surface-elevated p-0.5 font-mono text-xs">
            {(["all", "available", "unavailable"] as const).map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFilter(f)}
                className={cn(
                  "rounded-md px-2.5 py-1.5 capitalize transition-colors",
                  filter === f
                    ? "bg-accent font-semibold text-white"
                    : "text-muted hover:text-foreground",
                )}
              >
                {f}
              </button>
            ))}
          </div>
        </div>

        <ul className="mt-4 max-h-[28rem] divide-y divide-border overflow-y-auto rounded-lg border border-border bg-background/60">
          {visible.map((t) => {
            const disabled = t.availability !== "available";
            const checked = selected.has(t.entry_id);
            return (
              <li key={t.entry_id}>
                <label
                  className={cn(
                    "flex cursor-pointer items-center gap-3 px-3.5 py-2.5 text-sm transition-colors hover:bg-surface-elevated/60",
                    disabled && "cursor-not-allowed opacity-55",
                  )}
                >
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[var(--accent)]"
                    checked={checked}
                    disabled={disabled}
                    onChange={() => toggle(t)}
                  />
                  <span className="w-7 shrink-0 font-mono text-xs text-muted">
                    {String(t.position).padStart(2, "0")}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-foreground">
                      {t.title ?? "Untitled track"}
                    </p>
                    <p className="truncate text-xs text-muted">
                      {t.artist ?? "Unknown artist"}
                      {disabled && t.availability_reason ? ` · ${t.availability_reason}` : ""}
                    </p>
                  </div>
                  <span className="shrink-0 font-mono text-xs text-muted">
                    {t.duration_seconds != null ? formatDuration(t.duration_seconds) : "—"}
                  </span>
                </label>
              </li>
            );
          })}
          {visible.length === 0 ? (
            <li className="px-4 py-6 text-center font-mono text-xs text-muted">
              No tracks match this filter.
            </li>
          ) : null}
        </ul>
      </div>
    </section>
  );
}
