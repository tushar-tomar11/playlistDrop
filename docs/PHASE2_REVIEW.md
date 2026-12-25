# Independent review — Phase 2 playlist extraction

Compared `MASTER_PROMPT.md` Phase 2 to `app/services/url_validation.py`, `playlist_extractor.py`, and tests on 25 Dec 2026.

## Verdict

Phase 2 **acceptance criteria are met**. Live YouTube tests remain opt-in (not required).

## Tests executed

`uv run ruff check app tests`, `uv run mypy app`, `uv run pytest -q` → **46+ passed** after fixture tests.

## Critical

None.

## High (checked)

| Topic | Result |
| --- | --- |
| SSRF / user URL to yt-dlp | Only allowlisted HTTPS hosts; canonical `https://www.youtube.com/playlist?list=` (or music) is passed, never the raw user URL (tested). |
| Mix/radio/login lists | `RD`/`WL`/`LL`/`UU` rejected as `UNSUPPORTED_PLAYLIST_TYPE`. |
| Raw yt-dlp errors | Mapped to static `USER_MESSAGES`; 429 text not in user message. |
| Unbounded playlists | `--playlist-end max+1`; `PLAYLIST_TOO_LARGE` when count known over cap. |
| Process timeout | Process-tree kill helper; `EXTRACTION_TIMEOUT`. |
| Duplicate videos | Distinct `entry_id` including position. |

## Medium

| ID | Finding |
| --- | --- |
| M1 | yt-dlp may still follow YouTube redirects internally (residual). |
| M2 | HTTP resolve endpoint is Phase 5; engine is library-only. |
| M3 | `--js-runtimes deno:...` not asserted in unit tests when Deno is absent. |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| Metadata extraction works | Met (fixture parse + mocked subprocess) |
| No media download | Met (`--skip-download --flat-playlist`) |
| Invalid URLs rejected | Met |
| Ordering preserved | Met |
| Unavailable tracks handled | Met |
| Extraction bounded | Met |
| Automated tests pass | Met |
