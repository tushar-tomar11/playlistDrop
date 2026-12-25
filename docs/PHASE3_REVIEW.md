# Independent review — Phase 3 media engine

Compared `MASTER_PROMPT.md` Phase 3 to `media_processor.py`, `media_formats.py`, `filenames.py`, and tests.

## Verdict

Phase 3 **acceptance criteria are met** for the audio engine using **authorized local fixtures** (generated sine WAV) plus mocked yt-dlp download. Video/OPUS/WAV/FLAC remain deferred.

## Tests executed

`ruff`, `mypy`, `pytest -q` → **52 passed** (after partial-file and download tests).

## High (fixed)

| ID | Finding | Fix |
| --- | --- | --- |
| H1 | `.mp3.partial` made FFmpeg fail (unknown muxer) | Temp name is `stem.partial.mp3` |
| H2 | Download path missing vs AC “audio downloads work” | `download_audio(video_id)` only after `canonicalize_watch_url`; user URLs rejected |

## Medium

| ID | Finding |
| --- | --- |
| M1 | Exponential backoff not yet wired into download retries (Phase 4 job loop). |
| M2 | Artwork embedding not implemented (size cap constant reserved). |
| M3 | `original` WAV remuxes to AAC 192k (no lossless copy). |

## Acceptance criteria

| Criterion | Status |
| --- | --- |
| Audio for authorized test media | Met (ffmpeg sine → mp3 + tags) |
| Output formats valid | Met (ffprobe has_audio) |
| Quality validated | Met (no 320 m4a) |
| Corrupt detected | Met |
| Partials cleaned | Met |
| Failed track isolation | Met |
| Safe filenames | Met |
| Metadata embedded | Met (mutagen) |
