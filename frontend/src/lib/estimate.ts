import { bitrateKbps, type AudioFormat } from "@/lib/formats";
import { formatBytes } from "@/lib/time";

export type SizeEstimate =
  | { kind: "exact"; bytes: number; unknownCount: number }
  | { kind: "range"; bytes: number; unknownCount: number }
  | { kind: "unknown"; unknownCount: number };

export function estimateAudioSize(
  durations: Array<number | null | undefined>,
  format: AudioFormat,
  quality: string,
): SizeEstimate {
  const known = durations.filter((d): d is number => typeof d === "number" && d >= 0);
  const unknownCount = durations.length - known.length;
  const kbps = bitrateKbps(format, quality);
  if (kbps == null) {
    return unknownCount === durations.length
      ? { kind: "unknown", unknownCount }
      : { kind: "range", bytes: known.reduce((a, d) => a + d, 0) * 16_000, unknownCount };
  }
  const bytes = known.reduce((sum, d) => sum + Math.round((d * kbps * 1000) / 8), 0);
  if (unknownCount === 0) return { kind: "exact", bytes, unknownCount };
  if (known.length === 0) return { kind: "unknown", unknownCount };
  return { kind: "range", bytes, unknownCount };
}

export function estimateCopy(estimate: SizeEstimate): string {
  if (estimate.kind === "unknown") {
    return "Size unknown until processing (original audio or missing durations).";
  }
  if (estimate.kind === "exact") {
    return `About ${formatBytes(estimate.bytes)} (CBR estimate).`;
  }
  const unknown =
    estimate.unknownCount > 0
      ? ` ${estimate.unknownCount} track${estimate.unknownCount === 1 ? "" : "s"} have unknown duration.`
      : " Original audio size is a rough lower bound.";
  return `At least ${formatBytes(estimate.bytes)}.${unknown} Estimate only.`;
}
