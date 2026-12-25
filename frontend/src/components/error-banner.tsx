import { AlertTriangle } from "lucide-react";
import { ApiError } from "@/lib/api";

export function ErrorBanner({ error }: { error: unknown }) {
  const message =
    error instanceof ApiError
      ? error.message
      : error instanceof Error
        ? error.message
        : "Something went wrong.";
  const code = error instanceof ApiError ? error.code : null;
  const retryable = error instanceof ApiError ? error.retryable : false;

  return (
    <div
      role="alert"
      className="animate-tape-jam flex gap-3 rounded-lg border-2 border-danger/60 bg-danger/10 px-4 py-3.5 text-sm text-danger shadow-[0_3px_0_rgba(200,62,55,0.2)]"
    >
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-semibold tracking-wider uppercase">
            Signal Fault
          </span>
          {code ? (
            <span className="rounded bg-danger/20 px-1.5 py-0.5 font-mono text-[10px] font-semibold">
              {code}
            </span>
          ) : null}
        </div>
        <p className="mt-1 font-medium text-foreground">{message}</p>
        {retryable ? (
          <p className="mt-1 font-mono text-xs text-muted">You can try again.</p>
        ) : null}
      </div>
    </div>
  );
}
