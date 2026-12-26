"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ClipboardPaste, Disc3, Play, Sparkles } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { CassetteDeck } from "@/components/cassette-deck";
import { CompletionPanel } from "@/components/completion-panel";
import { DownloadConfig } from "@/components/download-config";
import { ErrorBanner } from "@/components/error-banner";
import { PlaylistPreviewPanel } from "@/components/playlist-preview";
import { ProcessingPanel } from "@/components/processing-panel";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import {
  API_BASE,
  ApiError,
  cancelJob,
  createJob,
  ensureSession,
  getJob,
  listJobFiles,
  resolvePlaylist,
  retryJob,
} from "@/lib/api";
import { coerceQuality, type AudioFormat } from "@/lib/formats";
import {
  clearStoredJobId,
  readOrCreateIdempotencyKey,
  readStoredJobId,
  rotateIdempotencyKey,
  subscribeJobStore,
  writeStoredJobId,
} from "@/lib/job-storage";
import type { JobSnapshot, PlaylistPreview } from "@/lib/types";

const TERMINAL = new Set(["COMPLETED", "PARTIALLY_COMPLETED", "FAILED", "CANCELLED", "EXPIRED"]);

type Step = "landing" | "preview" | "processing" | "complete";

export function DropApp() {
  const [url, setUrl] = useState("");
  const [step, setStep] = useState<Step>("landing");
  const [playlist, setPlaylist] = useState<PlaylistPreview | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [format, setFormat] = useState<AudioFormat>("mp3");
  const [quality, setQuality] = useState("192");
  const [includeMetadata, setIncludeMetadata] = useState(true);
  const [authorized, setAuthorized] = useState(false);
  const restoredJobId = useSyncExternalStore(subscribeJobStore, readStoredJobId, () => null);
  const [jobIdOverride, setJobIdOverride] = useState<string | null | undefined>(undefined);
  const jobId = jobIdOverride === undefined ? restoredJobId : jobIdOverride;
  const [job, setJob] = useState<JobSnapshot | null>(null);
  const [connection, setConnection] = useState<"sse" | "poll" | "offline">("poll");
  const [banner, setBanner] = useState<unknown>(null);
  const [sessionPending, setSessionPending] = useState(true);
  const [wakingUp, setWakingUp] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    void ensureSession()
      .catch(() => {
        setBanner(new Error("Could not start a session. Is the API running on port 8000?"));
      })
      .finally(() => {
        setSessionPending(false);
        setWakingUp(false);
      });
  }, []);

  const resolveMut = useMutation({
    mutationFn: (value: string) => resolvePlaylist(value.trim()),
    onSuccess: (data) => {
      setBanner(null);
      setPlaylist(data);
      setSelected(
        new Set(data.tracks.filter((t) => t.availability === "available").map((t) => t.entry_id)),
      );
      setAuthorized(false);
      setStep("preview");
    },
    onError: (err) => setBanner(err),
  });

  const startMut = useMutation({
    mutationFn: async () => {
      if (!playlist) throw new Error("Fetch a playlist first.");
      const key = readOrCreateIdempotencyKey();
      return createJob(
        {
          playlist_ref: playlist.playlist_ref,
          entry_ids: [...selected],
          media_type: "audio",
          output_format: format,
          quality: coerceQuality(format, quality),
          include_metadata: includeMetadata,
          authorization_confirmed: true,
        },
        key,
      );
    },
    onSuccess: (data) => {
      setBanner(null);
      writeStoredJobId(data.job_id);
      setJobIdOverride(data.job_id);
      setStep("processing");
    },
    onError: (err) => setBanner(err),
  });

  const cancelMut = useMutation({
    mutationFn: () => cancelJob(jobId!),
    onError: (err) => setBanner(err),
  });

  const retryMut = useMutation({
    mutationFn: () => retryJob(jobId!),
    onSuccess: () => {
      rotateIdempotencyKey();
      setStep("processing");
    },
    onError: (err) => setBanner(err),
  });

  const filesQuery = useQuery({
    queryKey: ["files", jobId, job?.status],
    queryFn: () => listJobFiles(jobId!),
    enabled: Boolean(jobId && job && (job.archive_available || job.status === "FAILED")),
  });

  const applySnapshot = useCallback((snap: JobSnapshot) => {
    setJob(snap);
    if (TERMINAL.has(snap.status)) {
      setStep("complete");
    } else {
      setStep("processing");
    }
  }, []);

  useEffect(() => {
    if (!jobId || step === "preview") return;
    let cancelled = false;
    let pollTimer: number | undefined;

    function expireJob() {
      clearStoredJobId();
      setJobIdOverride(null);
      setJob(null);
      setStep("landing");
      setBanner(new Error("This job is gone. The API may have restarted, or the files expired."));
    }

    function startPoll() {
      setConnection("poll");
      const tick = async () => {
        try {
          const snap = await getJob(jobId!);
          if (cancelled) return;
          applySnapshot(snap);
          setConnection("poll");
          if (TERMINAL.has(snap.status)) return;
          pollTimer = window.setTimeout(() => void tick(), 2000 + Math.floor(Math.random() * 400));
        } catch (err) {
          if (cancelled) return;
          if (err instanceof ApiError && (err.code === "NOT_FOUND" || err.status === 404)) {
            expireJob();
            return;
          }
          setConnection("offline");
          pollTimer = window.setTimeout(() => void tick(), 3000);
        }
      };
      void tick();
    }

    try {
      const es = new EventSource(`${API_BASE}/api/v1/jobs/${jobId}/events`, { withCredentials: true });
      esRef.current = es;
      es.addEventListener("snapshot", (ev) => {
        try {
          applySnapshot(JSON.parse(ev.data) as JobSnapshot);
          setConnection("sse");
        } catch {
          /* ignore bad event */
        }
      });
      es.addEventListener("terminal", (ev) => {
        try {
          applySnapshot(JSON.parse(ev.data) as JobSnapshot);
        } catch {
          /* ignore */
        }
        es.close();
      });
      es.onerror = () => {
        es.close();
        if (!cancelled) startPoll();
      };
    } catch {
      startPoll();
    }

    return () => {
      cancelled = true;
      esRef.current?.close();
      if (pollTimer) window.clearTimeout(pollTimer);
    };
  }, [jobId, step, applySnapshot]);

  const selectedTracks = useMemo(() => {
    if (!playlist) return [];
    return playlist.tracks.filter((t) => selected.has(t.entry_id) && t.availability === "available");
  }, [playlist, selected]);

  const isSlowRequest = resolveMut.isPending || sessionPending;
  useEffect(() => {
    if (!isSlowRequest) return;
    const timer = window.setTimeout(() => setWakingUp(true), 4000);
    return () => window.clearTimeout(timer);
  }, [isSlowRequest]);
  const showWakingUp = wakingUp && isSlowRequest;

  const view: Step = jobId && step === "landing" ? "processing" : step;

  function reset() {
    clearStoredJobId();
    rotateIdempotencyKey();
    setJobIdOverride(null);
    setJob(null);
    setPlaylist(null);
    setSelected(new Set());
    setAuthorized(false);
    setStep("landing");
    setBanner(null);
  }

  async function paste() {
    try {
      const text = await navigator.clipboard.readText();
      if (text) setUrl(text.trim());
    } catch {
      setBanner(new Error("Clipboard access was denied. Paste with Ctrl+V instead."));
    }
  }

  return (
    <div className="flex min-h-full flex-1 flex-col">
      <SiteHeader />
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:py-10">
        {banner ? (
          <div className="mb-6">
            <ErrorBanner error={banner} />
          </div>
        ) : null}

        {showWakingUp ? (
          <div
            role="status"
            aria-live="polite"
            data-testid="cold-start-notice"
            className="mb-6 flex items-center gap-3 rounded-xl border-2 border-accent/40 bg-surface-elevated px-4 py-3 font-mono text-xs text-foreground shadow-sm"
          >
            <Disc3 className="h-4 w-4 shrink-0 animate-spin text-accent" aria-hidden />
            <span>
              Warming up the tape deck — the free server wakes in ~30–50s after being idle…
            </span>
          </div>
        ) : null}

        {view === "landing" ? (
          <Landing
            url={url}
            onUrl={setUrl}
            onPaste={() => void paste()}
            onFetch={() => {
              setBanner(null);
              setWakingUp(false);
              resolveMut.mutate(url);
            }}
            loading={resolveMut.isPending}
          />
        ) : null}

        {view === "preview" && playlist ? (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
            <PlaylistPreviewPanel playlist={playlist} selected={selected} onChangeSelected={setSelected} />
            <DownloadConfig
              selectedTracks={selectedTracks}
              format={format}
              quality={quality}
              includeMetadata={includeMetadata}
              authorized={authorized}
              busy={startMut.isPending}
              onFormat={setFormat}
              onQuality={setQuality}
              onMetadata={setIncludeMetadata}
              onAuthorized={setAuthorized}
              onStart={() => startMut.mutate()}
            />
          </div>
        ) : null}

        {view === "processing" && job ? (
          <ProcessingPanel
            job={job}
            connection={connection}
            cancelling={cancelMut.isPending}
            onCancel={() => cancelMut.mutate()}
          />
        ) : null}

        {view === "processing" && jobId && !job ? (
          <div className="cassette-card flex items-center gap-3 rounded-xl p-5" role="status">
            <Disc3 className="h-5 w-5 animate-spin text-accent" aria-hidden />
            <p className="font-mono text-sm text-muted">Rewinding &amp; restoring your cassette session…</p>
          </div>
        ) : null}

        {view === "complete" && job ? (
          <CompletionPanel
            job={job}
            files={filesQuery.data?.files ?? []}
            retrying={retryMut.isPending}
            onRetry={() => retryMut.mutate()}
            onAnother={reset}
          />
        ) : null}
      </main>
      <SiteFooter />
    </div>
  );
}

