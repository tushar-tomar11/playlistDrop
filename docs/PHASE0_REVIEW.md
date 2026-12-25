# Phase 0 independent review

Historical review of the Docker/Celery-era Phase 0. **Superseded for the MVP by ADR-026** (native Windows, in-memory jobs). Findings below are kept as audit trail; do not treat Redis/Celery/Compose as current requirements.

Reviewer role: senior architect, security engineer, QA. Compared `MASTER_PROMPT.md` Phase 0 against the repository on 25 Dec 2026. **No application source exists** (only planning docs). There were **no tests to rerun**.

## Scope of what was inspected

- `MASTER_PROMPT.md` Phase 0 tasks, source feasibility, required artifacts, acceptance criteria
- All files under `docs/` and `README.md`
- Workspace listing (12 files; no `frontend/`, `backend/`, Compose, or tests)
- Re-ran `uv pip compile` for Python 3.12 and 3.14 against a planning `requirements.in`
- Re-queried npm registry for Next 16.5.3 peers, React 19, Tailwind 4, Zod 4, shadcn 4.24.1, TanStack Query 5

## Findings

### Critical

| ID | Finding | Resolution |
| --- | --- | --- |
| C1 | Acceptance criterion **“dependency compatibility verified”** was not met. Docs listed latest versions from websites; there was **no compatibility matrix** and **no resolver run**. | Ran `uv pip compile --python-version 3.12` (and 3.14). Matrix added to ARCHITECTURE.md. Caveat: compile ran on **Windows**, so Linux-only extras such as `uvloop` were omitted. Phase 1 must re-lock **inside the Linux image**. |
| C2 | Acceptance criterion **“no unresolved critical architectural decisions”** failed. ADR-014 (public vs self-hosted) and default **Vercel cross-origin cookies** change auth, CSRF, rate limits, and tenancy. | Locked MVP as **self-hosted / local authorized-use, same-origin reverse proxy**. Public multi-tenant and Vercel split-origin are out of MVP unless a later ADR + legal review. See ADR-014, ADR-017. |

### High

| ID | Finding | Resolution |
| --- | --- | --- |
| H1 | Required analyses missing or too thin: **bandwidth, CPU, browser limits, long-term maintenance**, and the **dependency matrix**. | Added sections in ARCHITECTURE.md, PRD.md, DEPLOYMENT.md, KNOWN_LIMITATIONS.md. |
| H2 | Sync `resolve` on the FastAPI event loop can stall workers (DoS). | ADR-022: bounded thread/process pool, max concurrent resolves, timeout, 429/503. |
| H3 | Metadata cache “keyed by canonical playlist ID” was **global** → cross-session data leak / cache poisoning. | Per-session Redis keys only. Jobs consume an opaque `playlist_ref`, not a client-supplied URL as the extractor input. ADR-019, API_SPEC. |
| H4 | `Idempotency-Key` was not session-scoped → cross-user collision or replay. | Keys stored as `idempotency:{session_id}:{key}`. ADR-020. |
| H5 | yt-dlp/FFmpeg **in-process vs subprocess** unset → hard-to-kill work, RSS growth, timeout races. | Mandatory **subprocess** + timeouts + kill process group. ADR-018. |
| H6 | Job state diagram omitted **retry from PARTIALLY_COMPLETED/FAILED** and **re-packaging**. Archive vs retry race. | Transitions + “invalidate archive before retry” in ARCHITECTURE. |
| H7 | Quality **fallback policy** and **M4A quality enum** left to Phase 3 — backend validation cannot be specified. | ADR-021, ADR-024. |
| H8 | MASTER_PROMPT: “Validated playlist reference.” Spec accepted `canonical_url` from the client (SSRF / swapped playlist). | `playlist_ref` only. |
| H9 | Default prod sketch was Vercel + VPS (`SameSite=None`). Third-party cookie blocking breaks sessions. | Same-origin VPS is MVP. Vercel is explicit later ADR. |
| H10 | Global storage cap and download-lease TTL unspecified → cleanup vs download races and disk exhaustion. | Global cap 8 GB; lease 10 minutes plus one 10-minute extension (max 20). |
| H11 | `extract_flat` may omit duration; duration/size limits would be fake if only applied at resolve. | Flat enumerate at resolve; **byte/duration limits enforced during processing**; estimates labeled incomplete. |

