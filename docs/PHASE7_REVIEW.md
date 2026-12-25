# Independent review — Phase 7 ZIP and storage lifecycle

Compared `MASTER_PROMPT.md` Phase 7 to `app/storage/local.py`, `app/services/archive.py`, `app/jobs/runner.py`, `app/jobs/memory.py`, `app/api/v1/jobs.py`, and tests.

## Verdict

Phase 7 **acceptance criteria are met**. Critical/High items found in this review were fixed before starting Phase 8.

## Tests executed

`ruff check app tests` pass, `mypy app` pass, `pytest -q` → **68 passed** (1 Starlette/httpx2 deprecation warning, Low).

## High (fixed)

| ID | Finding | Fix |
| --- | --- | --- |
| H1 | `GET /archive` rebuilt the ZIP on every download | Persist `archive.zip` via atomic `.partial` rename; skip rebuild when ready |
| H2 | Active jobs used 30-minute `expires_at` from create | Active jobs use `max_job_duration`; terminal states get 30m / failed / cancelled retention |
| H3 | Sweep could delete a directory mid-download | Download lease (10m + one 10m extension) and inflight counter skip expiry |
| H4 | Cancel during packaging could leave `CANCEL_REQUESTED` stuck | `_finish_if_cancelled` around package; delete files; drop partial ZIP |
| H5 | Manifest / ZIP entries could leak internal paths | Manifest has title/format/quality/order/status only; ZIP uses display names |

## Medium

| ID | Finding |
| --- | --- |
| M1 | No dedicated HTTP Range pytest; Starlette `FileResponse` still advertises `Accept-Ranges: bytes`. |
| M2 | Symlink rejection is implemented; Windows may skip creating test symlinks without privilege. |
| M3 | GET archive still packages as a fallback if the runner ZIP is missing (does not rewrite an existing archive). |

## Low

| ID | Finding |
| --- | --- |
| L1 | Starlette TestClient httpx2 deprecation warning. |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| ZIP archives are valid | Met (`zipfile` + ZIP64 + ZIP_STORED) |
| Large files not loaded entirely into RAM | Met (stream to disk, then `FileResponse`) |
| Partial jobs remain downloadable | Met (partial ZIP + failed entries in manifest) |
| Storage quotas work | Met (job/global/output preflight; tests) |
| Expired files are deleted | Met (`tick_runtime` + startup orphans) |
| Active files protected during delivery | Met (lease + inflight) |
| Unauthorized file access prevented | Met (session ownership → 404) |
