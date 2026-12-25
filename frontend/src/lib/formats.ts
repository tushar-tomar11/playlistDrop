export const AUDIO_FORMATS = ["original", "mp3", "m4a"] as const;
export type AudioFormat = (typeof AUDIO_FORMATS)[number];

export const QUALITY_BY_FORMAT: Record<AudioFormat, readonly string[]> = {
  original: ["original"],
  mp3: ["128", "192", "256", "320"],
  m4a: ["original", "128", "192", "256"],
};

export function qualitiesFor(format: AudioFormat): readonly string[] {
  return QUALITY_BY_FORMAT[format];
}

export function coerceQuality(format: AudioFormat, quality: string): string {
  const allowed = QUALITY_BY_FORMAT[format];
  return allowed.includes(quality) ? quality : allowed[0];
}

export function formatLabel(format: AudioFormat): string {
  if (format === "original") return "Original audio";
  if (format === "mp3") return "MP3";
  return "M4A";
}

export function qualityLabel(format: AudioFormat, quality: string): string {
  if (format === "original" || quality === "original") return "Original";
  return `${quality} kbps`;
}

export function bitrateKbps(format: AudioFormat, quality: string): number | null {
  if (format === "original" || quality === "original") return null;
  const n = Number(quality);
  return Number.isFinite(n) ? n : null;
}
