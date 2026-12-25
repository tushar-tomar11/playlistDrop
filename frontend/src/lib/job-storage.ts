const JOB_KEY = "pd_job_id";
const IDEM_KEY = "pd_idempotency_key";

export function readStoredJobId(): string | null {
  try {
    return sessionStorage.getItem(JOB_KEY);
  } catch {
    return null;
  }
}

function notifyJobStore() {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event("pd-job"));
  }
}

export function subscribeJobStore(onStoreChange: () => void) {
  window.addEventListener("pd-job", onStoreChange);
  window.addEventListener("storage", onStoreChange);
  return () => {
    window.removeEventListener("pd-job", onStoreChange);
    window.removeEventListener("storage", onStoreChange);
  };
}

export function writeStoredJobId(jobId: string): void {
  try {
    sessionStorage.setItem(JOB_KEY, jobId);
  } catch {
    /* ignore quota */
  }
  notifyJobStore();
}

export function clearStoredJobId(): void {
  try {
    sessionStorage.removeItem(JOB_KEY);
  } catch {
    /* ignore */
  }
  notifyJobStore();
}

export function readOrCreateIdempotencyKey(): string {
  try {
    const existing = sessionStorage.getItem(IDEM_KEY);
    if (existing) return existing;
    const next = crypto.randomUUID();
    sessionStorage.setItem(IDEM_KEY, next);
    return next;
  } catch {
    return crypto.randomUUID();
  }
}

export function rotateIdempotencyKey(): string {
  const next = crypto.randomUUID();
  try {
    sessionStorage.setItem(IDEM_KEY, next);
  } catch {
    /* ignore */
  }
  return next;
}
