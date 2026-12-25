import type { JobTrack } from "@/lib/types";

const FALLBACK_REASONS: Record<string, { message: string; retryable: boolean }> = {
  DOWNLOAD_FAILED: {
    message: "This track could not be downloaded from YouTube.",
    retryable: true,
  },
  TRACK_AGE_RESTRICTED: {
    message: "Age-restricted on YouTube — cannot be downloaded without signing in.",
    retryable: false,
  },
  TRACK_GEO_BLOCKED: {
    message: "Blocked in your region by the uploader or music label.",
    retryable: false,
  },
  TRACK_UNAVAILABLE: {
    message: "Private, deleted, or no longer available on YouTube.",
    retryable: false,
  },
  TRACK_COPYRIGHT_BLOCKED: {
    message: "Removed or blocked due to a copyright claim.",
    retryable: false,
  },
  TRACK_MEMBERS_ONLY: {
    message: "Restricted to channel members or YouTube Music Premium.",
    retryable: false,
  },
  TRACK_LIVE_STREAM: {
    message: "Live streams and upcoming premieres cannot be downloaded.",
    retryable: false,
  },
  JS_CHALLENGE_FAILED: {
    message: "YouTube playback signature check failed. Retry in a moment.",
    retryable: true,
  },
  FORMAT_UNAVAILABLE: {
    message: "No downloadable audio stream was offered for this track.",
    retryable: true,
  },
  NETWORK_ERROR: {
    message: "Network error interrupted the download. Try again shortly.",
    retryable: true,
  },
  SOURCE_RATE_LIMITED: {
    message: "YouTube is temporarily rate limiting requests. Try again shortly.",
    retryable: true,
  },
  TRACK_TIMEOUT: {
    message: "Downloading or converting this track timed out.",
    retryable: true,
  },
  TRACK_TOO_LONG: {
    message: "This track exceeds the maximum allowed duration.",
    retryable: false,
  },
  CONVERSION_FAILED: {
    message: "Audio conversion failed while encoding this track.",
    retryable: false,
  },
  VERIFICATION_FAILED: {
    message: "The converted audio file could not be verified.",
    retryable: false,
  },
  STORAGE_QUOTA: {
    message: "Not enough storage is available to process this job.",
    retryable: true,
  },
};

export function getTrackFailureInfo(track: JobTrack): {
  code: string;
  message: string;
  retryable: boolean;
} | null {
  const code = track.error_code ?? track.error;
  if (!code && !track.error_message) return null;
  const fallback = code ? FALLBACK_REASONS[code] : undefined;
  return {
    code: code ?? "DOWNLOAD_FAILED",
    message: track.error_message ?? fallback?.message ?? "This track could not be processed.",
    retryable:
      typeof track.error_retryable === "boolean"
        ? track.error_retryable
        : (fallback?.retryable ?? true),
  };
}
