import type { JobAccepted, JobFile, JobSnapshot, PlaylistPreview } from "@/lib/types";

// When NEXT_PUBLIC_USE_API_PROXY=true, call the API on the same origin
// (/api/v1/...) and let the Next.js rewrite in next.config.ts forward it to the
// backend, so the pd_session cookie stays first-party (Safari / strict browsers).
// Otherwise call NEXT_PUBLIC_API_URL directly (local dev and tests).
export const API_BASE =
  process.env.NEXT_PUBLIC_USE_API_PROXY === "true"
    ? ""
    : (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000");

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly retryable: boolean;
  readonly requestId: string | undefined;

  constructor(
    status: number,
    code: string,
    message: string,
    retryable: boolean,
    requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.retryable = retryable;
    this.requestId = requestId;
  }
}

function userMessageForNetwork(err: unknown): ApiError {
  if (err instanceof ApiError) return err;
  if (err instanceof DOMException && err.name === "AbortError") {
    return new ApiError(0, "EXTRACTION_TIMEOUT", "The request timed out. Try again.", true);
  }
  return new ApiError(0, "SOURCE_UNAVAILABLE", "The server is unavailable. Try again shortly.", true);
}

export async function api<T>(path: string, init: RequestInit & { timeoutMs?: number } = {}): Promise<T> {
  const { timeoutMs = 30_000, signal, ...rest } = init;
  const headers = new Headers(rest.headers);
  headers.set("X-Requested-With", "XMLHttpRequest");
  if (rest.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  const onAbort = () => ctrl.abort();
  if (signal) {
    if (signal.aborted) ctrl.abort();
    else signal.addEventListener("abort", onAbort, { once: true });
  }
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...rest,
      credentials: "include",
      headers,
      signal: ctrl.signal,
    });
    if (res.status === 204) return undefined as T;
    const text = await res.text();
    let data: unknown = null;
    if (text) {
      try {
        data = JSON.parse(text) as unknown;
      } catch {
        throw new ApiError(res.status, "VALIDATION_FAILED", "The server returned an invalid response.", false);
      }
    }
    if (!res.ok) {
      const err = (data as { error?: { code?: string; message?: string; retryable?: boolean; request_id?: string } })
        ?.error;
      throw new ApiError(
        res.status,
        err?.code ?? "EXTRACTION_FAILED",
        err?.message ?? "Something went wrong.",
        Boolean(err?.retryable),
        err?.request_id,
      );
    }
    return data as T;
  } catch (err) {
    throw userMessageForNetwork(err);
  } finally {
    clearTimeout(timer);
    if (signal) signal.removeEventListener("abort", onAbort);
  }
}

export function ensureSession() {
  return api<{ session_id_public: string }>("/api/v1/session");
}

export function resolvePlaylist(url: string, signal?: AbortSignal) {
  return api<PlaylistPreview>(
    "/api/v1/playlists/resolve",
    { method: "POST", body: JSON.stringify({ url }), timeoutMs: 40_000, signal },
  );
}

export function createJob(
  body: {
    playlist_ref: string;
    entry_ids: string[];
    media_type: "audio";
    output_format: string;
    quality: string;
    include_metadata: boolean;
    authorization_confirmed: true;
  },
  idempotencyKey: string,
) {
  return api<JobAccepted>("/api/v1/jobs", {
    method: "POST",
    body: JSON.stringify(body),
    headers: { "Idempotency-Key": idempotencyKey },
  });
}

export function getJob(jobId: string, signal?: AbortSignal) {
  return api<JobSnapshot>(`/api/v1/jobs/${jobId}`, { signal, timeoutMs: 15_000 });
}

export function listJobFiles(jobId: string) {
  return api<{ files: JobFile[] }>(`/api/v1/jobs/${jobId}/files`);
}

export function cancelJob(jobId: string) {
  return api<{ status: string }>(`/api/v1/jobs/${jobId}/cancel`, { method: "POST" });
}

export function retryJob(jobId: string) {
  return api<JobAccepted>(`/api/v1/jobs/${jobId}/retry`, { method: "POST" });
}

export function deleteJob(jobId: string) {
  return api<void>(`/api/v1/jobs/${jobId}`, { method: "DELETE" });
}

export function fileUrl(path: string): string {
  if (path.startsWith("http")) return path;
  return `${API_BASE}${path}`;
}

export function archiveUrl(jobId: string): string {
  return `${API_BASE}/api/v1/jobs/${jobId}/archive`;
}

export function trackFileUrl(jobId: string, fileId: string): string {
  return `${API_BASE}/api/v1/jobs/${jobId}/files/${fileId}`;
}
