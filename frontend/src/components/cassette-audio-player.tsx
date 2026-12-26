"use client";

import { Disc3, Pause, Play, Radio, SkipForward, Volume2, VolumeX } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { RetroRadioEngine } from "@/lib/retro-radio";
import type { JobTrack } from "@/lib/types";

export type AudioMode = "auto" | "radio" | "tracks";

type ReadyTrack = {
  track: JobTrack;
  position: number;
  streamUrl: string;
};

const MODE_OPTIONS: readonly { id: AudioMode; label: string }[] = [
  { id: "auto", label: "Auto" },
  { id: "radio", label: "Lo-Fi Radio" },
  { id: "tracks", label: "My Tracks" },
];

export function CassetteAudioPlayer({
  tracks,
  active = true,
}: {
  tracks: JobTrack[];
  active?: boolean;
}) {
  const [enabled, setEnabled] = useState(false);
  const [mode, setMode] = useState<AudioMode>("auto");
  const [muted, setMuted] = useState(false);
  const [volume, setVolume] = useState(0.7);
  const [currentTrackId, setCurrentTrackId] = useState<string | null>(null);
  const [playedIds, setPlayedIds] = useState<string[]>([]);

  const radioRef = useRef<RetroRadioEngine | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const readyTracks = useMemo<ReadyTrack[]>(
    () =>
      tracks
        .map((track, idx) => ({
          track,
          position: idx + 1,
          streamUrl: track.stream_url ?? "",
        }))
        .filter((item) => item.track.state === "COMPLETED" && item.streamUrl.length > 0),
    [tracks],
  );

  const activeTrack = useMemo<ReadyTrack | null>(() => {
    if (!enabled || !active || mode === "radio" || readyTracks.length === 0) {
      return null;
    }
    if (currentTrackId) {
      const pinned = readyTracks.find((item) => item.track.entry_id === currentTrackId);
      if (pinned) return pinned;
    }
    const nextUnplayed = readyTracks.find(
      (item) => !playedIds.includes(item.track.entry_id),
    );
    if (nextUnplayed) return nextUnplayed;
    if (mode === "tracks") {
      return readyTracks[0] ?? null;
    }
    return null;
  }, [active, currentTrackId, enabled, mode, playedIds, readyTracks]);

  const shouldPlayRadio = enabled && active && (mode === "radio" || (mode === "auto" && activeTrack === null));
  const effectiveVolume = muted ? 0 : volume;

  // Sync Web Audio retro lo-fi radio engine
  useEffect(() => {
    if (!shouldPlayRadio) {
      radioRef.current?.stop();
      return;
    }
    if (!radioRef.current) {
      radioRef.current = new RetroRadioEngine();
    }
    radioRef.current.setVolume(effectiveVolume);
    radioRef.current.start();
  }, [shouldPlayRadio, effectiveVolume]);

  // Sync HTML5 <audio> element for completed playlist tracks
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;

    audio.muted = muted;
    audio.volume = volume;

    if (!activeTrack) {
      if (!audio.paused) {
        audio.pause();
      }
      if (audio.getAttribute("src")) {
        audio.removeAttribute("src");
        audio.load();
      }
      return;
    }

    if (audio.getAttribute("src") !== activeTrack.streamUrl) {
      audio.src = activeTrack.streamUrl;
      audio.load();
    }

    const playPromise = audio.play();
    if (playPromise && typeof playPromise.catch === "function") {
      void playPromise.catch(() => {
        // Ignore browser autoplay rejection cleanly
      });
    }
  }, [activeTrack, muted, volume]);

  // Cleanup everything on unmount
  useEffect(() => {
    const audio = audioRef.current;
    return () => {
      radioRef.current?.stop();
      radioRef.current = null;
      if (audio) {
        if (!audio.paused) {
          audio.pause();
        }
        audio.removeAttribute("src");
      }
    };
  }, []);

  function advanceAfterTrack(entryId: string, wrapAround: boolean) {
    const nextPlayed = playedIds.includes(entryId) ? playedIds : [...playedIds, entryId];
    const currentIdx = readyTracks.findIndex((item) => item.track.entry_id === entryId);
    const afterCurrent =
      currentIdx >= 0
        ? readyTracks.slice(currentIdx + 1).find((item) => !nextPlayed.includes(item.track.entry_id))
        : undefined;
    const anyUnplayed = readyTracks.find((item) => !nextPlayed.includes(item.track.entry_id));
    const nextItem = afterCurrent ?? anyUnplayed ?? null;

    if (nextItem) {
      setPlayedIds(nextPlayed);
      setCurrentTrackId(nextItem.track.entry_id);
      return;
    }

    if (wrapAround && readyTracks.length > 0) {
      const nextWrapIdx = currentIdx >= 0 ? (currentIdx + 1) % readyTracks.length : 0;
      setPlayedIds([]);
      setCurrentTrackId(readyTracks[nextWrapIdx].track.entry_id);
      return;
    }

    setPlayedIds(nextPlayed);
    setCurrentTrackId(null);
  }

  function handleTogglePlay() {
    setEnabled((prev) => !prev);
  }

  function handleModeChange(nextMode: AudioMode) {
    setMode(nextMode);
    if (nextMode === "radio") {
      setCurrentTrackId(null);
    }
  }

  function handleNextTrack() {
    if (activeTrack) {
      advanceAfterTrack(activeTrack.track.entry_id, true);
    } else if (readyTracks.length > 0) {
      setPlayedIds([]);
      setCurrentTrackId(readyTracks[0].track.entry_id);
      if (mode === "radio") {
        setMode("auto");
      }
    }
  }

  const ledText = (() => {
    if (!enabled || !active) {
      if (readyTracks.length > 0) {
        return `DECK AUDIO · STANDBY · ${readyTracks.length} TRACK${readyTracks.length === 1 ? "" : "S"} READY TO PLAY`;
      }
      return "DECK AUDIO · STANDBY — PRESS PLAY FOR LO-FI RADIO & LIVE TRACKS";
    }
    if (activeTrack) {
      const num = String(activeTrack.position).padStart(2, "0");
      const title = activeTrack.track.title ?? activeTrack.track.entry_id;
      return `NOW PLAYING · ${num} ${title}`;
    }
    if (mode === "radio") {
      return "ON AIR · BHARAT LO-FI RADIO · FM 88.9";
    }
    if (mode === "tracks") {
      return "WAITING FOR TRACK 1 TO FINISH…";
    }
    if (readyTracks.length === 0) {
      return "ON AIR · BHARAT LO-FI RADIO (WAITING FOR TRACK 1…)";
    }
    return "ON AIR · BHARAT LO-FI RADIO (WAITING FOR NEXT TRACK…)";
  })();

  const isTrackModeActive = activeTrack !== null;

  return (
    <div
      data-testid="cassette-audio-player"
      className="rounded-xl border-2 border-border bg-surface-elevated/90 p-3.5 shadow-inner"
    >
      {/* Hidden audio element for completed playlist tracks */}
      <audio
        ref={audioRef}
        preload="auto"
        data-testid="cassette-track-audio"
        onEnded={() => {
          if (activeTrack) {
            advanceAfterTrack(activeTrack.track.entry_id, mode === "tracks");
          }
        }}
        onError={() => {
          if (activeTrack) {
            advanceAfterTrack(activeTrack.track.entry_id, false);
          }
        }}
      />

      {/* Glowing retro LED readout */}
      <div
        data-testid="audio-led-readout"
        aria-live="polite"
        className="mb-3 flex items-center gap-2.5 rounded-lg border border-teal/40 bg-[#121918] px-3 py-2 font-mono text-xs tracking-wider text-[#5eead4] shadow-inner"
      >
        <span
          className={`inline-block h-2 w-2 shrink-0 rounded-full ${
            enabled && active
              ? isTrackModeActive
                ? "animate-pulse bg-accent shadow-[0_0_8px_#e86a17]"
                : "animate-pulse bg-[#5eead4] shadow-[0_0_8px_#5eead4]"
              : "bg-muted/50"
          }`}
          aria-hidden
        />
        {isTrackModeActive ? (
          <Disc3 className="h-3.5 w-3.5 shrink-0 animate-spin text-accent" aria-hidden />
        ) : (
          <Radio className="h-3.5 w-3.5 shrink-0 text-[#5eead4]" aria-hidden />
        )}
        <span className="truncate">{ledText}</span>
      </div>

      {/* Tactile stereo controls */}
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleTogglePlay}
            className={`deck-btn inline-flex h-9 items-center gap-1.5 rounded-lg border-2 px-3 font-mono text-xs font-semibold tracking-wider uppercase transition ${
              enabled
                ? "border-accent bg-accent text-white shadow-sm"
                : "border-border bg-surface text-foreground hover:border-accent hover:text-accent"
            }`}
          >
            {enabled ? (
              <>
                <Pause className="h-3.5 w-3.5 fill-current" aria-hidden />
                <span>Pause audio</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" aria-hidden />
                <span>Listen while dubbing</span>
              </>
            )}
          </button>

          {readyTracks.length > 0 && mode !== "radio" ? (
            <button
              type="button"
              onClick={handleNextTrack}
              aria-label="Next track"
              title="Next completed track"
              className="deck-btn inline-flex h-9 items-center gap-1 rounded-lg border-2 border-border bg-surface px-2.5 font-mono text-xs font-semibold text-foreground hover:border-teal hover:text-teal"
            >
              <SkipForward className="h-3.5 w-3.5" aria-hidden />
              <span className="hidden sm:inline">Next</span>
            </button>
          ) : null}
        </div>

        {/* Mode switcher */}
        <div
          role="group"
          aria-label="Background audio mode"
          className="inline-flex rounded-lg border border-border bg-surface p-0.5"
        >
          {MODE_OPTIONS.map((opt) => {
            const selected = mode === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                aria-pressed={selected}
                onClick={() => handleModeChange(opt.id)}
                className={`rounded-md px-2.5 py-1 font-mono text-[11px] font-semibold tracking-wide transition ${
                  selected
                    ? "bg-teal text-white shadow-xs"
                    : "text-muted hover:text-foreground"
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>

        {/* Mute & Volume */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            aria-label={muted ? "Unmute audio" : "Mute audio"}
            aria-pressed={muted}
            className="deck-btn inline-flex h-9 w-9 items-center justify-center rounded-lg border-2 border-border bg-surface text-foreground hover:border-teal hover:text-teal"
          >
            {muted ? (
              <VolumeX className="h-4 w-4 text-danger" aria-hidden />
            ) : (
              <Volume2 className="h-4 w-4" aria-hidden />
            )}
          </button>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={muted ? 0 : volume}
            aria-label="Audio volume"
            onChange={(e) => {
              const nextVol = Number(e.target.value);
              setVolume(nextVol);
              if (muted && nextVol > 0) {
                setMuted(false);
              }
            }}
            className="h-1.5 w-20 cursor-pointer accent-accent sm:w-24"
          />
        </div>
      </div>
    </div>
  );
}
