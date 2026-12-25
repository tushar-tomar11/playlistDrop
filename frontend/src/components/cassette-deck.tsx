"use client";

import { useEffect, useState } from "react";

export type CassetteShellTheme = "saffron" | "doordarshan" | "midnight" | "chrome";

type ShellPalette = {
  id: CassetteShellTheme;
  name: string;
  subtitle: string;
  shellBg: string;
  shellBorder: string;
  labelBg: string;
  labelInk: string;
  stripe1: string;
  stripe2: string;
  stripe3: string;
  hubColor: string;
  dotColor: string;
};

const SHELL_THEMES: ShellPalette[] = [
  {
    id: "saffron",
    name: "Saffron Gold",
    subtitle: "C-90 SUPER HI-FI",
    shellBg: "#2a1b12",
    shellBorder: "#593b25",
    labelBg: "#f9eed3",
    labelInk: "#22160f",
    stripe1: "#e86a17",
    stripe2: "#d4a017",
    stripe3: "#c83e37",
    hubColor: "#f3e3bd",
    dotColor: "#e86a17",
  },
  {
    id: "doordarshan",
    name: "Doordarshan Teal",
    subtitle: "DD-88 STEREO",
    shellBg: "#13292a",
    shellBorder: "#255757",
    labelBg: "#f2f5eb",
    labelInk: "#102829",
    stripe1: "#0e7c7b",
    stripe2: "#d4a017",
    stripe3: "#e86a17",
    hubColor: "#e3f2ef",
    dotColor: "#0e7c7b",
  },
  {
    id: "midnight",
    name: "Bombay Midnight",
    subtitle: "STUDIO MASTER 90",
    shellBg: "#16141a",
    shellBorder: "#3b3446",
    labelBg: "#241e2d",
    labelInk: "#f7e7c4",
    stripe1: "#f07b28",
    stripe2: "#e5b73b",
    stripe3: "#24b3b0",
    hubColor: "#e5b73b",
    dotColor: "#f07b28",
  },
  {
    id: "chrome",
    name: "Chrome 90",
    subtitle: "CrO2 HIGH BIAS",
    shellBg: "#31343a",
    shellBorder: "#686e78",
    labelBg: "#eceef2",
    labelInk: "#1b1d22",
    stripe1: "#c83e37",
    stripe2: "#22160f",
    stripe3: "#d4a017",
    hubColor: "#ffffff",
    dotColor: "#c83e37",
  },
];

const RETRO_STATUS_LINES = [
  "Dubbing tracks onto Side A…",
  "Calibrating stereo tape heads…",
  "Aligning Dolby NR magnetic bias…",
  "Spooling high-fidelity audio ribbon…",
  "Checking reel tension & bitrate…",
  "Sealing the cassette J-card inlay…",
];

const VU_BARS = [
  { dur: "0.62s", delay: "0.00s", tone: "bg-teal" },
  { dur: "0.78s", delay: "0.08s", tone: "bg-teal" },
  { dur: "0.55s", delay: "0.14s", tone: "bg-teal" },
  { dur: "0.84s", delay: "0.04s", tone: "bg-teal" },
  { dur: "0.68s", delay: "0.18s", tone: "bg-brass" },
  { dur: "0.73s", delay: "0.11s", tone: "bg-brass" },
  { dur: "0.58s", delay: "0.22s", tone: "bg-brass" },
  { dur: "0.81s", delay: "0.06s", tone: "bg-brass" },
  { dur: "0.64s", delay: "0.16s", tone: "bg-accent" },
  { dur: "0.71s", delay: "0.09s", tone: "bg-accent" },
  { dur: "0.53s", delay: "0.20s", tone: "bg-danger" },
  { dur: "0.67s", delay: "0.03s", tone: "bg-danger" },
];

export type DeckMode = "idle" | "dubbing" | "packaging" | "jammed" | "complete" | "failed";