### Medium

| ID | Finding | Status |
| --- | --- | --- |
| M1 | ADR-006 left Next 16 vs 15 open. | Locked Next **16.5.x ≥ 16.5.2** (shadcn 4.24 documents Next 16 + Tailwind 4 + Zod 4). |
| M2 | Windows `uv` lock ≠ Linux image lock (`uvloop`). | Documented; Phase 1 re-compile in Linux. |
| M3 | API 403 vs 404 wording contradicted itself. | 404 for unknown **and** not-owned job IDs (anti-enumeration). 401 if no session. |
| M4 | Quarantine TTL unspecified. | 15 minutes, then delete. |
| M5 | Redis pub/sub SSE: message loss if subscriber connects late. | Snapshot-first; pub/sub is notify-only; reconnect always GET snapshot. |
| M6 | Browser EventSource ~6 connections per host. | Cap 2 SSE per session; extra tabs poll. |
| M7 | Host Python 3.14 vs image 3.12. | Unchanged; native Windows worker still unsupported. |
| M8 | Node 26 vs Next engines ≥20.9. | Allowed; CI should use Node 22 LTS in Phase 14 unless 26 is pinned after a real build. |
| M9 | Redis Python client 7.4.1 vs Redis **server** 7.4.12 naming confusion. | Matrix clarifies client vs server. |
| M10 | TypeScript latest on npm is 7.1.2; Next 16 may still generate 5.x. | Phase 1 uses whatever `create-next-app` pins; do not force TS 7 untested. |

### Low

| ID | Finding | Status |
| --- | --- | --- |
| L1 | Phase 8 mentioned MSW for visual work. | Clarified: running app never fakes backend success. |
| L2 | `youtu.be` with `list=` is extra vs MASTER examples. | Kept; still allowlisted HTTPS only. |
| L3 | No git repository. | Phase 1. |
| L4 | Docker daemon still down; binaries still missing on host. | Unchanged facts. |

## Incorrect assumptions (called out)

- “Flat extraction always has duration” — **false**. YouTube often includes duration in flat entries, but private/deleted rows and some extractors return `null`. Limits must run at download time.
- “Vercel frontend is the default MVP deploy” — **unsafe** for cookie sessions and ZIP streaming.
- “Checking PyPI classifiers equals verified compatibility” — **false**. Resolver run is necessary; install-in-image still required in Phase 1.
- “Job UUID secrecy is enough” — already contradicted by MASTER_PROMPT; earlier spec still let the client send `canonical_url`.

## Security / races / leaks (design-level)

There is no runtime to exploit. Design issues H2–H10, H3–H6 were the real ones: event-loop stall, cache leak, SSRF via job URL, idempotency collision, uncleared archives on retry, unbounded disk, beat deleting files mid-download.

Unhandled exceptions, memory leaks, and regressions: **not applicable to running code**. Subprocess isolation (H5) is the main planned mitigation for worker RSS growth.

Fake functionality: **none shipped**. Phase 0 must not be described as a working app.

## Tests

| Test | Result |
| --- | --- |
| Application unit/integration/e2e | **Not present** — none executed |
| `uv pip compile` Python 3.12 planning graph | **Succeeded** (exit 0), 165 lines |
| `uv pip compile` Python 3.14 planning graph | **Succeeded** (exit 0); packages matched 3.12 aside from environment markers |
| npm metadata for Next/React/Tailwind/Zod/shadcn | **Queried**; not installed |

## Acceptance criteria after fixes

| Criterion | Status |
| --- | --- |
| Complete architecture documented | Met (diagrams, storage, errors, data flow, now bandwidth/CPU/browser/maintenance) |
| Technical feasibility evaluated | Met with remaining **environment** blockers (Docker off, no FFmpeg on host) |
| Unsupported scenarios identified | Met |
| Dependency compatibility verified | **Met at resolver level** for the planning set on this Windows host; **not** met as “installed and imported in Linux 3.12” |
| No unresolved critical architectural decisions | **Met** after ADR-014/017–024 locks |

Phase 0 still **must not start Phase 1** until you approve.
