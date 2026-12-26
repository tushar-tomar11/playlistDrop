import { afterEach, describe, expect, it, vi } from "vitest";
import { API_BASE, ApiError, api } from "@/lib/api";
import { estimateAudioSize, estimateCopy } from "@/lib/estimate";
import { bitrateKbps, coerceQuality, formatLabel, qualitiesFor, qualityLabel } from "@/lib/formats";
import { clearStoredJobId, readStoredJobId, writeStoredJobId } from "@/lib/job-storage";
import { countdown, formatBytes, formatDuration } from "@/lib/time";

afterEach(() => {
  vi.restoreAllMocks();
  sessionStorage.clear();
});

describe("formats", () => {
  it("coerces invalid qualities to the first valid option for the format", () => {
    expect(qualitiesFor("mp3")).toEqual(["128", "192", "256", "320"]);
    expect(coerceQuality("mp3", "original")).toBe("128");
    expect(coerceQuality("original", "320")).toBe("original");
    expect(coerceQuality("m4a", "256")).toBe("256");
    expect(formatLabel("mp3")).toBe("MP3");
    expect(qualityLabel("mp3", "192")).toBe("192 kbps");
    expect(bitrateKbps("original", "original")).toBeNull();
    expect(bitrateKbps("mp3", "320")).toBe(320);
  });
});

describe("estimateAudioSize", () => {
  it("computes exact CBR estimate when all durations are known", () => {
    const est = estimateAudioSize([240, 240], "mp3", "320");
    expect(est.kind).toBe("exact");
    if (est.kind === "exact") {
      expect(est.bytes).toBe(19_200_000);
    }
    expect(estimateCopy(est)).toContain("CBR estimate");
  });

  it("returns range when some durations are unknown and unknown when none are known", () => {
    const range = estimateAudioSize([120, null], "mp3", "128");
    expect(range.kind).toBe("range");
    expect(estimateCopy(range)).toContain("unknown duration");

    const unk = estimateAudioSize([null, null], "original", "original");
    expect(unk.kind).toBe("unknown");
    expect(estimateCopy(unk)).toContain("unknown");
  });
});

describe("time formatting & job storage", () => {
  it("formats durations, bytes, and countdowns", () => {
    expect(formatDuration(65)).toBe("1:05");
    expect(formatDuration(3661)).toBe("1:01:01");
    expect(formatDuration(null)).toBe("—");
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(1024 * 1024)).toBe("1.0 MB");
    const now = Date.parse("2026-12-25T10:00:00Z");
    expect(countdown("2026-12-25T10:05:30Z", now)).toBe("5:30");
  });

  it("stores and clears only the job id in sessionStorage", () => {
    expect(readStoredJobId()).toBeNull();
    writeStoredJobId("job_abc123");
    expect(readStoredJobId()).toBe("job_abc123");
    clearStoredJobId();
    expect(readStoredJobId()).toBeNull();
  });
});

describe("api client", () => {
  it("sends X-Requested-With and credentials and maps structured errors", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "INVALID_URL",
            message: "Enter a valid playlist URL.",
            retryable: false,
            request_id: "req-1",
          },
        }),
        { status: 400, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api("/api/v1/playlists/resolve", { method: "POST", body: "{}" })).rejects.toThrow(
      ApiError,
    );
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.credentials).toBe("include");
    expect(new Headers(init.headers).get("X-Requested-With")).toBe("XMLHttpRequest");
  });

  it("uses the direct API URL when proxy mode is off", () => {
    expect(API_BASE).not.toBe("");
  });

  it("uses same-origin relative paths when NEXT_PUBLIC_USE_API_PROXY=true", async () => {
    vi.stubEnv("NEXT_PUBLIC_USE_API_PROXY", "true");
    vi.resetModules();
    try {
      const mod = await import("@/lib/api");
      expect(mod.API_BASE).toBe("");
      expect(mod.archiveUrl("job_1")).toBe("/api/v1/jobs/job_1/archive");
      expect(mod.trackFileUrl("job_1", "t1")).toBe("/api/v1/jobs/job_1/files/t1");

      const fetchMock = vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ session_id_public: "abc" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
      vi.stubGlobal("fetch", fetchMock);
      await mod.ensureSession();
      expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/session");
    } finally {
      vi.unstubAllEnvs();
      vi.resetModules();
    }
  });

  it("keeps the direct NEXT_PUBLIC_API_URL when proxy mode is not enabled", async () => {
    vi.stubEnv("NEXT_PUBLIC_USE_API_PROXY", "false");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "https://api.example.test");
    vi.resetModules();
    try {
      const mod = await import("@/lib/api");
      expect(mod.API_BASE).toBe("https://api.example.test");
    } finally {
      vi.unstubAllEnvs();
      vi.resetModules();
    }
  });
});