export function CassetteDeck({
  mode,
  completed,
  failed,
  total,
  format,
  quality,
  activeTrackTitle,
  stageLabel,
}: {
  mode: DeckMode;
  completed: number;
  failed: number;
  total: number;
  format: string;
  quality: string;
  activeTrackTitle?: string | null;
  stageLabel?: string;
}) {
  const [themeId, setThemeId] = useState<CassetteShellTheme>("saffron");
  const [lineIdx, setLineIdx] = useState(0);

  const isActive = mode === "dubbing" || mode === "packaging";
  const hasJam = mode === "jammed" || mode === "failed" || failed > 0;
  const palette = SHELL_THEMES.find((t) => t.id === themeId) ?? SHELL_THEMES[0];

  useEffect(() => {
    if (!isActive) return;
    const id = window.setInterval(() => {
      setLineIdx((prev) => (prev + 1) % RETRO_STATUS_LINES.length);
    }, 3400);
    return () => window.clearInterval(id);
  }, [isActive]);

  const progressRatio = total > 0 ? Math.min(1, (completed + failed) / total) : 0;
  const leftSpoolR = Math.round(34 - progressRatio * 12);
  const rightSpoolR = Math.round(22 + progressRatio * 12);

  const reelClass =
    mode === "failed"
      ? "animate-reel-jolt"
      : mode === "packaging"
        ? "animate-reel-spin-fast"
        : isActive
          ? "animate-reel-spin"
          : "";

  const ledLabel =
    mode === "failed"
      ? "TAPE JAM"
      : mode === "jammed"
        ? "DUBBING · JAM DETECTED"
        : mode === "packaging"
          ? "SEALING ZIP"
          : mode === "complete"
            ? failed > 0
              ? "SIDE A PARTIAL"
              : "SIDE A READY"
            : isActive
              ? "REC ● DUBBING"
              : "STANDBY";

  const statusText =
    mode === "failed"
      ? "Tape jammed — inspect failed track reasons below."
      : mode === "complete"
        ? failed > 0
          ? `Side A finished with ${failed} track jam${failed === 1 ? "" : "s"}. Ready to download or re-dub.`
          : "All tracks dubbed cleanly onto Side A. Ready for download!"
        : activeTrackTitle
          ? `Now dubbing: ${activeTrackTitle}`
          : stageLabel || RETRO_STATUS_LINES[lineIdx];

  return (
    <div
      className={`relative overflow-hidden rounded-xl border-2 border-border bg-deck-body p-4 text-deck-text shadow-lg ${
        mode === "failed" || mode === "jammed" ? "animate-tape-jam" : ""
      }`}
      data-testid="cassette-deck"
      data-deck-mode={mode}
    >
      {/* Subtle tape-jam static overlay when any failure occurs */}
      {hasJam ? (
        <div
          aria-hidden
          className="animate-static-flicker pointer-events-none absolute inset-0 bg-[repeating-linear-gradient(0deg,rgba(239,91,83,0.14)_0px,rgba(239,91,83,0.14)_1px,transparent_1px,transparent_4px)]"
        />
      ) : null}

      {/* Top deck bezel & LED readout */}
      <div className="relative z-10 flex flex-wrap items-center justify-between gap-2 border-b border-white/10 pb-3">
        <div className="flex items-center gap-2">
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full ${
              mode === "failed"
                ? "bg-danger shadow-[0_0_8px_#ef5b53]"
                : isActive
                  ? "animate-rec-blink bg-danger shadow-[0_0_8px_#ef5b53]"
                  : mode === "complete"
                    ? "bg-teal shadow-[0_0_8px_#24b3b0]"
                    : "bg-brass"
            }`}
            aria-hidden
          />
          <span className="font-mono text-xs font-semibold tracking-widest text-brass uppercase">
            {ledLabel}
          </span>
        </div>

        <div className="led-screen flex items-center gap-3 rounded px-3 py-1 font-mono text-xs">
          <span className="text-teal">
            SIDE A · {String(completed).padStart(2, "0")}/{String(total).padStart(2, "0")}
          </span>
          <span className="text-white/30">|</span>
          <span className="text-brass uppercase">
            {format} · {quality}
          </span>
        </div>
      </div>

      {/* Main Cassette SVG + Analog VU Meter */}
      <div className="relative z-10 mt-4 grid gap-4 md:grid-cols-[1.35fr_0.65fr] md:items-center">
        {/* Authentic 1980s-90s Indian Cassette Shell */}
        <svg
          viewBox="0 0 360 220"
          className="mx-auto w-full max-w-[380px] drop-shadow-[0_8px_16px_rgba(0,0,0,0.45)]"
          role="img"
          aria-label={`Retro Indian cassette shell in ${palette.name} theme, ${ledLabel}`}
        >
          {/* Outer cassette body */}
          <rect
            x="8"
            y="8"
            width="344"
            height="204"
            rx="16"
            fill={palette.shellBg}
            stroke={palette.shellBorder}
            strokeWidth="3"
          />
          {/* Corner screws */}
          {[
            [24, 24],
            [336, 24],
            [24, 196],
            [336, 196],
          ].map(([cx, cy]) => (
            <g key={`${cx}-${cy}`}>
              <circle cx={cx} cy={cy} r="5" fill="#110d0a" stroke="#7c6d5d" strokeWidth="1" />
              <line x1={cx - 3} y1={cy} x2={cx + 3} y2={cy} stroke="#7c6d5d" strokeWidth="1" />
            </g>
          ))}

          {/* Printed J-card sticker label */}
          <rect x="28" y="24" width="304" height="122" rx="8" fill={palette.labelBg} />
          {/* Iconic retro Indian tri-band stripes */}
          <rect x="28" y="24" width="304" height="10" rx="2" fill={palette.stripe1} />
          <rect x="28" y="34" width="304" height="6" fill={palette.stripe2} />
          <rect x="28" y="40" width="304" height="4" fill={palette.stripe3} />

          {/* Label typography */}
          <text
            x="40"
            y="60"
            fill={palette.labelInk}
            fontSize="11"
            fontWeight="700"
            fontFamily="monospace"
            letterSpacing="1.2"
          >
            PLAYLISTDROP · {palette.subtitle}
          </text>
          <text
            x="320"
            y="60"
            textAnchor="end"
            fill={palette.stripe1}
            fontSize="11"
            fontWeight="700"
            fontFamily="monospace"
          >
            SIDE A
          </text>

          {/* Center tape window */}
          <rect
            x="64"
            y="72"
            width="232"
            height="62"
            rx="10"
            fill="#14110f"
            stroke="#594a3c"
            strokeWidth="2"
          />

          {/* Magnetic tape ribbon between reels */}
          <line x1="115" y1="103" x2="245" y2="103" stroke="#3b2619" strokeWidth="10" />

          {/* Left Tape Spool + Spinning Hub */}
          <circle cx="115" cy="103" r={leftSpoolR} fill="#2b1b12" stroke="#4d3221" strokeWidth="1.5" />
          <g className={reelClass}>
            <circle cx="115" cy="103" r="14" fill={palette.hubColor} stroke="#22160f" strokeWidth="2" />
            <circle cx="115" cy="103" r="5" fill="#14110f" />
            {[0, 60, 120, 180, 240, 300].map((deg) => (
              <rect
                key={deg}
                x="113.5"
                y="91"
                width="3"
                height="5"
                rx="1"
                fill="#22160f"
                transform={`rotate(${deg} 115 103)`}
              />
            ))}
          </g>

          {/* Right Tape Spool + Spinning Hub */}
          <circle cx="245" cy="103" r={rightSpoolR} fill="#2b1b12" stroke="#4d3221" strokeWidth="1.5" />
          <g className={reelClass}>
            <circle cx="245" cy="103" r="14" fill={palette.hubColor} stroke="#22160f" strokeWidth="2" />
            <circle cx="245" cy="103" r="5" fill="#14110f" />
            {[0, 60, 120, 180, 240, 300].map((deg) => (
              <rect
                key={deg}
                x="243.5"
                y="91"
                width="3"
                height="5"
                rx="1"
                fill="#22160f"
                transform={`rotate(${deg} 245 103)`}
              />
            ))}
          </g>

          {/* Center window scale ticks */}
          <rect x="148" y="88" width="64" height="30" rx="4" fill="#1d1815" stroke="#4c4138" strokeWidth="1" />
          <line x1="158" y1="103" x2="202" y2="103" stroke="#857565" strokeWidth="1" strokeDasharray="3 3" />
          <text
            x="180"
            y="101"
            textAnchor="middle"
            fill={hasJam ? "#ef5b53" : "#e5b73b"}
            fontSize="9"
            fontFamily="monospace"
            fontWeight="700"
          >
            {hasJam ? "JAM!" : `${Math.round(progressRatio * 100)}%`}
          </text>

          {/* Bottom trapezoid capstan bridge */}
          <path
            d="M 86 212 L 102 166 L 258 166 L 274 212 Z"
            fill="#1a1410"
            stroke={palette.shellBorder}
            strokeWidth="2"
          />
          <circle cx="128" cy="190" r="6" fill="#0d0a08" stroke="#66584a" strokeWidth="1.5" />
          <circle cx="232" cy="190" r="6" fill="#0d0a08" stroke="#66584a" strokeWidth="1.5" />
          <rect x="166" y="182" width="28" height="14" rx="3" fill="#0d0a08" stroke="#66584a" strokeWidth="1" />
        </svg>

        {/* Right column: Analog VU Meter + Live Status + Shell Switcher */}
        <div className="flex flex-col gap-3">
          {/* Analog VU Meter */}
          <div className="led-screen rounded-lg p-3">
            <div className="mb-2 flex items-center justify-between font-mono text-[10px] tracking-wider text-white/60 uppercase">
              <span>VU METER (dB)</span>
              <span className={hasJam ? "text-danger" : "text-teal"}>
                {hasJam ? "PEAK OVERLOAD" : isActive ? "DOLBY NR ON" : "READY"}
              </span>
            </div>
            <div className="flex h-14 items-end gap-1.5" aria-hidden>
              {VU_BARS.map((bar, i) => (
                <div
                  key={i}
                  className="flex h-full flex-1 items-end rounded-t bg-white/5"
                >
                  <div
                    className={`w-full rounded-t ${
                      mode === "failed" ? "bg-danger" : bar.tone
                    } ${isActive ? "animate-vu-bar" : ""}`}
                    style={
                      {
                        height: isActive
                          ? "100%"
                          : mode === "complete"
                            ? `${25 + ((i * 17) % 45)}%`
                            : mode === "failed"
                              ? `${65 + ((i * 11) % 30)}%`
                              : "18%",
                        "--vu-dur": bar.dur,
                        "--vu-delay": bar.delay,
                      } as React.CSSProperties
                    }
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Live retro status ticker */}
          <div className="rounded-lg border border-white/10 bg-black/30 px-3 py-2">
            <p className="font-mono text-xs text-brass" aria-live="polite">
              {statusText}
            </p>
          </div>

          {/* Interactive Cassette Shell Theme Switcher */}
          <div>
            <p className="mb-1.5 font-mono text-[10px] tracking-wider text-white/55 uppercase">
              Cassette Shell Style
            </p>
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Cassette shell theme">
              {SHELL_THEMES.map((t) => {
                const active = t.id === themeId;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setThemeId(t.id)}
                    aria-pressed={active}
                    className={`inline-flex items-center gap-1.5 rounded border px-2 py-1 font-mono text-[11px] transition-colors ${
                      active
                        ? "border-brass bg-brass/20 text-deck-text"
                        : "border-white/15 bg-white/5 text-white/70 hover:border-white/35 hover:text-white"
                    }`}
                  >
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: t.dotColor }}
                      aria-hidden
                    />
                    {t.name}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
