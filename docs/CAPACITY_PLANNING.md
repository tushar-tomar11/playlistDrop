# Capacity Planning & Performance (Phase 11)

## Default Configurable Limits (MVP)

| Limit | Default | Env Variable |
| --- | --- | --- |
| Max tracks per job | 50 | `MAX_PLAYLIST_SIZE` |
| Max single track duration | 1,200 s (20 min) | `MAX_TRACK_DURATION_SECONDS` |
| Max total known job duration | 14,400 s (4 h) | `MAX_JOB_DURATION_SECONDS` |
| Max final output per job | 1 GiB | `MAX_JOB_OUTPUT_BYTES` |
| Max temporary + total storage per job | 3 GiB | `MAX_JOB_STORAGE_BYTES` |
| Global storage ceiling | 8 GiB | `MAX_GLOBAL_STORAGE_BYTES` |
| Concurrent jobs | 2 | `MAX_CONCURRENT_JOBS` |
| Queue capacity | `max_concurrent_jobs * 4` (8) | Derived |
| Concurrent track downloads/conversions | 2 | `MAX_CONCURRENT_TRACK_DOWNLOADS` |
| FFmpeg threads per conversion | 2 | `FFMPEG_THREADS` |
| Concurrent playlist resolutions | 2 | `PLAYLIST_RESOLVE_MAX_CONCURRENT` |
| Playlist metadata cache | 128 entries / 300 s TTL | `PLAYLIST_CACHE_MAX_ENTRIES`, `PLAYLIST_CACHE_TTL_SECONDS` |
| Completed file retention | 1,800 s (30 min) | `FILE_EXPIRATION_SECONDS` |

## Workload & Storage Calculations

Example reference workload:
- **50 tracks × 4 min × 320 kbps MP3** ≈ `50 × 240 s × 40 KB/s ≈ 480 MB` final audio.
- **100 tracks × 4 min × 320 kbps MP3** ≈ `960 MB` final audio.
- **Temporary overhead:** During conversion, raw source audio (~150–300 MB for 50 tracks) exists in `temporary/` before cleanup.
- **Archive overhead:** ZIP packaging uses `ZIP_STORED` (no recompression of already-compressed audio) with atomic `.partial` replacement, so peak job disk usage is roughly `2 × final_output + temporary` (well within the 3 GiB per-job cap for 50 tracks at 320 kbps).
- **Bandwidth:** Inbound ≈ source audio size (~150–500 MB/job); Outbound ≈ ZIP size (~150–500 MB/download).
- **CPU & Memory:** Bounded by `MAX_CONCURRENT_TRACK_DOWNLOADS = 2` × `FFMPEG_THREADS = 2` (max 4 FFmpeg threads active simultaneously). Files are streamed from disk via `FileResponse` and `zipfile` rather than buffered in RAM.

## Optimizations Implemented

1. **Metadata-only extraction:** `yt-dlp --skip-download --flat-playlist --dump-single-json`.
2. **Bounded LRU + TTL metadata cache:** Non-sensitive playlist previews cached by canonical URL (`PlaylistExtractor`), returning deep copies.
3. **Single-flight deduplication:** Concurrent identical playlist URL requests coalesce into one upstream extraction.
4. **FFmpeg thread cap & stream copy:** `-threads <FFMPEG_THREADS>` and `-c:a copy` when `original` format/quality allows.
5. **Runtime quota enforcement:** Actual probed track duration (`TRACK_TOO_LONG`), per-job output bytes, per-job storage bytes, and global disk preflight are enforced during processing, not only at submission time.