function Landing({
  url,
  onUrl,
  onPaste,
  onFetch,
  loading,
}: {
  url: string;
  onUrl: (v: string) => void;
  onPaste: () => void;
  onFetch: () => void;
  loading: boolean;
}) {
  return (
    <div className="space-y-8">
      {/* Hero J-Card Banner */}
      <section className="cassette-card overflow-hidden rounded-2xl">
        <div className="retro-stripe h-2 w-full" aria-hidden />
        <div className="p-6 sm:p-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-border bg-surface-elevated px-3 py-1 font-mono text-xs font-semibold tracking-wider text-teal uppercase">
            <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden />
            1980s–90s Retro Indian Cassette Deck · Stereo C-90
          </div>
          <h1 className="font-display mt-4 max-w-2xl text-4xl leading-tight tracking-wide text-foreground sm:text-5xl">
            One Link. Every Track. Dubbed to Tape.
          </h1>
          <p className="mt-3 max-w-xl text-base text-muted">
            Paste any public YouTube or YouTube Music playlist, pick your favorite tracks onto Side A,
            and dub the whole cassette into clean MP3, M4A, or original audio — bundled in one ZIP.
          </p>

          <form
            className="mt-7 flex flex-col gap-3 sm:flex-row"
            onSubmit={(e) => {
              e.preventDefault();
              onFetch();
            }}
          >
            <label className="sr-only" htmlFor="playlist-url">
              Playlist URL
            </label>
            <input
              id="playlist-url"
              value={url}
              onChange={(e) => onUrl(e.target.value)}
              placeholder="https://music.youtube.com/playlist?list=…"
              autoComplete="off"
              className="h-12 flex-1 rounded-lg border-2 border-border bg-background px-4 font-mono text-sm text-foreground placeholder:text-muted/70 focus:border-accent"
              required
            />
            <button
              type="button"
              onClick={onPaste}
              className="deck-btn inline-flex h-12 items-center justify-center gap-2 rounded-lg border-2 border-border bg-surface-elevated px-4 font-mono text-xs font-semibold tracking-wider text-foreground uppercase hover:border-teal"
            >
              <ClipboardPaste className="h-4 w-4 text-teal" aria-hidden />
              Paste
            </button>
            <button
              type="submit"
              disabled={loading || !url.trim()}
              className="deck-btn inline-flex h-12 items-center justify-center gap-2 rounded-lg bg-accent px-6 text-sm font-semibold text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Play className="h-4 w-4 fill-current" aria-hidden />
              {loading ? "Loading tape…" : "Fetch playlist"}
            </button>
          </form>
        </div>
      </section>

      {/* Interactive preview cassette deck on landing */}
      <CassetteDeck
        mode={loading ? "dubbing" : "idle"}
        completed={0}
        failed={0}
        total={0}
        format="mp3"
        quality="192"
        stageLabel={
          loading
            ? "Scanning playlist J-card & tracklist…"
            : "Insert a playlist link above — try switching cassette shells!"
        }
      />

      {/* 3-step cassette inlay strip */}
      <dl className="grid gap-4 sm:grid-cols-3">
        {[
          {
            num: "01",
            title: "Load the Playlist",
            desc: "Drop a public YouTube or YouTube Music link. We read every track onto a crisp J-card.",
          },
          {
            num: "02",
            title: "Pick Your Side A",
            desc: "Filter, select tracks, and choose MP3, M4A, or original studio stream with tags.",
          },
          {
            num: "03",
            title: "Dub & Download ZIP",
            desc: "Watch live tape reels & VU meters, see exact reasons if any track jams, and grab one ZIP.",
          },
        ].map((stepItem) => (
          <div key={stepItem.num} className="cassette-card rounded-xl p-4">
            <dt className="flex items-center gap-2 font-semibold text-foreground">
              <span className="rounded bg-accent/15 px-2 py-0.5 font-mono text-xs font-semibold text-accent">
                {stepItem.num}
              </span>
              {stepItem.title}
            </dt>
            <dd className="mt-2 text-sm text-muted">{stepItem.desc}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
