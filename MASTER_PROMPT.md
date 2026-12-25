# PROJECT: PlaylistDrop

## 1. ROLE AND RESPONSIBILITIES

Act as a senior software architect, full-stack developer, Python backend engineer, UI/UX designer, security engineer, DevOps engineer and QA automation engineer with extensive experience building production-grade web applications.

Your responsibility is to design, implement, test, optimize and document a reliable, scalable, secure and deployment-ready playlist processing and downloading web application.

Do not treat this as a simple college project or proof of concept.

Build a real application with proper architecture, modularity, maintainability, fault tolerance, resource management and an excellent user experience.

Do not use mock functionality in the final application. Every interactive feature must work with the actual backend.

---

# 2. PROJECT VISION

Project name: PlaylistDrop

Tagline: One link. Every track.

Most existing media downloader websites require users to download individual videos or songs one by one.

PlaylistDrop aims to eliminate this repetitive process by allowing users to process an entire playlist, choose the desired tracks, select output formats and quality, and download everything together.

The application must support media that users own or are authorized to download, subject to source platform terms and applicable copyright restrictions.

## Primary user journey

1. User opens the website.

2. User pastes a supported playlist URL.

3. Backend validates the URL.

4. Backend extracts playlist metadata.

5. Frontend displays the playlist title, artwork, duration, track count and individual tracks.

6. User selects all tracks or specific tracks.

7. User selects audio or video.

8. User selects the output format.

9. User selects the output quality.

10. Application displays an estimated download size.

11. User confirms authorization and starts processing.

12. Backend creates an asynchronous download job.

13. User sees real-time progress.

14. Backend downloads and converts authorized media.

15. Backend embeds available metadata.

16. Backend packages successful files into a ZIP archive.

17. User downloads the archive or individual files.

18. User can retry failed tracks.

19. Temporary files expire and are automatically deleted.

## Product principles

- No mandatory registration for basic usage.

- No intrusive advertisements.

- Minimal, modern and professional UI.

- Mobile-first responsive design.

- Clear and transparent error messages.

- Privacy-first architecture.

- No unnecessary database storage.

- No permanent storage of downloaded media.

- No fake download progress.

- No misleading quality claims.

- No circumvention of authentication, DRM, access restrictions or platform rate limits.

- Respect copyright, platform terms and authorized-use requirements.

---

# 3. MANDATORY DEVELOPMENT RULES

Follow these rules throughout the entire project:

1. Work strictly phase by phase.

2. Do not skip any phase.

3. Do not implement all features simultaneously.

4. Before implementation, inspect the existing repository and environment.

5. Never overwrite working functionality unnecessarily.

6. Use stable, compatible dependency versions.

7. Verify third-party library APIs against their official documentation.

8. Never invent package APIs, configuration options or commands.

9. Avoid deprecated libraries and methods.

10. Do not hardcode secrets, credentials, API URLs or environment-specific paths.

11. Keep frontend, backend, worker and infrastructure concerns separated.

12. Use strongly typed interfaces and validated schemas.

13. Handle all predictable failure scenarios.

14. Write tests alongside implementation.

15. Run tests before declaring a phase complete.

16. Do not claim tests passed unless they were actually executed.

17. Do not silently suppress exceptions.

18. Do not use mock responses to hide backend failures.

19. Avoid unnecessary dependencies and premature complexity.

20. Never expose stack traces, internal paths or credentials to users.

21. Maintain native Windows 11 development compatibility for the MVP. Linux Docker is not part of initial development; it belongs to the later production-readiness milestone.

22. Do not perform destructive filesystem or Git operations without explicit approval.

23. Do not commit credentials or generated media.

24. Do not deploy publicly without explicit approval.

25. Stop and report blockers rather than inventing successful results.

## Phase completion protocol

At the end of every phase, provide:

- Phase objective.

- Architecture decisions.

- Files created.

- Files modified.

- Features implemented.

- Commands executed.

- Tests executed.

- Actual test results.

- Known limitations.

- Security concerns.

- Remaining risks.

- Manual verification instructions.

- Acceptance criteria status.

- Recommended next phase.

Update the project documentation and wait for approval before starting the next phase.

---

# 4. TECHNOLOGY STACK

Use the following architecture unless a technically justified alternative is approved.

## Frontend

- Next.js using App Router.

- TypeScript with strict mode.

- Tailwind CSS.

- shadcn/ui.

- Lucide icons.

- TanStack Query for server-state management where useful.

- Zod for client-side validation.

- Native EventSource or a suitable SSE client.

- Accessible UI components.

## Backend

- Python 3.12 or another supported compatible version, running in a **standard Python virtual environment**.

- FastAPI.

- Pydantic v2.

- Uvicorn.

- yt-dlp for permitted media extraction.

- FFmpeg and FFprobe for media processing.

- Deno where required by the current yt-dlp integration.

- Pytest.

- Ruff.

- MyPy or an equivalent type checker.

- A **modular background job manager** using a **bounded Python executor** (thread or process pool with hard concurrency limits).

- **Thread-safe in-memory job state** in a **single backend process** for the MVP.

## Infrastructure (MVP)

- Native Windows 11 development (PowerShell). Linux host development is also supported without Docker.

- Local temporary storage with strict quotas, automatic expiration and cleanup.

- Abstraction layers for job management, queue management and file storage so Redis, Celery and object storage can be introduced later without rewriting core application logic.

- GitHub Actions for CI (lint, typecheck, tests, frontend build). CI must not require Docker for the MVP.

Do not install or configure Docker or Docker Compose during initial development.

Do not introduce Redis, Celery or PostgreSQL during the initial MVP.

Do not introduce Kubernetes or microservice complexity during MVP development.

In-memory jobs **cannot survive backend restarts**. Document this in the UI, API and operator docs.

## Infrastructure (production-readiness milestone only)

The following are **out of the MVP** and must not be implemented until a separate production-readiness milestone is explicitly approved:

- Docker and Docker Compose.

- Redis (job broker, durable state, distributed rate limits).

- Celery or other distributed workers.

- Object storage (S3-compatible).

- Reverse-proxy production topology, Vercel, VPS, TLS termination.

Optional S3-compatible storage remains an adapter behind the storage abstraction, implemented in that milestone.

---

# PHASE 0 — REQUIREMENTS, PLANNING AND FEASIBILITY

## Objective

Understand the complete application before writing production code.

## Tasks

Analyze:

- Functional requirements.

- Non-functional requirements.

- Authorized-use and platform compliance requirements.

- Supported playlist sources.

- Unsupported playlist types.

- Supported media formats.

- Source quality limitations.

- Metadata availability.

- Storage requirements.

- Bandwidth requirements.

- CPU requirements.

- Concurrent processing requirements.

- Deployment constraints.

- Browser limitations.

- Security risks.

- Third-party dependency risks.

- Long-term maintenance requirements.

## Source feasibility

Evaluate support for:

- Standard YouTube playlists.

- YouTube Music playlists.

- Public playlists.

- Unlisted playlists accessible without authentication.

- Single-video URLs as an optional future feature.

- Playlists containing deleted videos.

- Playlists containing unavailable videos.

- Playlists containing private videos.

- Playlists containing duplicate entries.

- Dynamically generated mixes and radio playlists.

Dynamic playlists must not be assumed to have a finite, stable or completely extractable track list.

Detect and clearly communicate unsupported playlist types.

Do not promise that every playlist can be downloaded.

Do not bypass private, age-restricted, region-restricted, paid or otherwise access-controlled content.

## Architecture documentation

Create:

- README.md

- docs/PRD.md

- docs/ARCHITECTURE.md

- docs/IMPLEMENTATION_PLAN.md

- docs/API_SPEC.md

- docs/SECURITY.md

- docs/TESTING.md

- docs/DEPLOYMENT.md

- docs/DECISIONS.md

- docs/KNOWN_LIMITATIONS.md

- docs/PROGRESS.md

Include:

- System architecture diagram.

- Request lifecycle diagram.

- Background job lifecycle diagram.

- Error-handling strategy.

- File storage lifecycle.

- Data flow.

- Threat model.

- Capacity assumptions.

- Dependency compatibility matrix.

- Phase-wise implementation checklist.

## Acceptance criteria

- Complete architecture documented.

- Technical feasibility evaluated.

- Unsupported scenarios identified.

- Dependency compatibility verified.

- No unresolved critical architectural decisions.

Stop after Phase 0 and wait for approval.

---

# PHASE 1 — PROJECT INITIALIZATION AND ENVIRONMENT SETUP

## Objective

Create a clean, maintainable development environment.

## Suggested repository structure

```text
playlistdrop/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── services/
│   │   ├── types/
│   │   └── config/
│   ├── public/
│   └── tests/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── jobs/
│   │   ├── repositories/
│   │   ├── storage/
│   │   ├── utils/
│   │   └── main.py
│   ├── tests/
│   └── pyproject.toml
├── infrastructure/
├── scripts/
├── docs/
├── .github/workflows/
├── .env.example
├── .gitignore
└── README.md

Do not add docker-compose.yml, Dockerfiles or Redis configuration during the MVP. Those files belong to the production-readiness milestone.
```

## Tasks

Initialize:

- Next.js frontend.

- FastAPI backend.

- Python virtual environment.

- Dependency lockfiles.

- TypeScript strict mode.

- ESLint.

- Prettier.

- Ruff.

- Python type checking.

- Pytest.

- Environment variable validation.

- Git ignore configuration.

- In-memory job manager interfaces (no Redis or Celery).

Verify installation of:

- Node.js.

- Python 3.12 (or a documented compatible version) in a virtual environment.

- FFmpeg.

- FFprobe.

- Deno, if required.

Do not verify Docker or Redis for the MVP.

Provide Windows PowerShell and Linux (venv, no Docker) setup instructions.

## Environment configuration

Include configurable values for:

- Application environment.

- Frontend URL.

- Backend URL.

- Temporary storage path.

- Maximum playlist size.

- Maximum track duration.

- Maximum job duration.

- Maximum concurrent jobs.

- Maximum concurrent track downloads.

- Maximum job storage.

- Maximum global storage.

- File expiration time.

- Allowed origins.

- Rate limits.

- Logging level.

- Worker timeouts.

Validate configuration during application startup.

## Health endpoints

Implement:

- GET /health/live

- GET /health/ready

Readiness should verify critical dependencies without leaking sensitive information.

## Acceptance criteria

- Frontend starts successfully on Windows 11 without Docker.

- Backend starts successfully in a Python virtual environment without Docker.

- Required media binaries (FFmpeg, FFprobe, Deno when required) are available on PATH or via config.

- Health endpoints work. Readiness checks binaries and storage, not Redis.

- Environment variables are validated.

- No Docker, Redis, Celery or PostgreSQL are required to start the MVP.

- No secrets committed.

---

# PHASE 2 — CORE PLAYLIST EXTRACTION ENGINE

## Objective

Build and thoroughly test the Python extraction engine independently of the frontend.

## URL validation

Accept only explicitly supported HTTPS URL formats.

Examples:

- youtube.com/playlist?list=...

- [www.youtube.com/playlist?list=](http://www.youtube.com/playlist?list=)...

- music.youtube.com/playlist?list=...

- Supported watch URLs containing a valid playlist identifier.

Normalize playlist URLs before processing.

Remove unnecessary tracking parameters.

Reject:

- Empty URLs.

- Invalid URLs.

- Unsupported domains.

- Malformed playlist identifiers.

- Localhost addresses.

- Private network addresses.

- File URLs.

- Arbitrary IP addresses.

- Unsupported URL schemes.

- URLs containing embedded credentials.

- Unsafe redirects.

- Excessively long URLs.

Do not allow arbitrary user-controlled URLs to reach yt-dlp.

## Extraction service

Implement a dedicated PlaylistExtractor service.

Use metadata-only extraction without downloading media.

Use flat playlist extraction where appropriate to minimize unnecessary requests.

Enforce extraction timeouts and maximum entry counts.

Do not materialize unbounded playlist generators.

## Playlist response schema

Return:

- Playlist identifier.

- Playlist title.

- Description, if available.

- Owner or channel name.

- Playlist thumbnail.

- Canonical URL.

- Playlist type.

- Total discovered entries.

- Total available entries.

- Total unavailable entries.

- Total known duration.

- Number of entries with unknown duration.

- Whether results were truncated.

- Extraction warnings.

- Track list.

## Track response schema

Each track should include:

- Unique playlist entry identifier.

- Source video identifier.

- Original playlist position.

- Title.

- Artist or channel, when available.

- Duration in seconds.

- Thumbnail URL.

- Availability status.

- Availability reason, when known.

- Canonical source reference.

Do not assume metadata is always present.

Preserve playlist ordering.

Handle duplicate videos without losing their original positions.

Do not use source video ID alone as the unique playlist entry identifier.

## Error handling

Create structured errors for:

- INVALID_URL

- UNSUPPORTED_SOURCE

- UNSUPPORTED_PLAYLIST_TYPE

- PLAYLIST_NOT_FOUND

- PLAYLIST_EMPTY

- PLAYLIST_TOO_LARGE

- PLAYLIST_UNAVAILABLE

- SOURCE_RATE_LIMITED

- SOURCE_UNAVAILABLE

- EXTRACTION_TIMEOUT

- EXTRACTION_FAILED

Distinguish permanent errors from retryable errors.

Do not expose raw yt-dlp errors to users.

## Testing

Test with:

- Valid authorized playlists.

- Single-track playlists.

- Empty playlists.

- Invalid links.

- Duplicate tracks.

- Missing titles.

- Missing durations.

- Unavailable tracks.

- Oversized playlists.

- Dynamically generated playlists.

- Simulated source failures.

- Extraction timeouts.

Use fixtures and mocks for deterministic automated tests. Keep live source tests separate and opt-in.

## Acceptance criteria

- Playlist metadata extraction works.

- Extraction does not download media.

- Invalid URLs are rejected.

- Ordering is preserved.

- Unavailable tracks are handled.

- Extraction is bounded.

- Automated tests pass.

---

# PHASE 3 — MEDIA DOWNLOAD AND CONVERSION ENGINE

## Objective

Build a reusable and reliable media processing engine.

## Audio formats

Support initially:

- Original audio.

- MP3.

- M4A.

Introduce the following only after initial formats are stable:

- OPUS.

- WAV.

- FLAC.

## Audio quality

For MP3, support:

- 128 kbps.

- 192 kbps.

- 256 kbps.

- 320 kbps.

For original audio:

- Preserve the source codec and quality where possible.

- Avoid unnecessary re-encoding.

For other formats:

- Define codec-specific valid quality settings.

- Do not display MP3 bitrate options for WAV or FLAC.

- Validate format-quality combinations on the backend.

Clearly explain that transcoding does not improve the original source quality.

## Video support

Implement after audio processing is stable.

Supported containers:

- MP4.

- WEBM.

- MKV.

Supported resolution targets:

- 360p.

- 480p.

- 720p.

- 1080p.

- 1440p.

- 2160p.

Treat resolution selection as a maximum target unless exact resolution is explicitly required.

If selected quality is unavailable:

- Inform the user.

- Follow the configured fallback policy.

- Never silently claim a higher resolution was delivered.

Ensure container and codec compatibility.

Avoid unnecessary video transcoding.

## Media processing pipeline

Implement:

1. Validate source and job authorization.

2. Resolve selected playlist entries.

3. Check resource limits.

4. Download the permitted source.

5. Verify the downloaded file.

6. Convert or remux as required.

7. Embed supported metadata.

8. Verify the final media using FFprobe.

9. Record actual file size and format.

10. Mark the track as completed.

## Metadata

Where available and supported, embed:

- Track title.

- Artist.

- Album.

- Track number.

- Playlist title.

- Artwork.

Never invent missing artist or album information.

## File naming

Use predictable names such as:

```text
001 - Track Title.mp3
002 - Track Title.mp3
003 - Track Title.mp3
```

Handle:

- Duplicate titles.

- Unicode characters.

- Emojis.

- Invalid Windows filename characters.

- Reserved Windows filenames.

- Excessively long filenames.

- Path traversal attempts.

- Empty titles.

Use internal identifiers for actual storage paths.

Never use untrusted playlist titles directly as filesystem paths.

## Failure handling

A single failed track must not destroy the entire playlist job.

Implement:

- Bounded retries for transient errors.

- Exponential backoff with jitter.

- Download timeouts.

- Conversion timeouts.

- Safe cancellation.

- Partial file cleanup.

- Permanent failure classification.

- Verification of final files.

- Clear per-track failure reasons.

Respect source rate limits. Do not implement proxy rotation, account rotation or restriction bypass mechanisms.

## Acceptance criteria

- Audio downloads work for authorized test media.

- Output formats are valid.

- Quality settings are validated.

- Corrupt files are detected.

- Partial downloads are cleaned up.

- Failed tracks do not terminate unrelated tracks.

- Output filenames are safe.

- Metadata is correctly embedded where supported.

---

# PHASE 4 — BACKGROUND JOBS AND QUEUE MANAGEMENT

## Objective

Ensure long-running playlist processing never blocks the web server.

## Architecture

Use:

- FastAPI for HTTP requests in a **single backend process**.

- A **JobManager** abstraction with an in-memory, thread-safe implementation for the MVP.

- A **QueueManager** abstraction backed by a **bounded Python executor** (configurable max concurrent jobs and max concurrent tracks). Long-running download and conversion work must run in the executor, never in the HTTP handler thread.

- A **Storage** abstraction with a local filesystem implementation for the MVP.

Do not execute long-running download or conversion operations directly inside HTTP request handlers.

Do not use Redis or Celery in this phase.

The in-memory implementation must make it obvious that **all job state is lost if the process exits**. On startup, scan local storage for orphan job directories and delete them according to the cleanup policy. Do not attempt to resurrect in-memory jobs after a restart.

## Job state machine

Define explicit states:

- CREATED

- QUEUED

- PREPARING

- PROCESSING

- PACKAGING

- COMPLETED

- PARTIALLY_COMPLETED

- FAILED

- CANCEL_REQUESTED

- CANCELLED

- EXPIRED

Define allowed state transitions.

Prevent invalid or contradictory state transitions.

## Track state machine

- PENDING

- DOWNLOADING

- CONVERTING

- VERIFYING

- COMPLETED

- FAILED

- SKIPPED

- CANCELLED

## Job state fields

Include:

- Job ID.

- Owner/session identifier.

- Creation timestamp.

- Last update timestamp.

- Expiration timestamp.

- Selected format.

- Selected quality.

- Total selected tracks.

- Completed tracks.

- Failed tracks.

- Skipped tracks.

- Active tracks.

- Progress.

- Current processing stage.

- Estimated remaining time, if reliable.

- Archive availability.

- Structured error information.

## Concurrency

Start with conservative defaults:

- Maximum 50 tracks per job.

- Maximum 2 active tracks per job.

- Maximum 2 global active jobs per worker deployment initially.

- Configurable queue capacity.

- Configurable per-session active job limit.

Benchmark and adjust these values rather than assuming they are safe on every server.

## Reliability

Implement:

- Idempotency keys.

- Duplicate job submission prevention.

- Atomic state updates.

- Worker heartbeats.

- Stale job detection within the running process.

- Bounded retry policies.

- Queue backpressure.

- Graceful shutdown of the executor.

- Resource reservation.

- Cancellation checkpoints.

- Cleanup of abandoned work and orphan files after process start.

Assume that executor tasks may be retried; do not allow duplicate execution to corrupt files or job state.

Use threading locks (or equivalent) around in-memory job mutations.

Do not claim job recovery across backend restarts in the MVP. Durable recovery is part of the production-readiness milestone (Redis/Celery).

## Acceptance criteria

- HTTP requests remain responsive during processing.

- Jobs execute asynchronously.

- Concurrent jobs are bounded.

- Duplicate submissions are handled safely.

- Executor failures fail or cancel the affected job in memory; they must not leave the process in an inconsistent state. Across process restarts, leftover files are cleaned; in-memory jobs are gone.

- Cancellation works.

- Job state remains consistent.

---

# PHASE 5 — FASTAPI BACKEND AND API CONTRACT

## Objective

Expose secure, versioned and well-documented APIs.

Use an API prefix:

/api/v1

## Endpoints

### POST /api/v1/playlists/resolve

Validate a playlist URL and return playlist metadata or a bounded asynchronous extraction reference.

### POST /api/v1/jobs

Create a processing job.

Accept:

- Validated playlist reference.

- Selected playlist entry IDs.

- Media type.

- Output format.

- Quality.

- Authorization confirmation.

- Idempotency key.

Return HTTP 202 for accepted asynchronous jobs.

### GET /api/v1/jobs/{job_id}

Return the current job status.

### GET /api/v1/jobs/{job_id}/events

Stream progress updates using Server-Sent Events.

### GET /api/v1/jobs/{job_id}/files

Return completed file information.

### GET /api/v1/jobs/{job_id}/archive

Download the completed ZIP archive.

### GET /api/v1/jobs/{job_id}/files/{file_id}

Download an individual completed track.

### POST /api/v1/jobs/{job_id}/retry

Retry eligible failed tracks.

### POST /api/v1/jobs/{job_id}/cancel

Request safe cancellation.

### DELETE /api/v1/jobs/{job_id}

Delete eligible job data and temporary files.

## API standards

Implement:

- Pydantic request validation.

- Response schemas.

- API versioning.

- Consistent HTTP status codes.

- Structured error responses.

- Request IDs.

- Pagination where needed.

- OpenAPI documentation.

- Strict content-type validation.

- Request body size limits.

## Error response structure

```json
{
  "error": {
    "code": "PLAYLIST_UNAVAILABLE",
    "message": "This playlist is currently unavailable.",
    "retryable": false,
    "request_id": "example-request-id"
  }
}
```

## Anonymous session security

No mandatory login does not mean no authorization.

Create secure anonymous sessions.

Bind jobs and files to their originating session.

Use secure, expiring, unguessable credentials.

Do not treat job IDs alone as authorization.

Configure cookie attributes, CSRF protection and cross-origin behavior appropriately for the deployment architecture.

Prefer a same-origin API gateway or reverse proxy where practical.

## Acceptance criteria

- Every endpoint has a validated contract.

- Unauthorized job access is rejected.

- Errors are consistent.

- API documentation is available.

- Integration tests pass.

---

# PHASE 6 — REAL-TIME PROGRESS SYSTEM

## Objective

Provide accurate, responsive and meaningful processing updates.

Use Server-Sent Events as the primary progress mechanism.

Implement polling as a fallback.

## Progress stages

Display:

- Validating playlist.

- Fetching metadata.

- Waiting in queue.

- Downloading track.

- Converting track.

- Verifying track.

- Packaging playlist.

- Ready to download.

- Completed with warnings.

- Failed.

- Cancelled.

## Progress information

Show:

- Overall progress.

- Current track.

- Completed track count.

- Failed track count.

- Total selected tracks.

- Current processing stage.

- Download speed, when available.

- Estimated remaining time, when reliable.

Do not fabricate download percentages or ETAs.

When source size is unknown, show an indeterminate progress state.

Track processing and archive packaging must be represented separately.

Never show 100% before the archive is ready.

## Reliability

Handle:

- Browser refresh.

- Temporary network loss.

- SSE disconnection.

- Automatic reconnection.

- Duplicate events.

- Out-of-order events.

- Stale events.

- Browser tab suspension.

- Worker restart.

- Multiple open tabs.

- Expired jobs.

Use event sequence numbers or an equivalent consistency mechanism.

On reconnect, retrieve an authoritative job snapshot.

Ensure SSE responses are not buffered by reverse proxies.

Close streams when jobs reach terminal states.

## Acceptance criteria

- Progress reflects actual backend state.

- Refreshing does not lose job progress.

- Network reconnection works.

- Terminal states are handled correctly.

- Polling fallback works.

---

# PHASE 7 — ZIP PACKAGING AND STORAGE MANAGEMENT

## Objective

Deliver files efficiently without exhausting server memory or disk space.

## Archive generation

Use Python's standard ZIP utilities or a suitable maintained alternative.

Do not load the entire archive into RAM.

Media files are generally already compressed; benchmark whether additional compression is worthwhile.

Enable ZIP64 support when appropriate.

Preserve playlist order through numbered filenames.

Generate a safe archive name.

Example:

Late Night Mix - MP3 320kbps.zip

## Partial success

If 47 out of 50 tracks succeed:

- Allow downloading the 47 completed tracks.

- Clearly show that 3 tracks failed.

- Include a manifest with failure details.

- Allow retrying eligible failed tracks.

- Do not label the job as completely successful.

## Manifest

Include a JSON or text manifest containing:

- Playlist title.

- Requested format.

- Requested quality.

- Actual output formats.

- Track order.

- Completed tracks.

- Failed tracks.

- Skipped tracks.

- Relevant warnings.

Do not include sensitive credentials or internal server paths.

## Storage lifecycle

Use isolated per-job directories.

Suggested structure:

```text
storage/
├── jobs/
│   └── job-id/
│       ├── temporary/
│       ├── completed/
│       ├── manifest.json
│       └── archive.zip
└── quarantine/
```

Create archives atomically.

Do not expose partially generated archives.

Implement:

- Per-job storage quota.

- Global storage quota.

- Disk space preflight checks.

- Temporary file cleanup.

- Automatic expiration.

- Orphan file detection.

- Cleanup after failure.

- Cleanup after cancellation.

- Cleanup after server restart.

- Protection against symbolic link attacks.

## Expiration policy

Default:

- Completed files expire after 30 minutes.

- Active jobs are not deleted by ordinary expiration cleanup.

- Failed and cancelled jobs are cleaned according to a short configurable retention policy.

- Active downloads receive a bounded lease to prevent deletion during file delivery.

Display the expiration countdown in the UI.

Do not allow indefinitely extended leases.

## File delivery

Support:

- Streaming file responses.

- Correct content types.

- Safe Content-Disposition headers.

- Large file delivery.

- HTTP Range requests where supported.

- Interrupted download recovery where supported.

- Secure file access.

Do not expose the storage directory as a public static directory.

## Acceptance criteria

- ZIP archives are valid.

- Large files are not loaded entirely into RAM.

- Partial jobs remain downloadable.

- Storage quotas work.

- Expired files are deleted.

- Active files are protected during delivery.

- Unauthorized file access is prevented.

---

# PHASE 8 — FRONTEND DESIGN SYSTEM AND UI/UX

## Objective

Build a premium, modern and intuitive application that does not resemble a low-quality downloader website.

## Brand identity

Product: PlaylistDrop

Tagline: One link. Every track.

Design direction:

- Minimal.

- Modern.

- Clean.

- Developer-inspired.

- Professional.

- Fast.

- Trustworthy.

## Suggested design tokens

Dark theme:

- Background: #09090B

- Surface: #18181B

- Border: #27272A

- Primary text: #FAFAFA

- Secondary text: #A1A1AA

- Primary accent: #22C55E

Use semantic warning, error and success colors.

Create an equally polished light theme.

Treat these as initial design choices, not immutable requirements.

## Design rules

- Avoid excessive gradients.

- Avoid unnecessary glassmorphism.

- Avoid excessive rounded cards.

- Avoid clutter.

- Avoid generic AI-generated SaaS layouts.

- Avoid intrusive animations.

- Use subtle micro-interactions.

- Maintain consistent spacing and typography.

- Ensure sufficient color contrast.

- Respect reduced-motion preferences.

- Use Lucide icons consistently.

## Landing page

Include:

1. Minimal navigation.

2. Product logo.

3. Dark/light theme toggle.

4. Clear hero headline.

5. Short product explanation.

6. Large playlist URL input.

7. Paste button.

8. Fetch Playlist button.

9. Supported formats.

10. Simple explanation of the workflow.

11. Privacy and authorized-use information.

12. FAQ section.

13. Footer.

Primary headline:

Your entire playlist. One download.

Supporting text:

Select your tracks, choose your format and download your playlist together.

## Playlist preview

Display:

- Playlist artwork.

- Playlist title.

- Owner/channel.

- Track count.

- Total duration.

- Availability warnings.

- Selection summary.

Track list should include:

- Selection checkbox.

- Original track position.

- Thumbnail.

- Track title.

- Artist/channel.

- Duration.

- Availability status.

Features:

- Select all.

- Deselect all.

- Search tracks.

- Filter available/unavailable tracks.

- Selected track counter.

- Preserve selections during filtering.

- Disable unavailable tracks.

- Virtualize long lists where necessary.

## Download configuration

Include:

- Audio/video selector.

- Format selector.

- Quality selector.

- Original-quality option.

- Metadata inclusion option where supported.

- Estimated download size.

- Selected track count.

- Authorized-use confirmation.

- Start Download button.

Dynamically update valid quality options when format changes.

Do not offer unsupported combinations.

## Processing screen

Display:

- Overall progress.

- Per-track progress.

- Completed tracks.

- Failed tracks.

- Queue status.

- Current stage.

- Estimated time when available.

- Cancel button.

- Connection status.

## Completion screen

Display:

- Completed playlist summary.

- Successful track count.

- Failed track count.

- Actual archive size.

- Download ZIP button.

- Individual download options.

- Retry failed tracks button.

- Expiration countdown.

- Start another playlist button.

## UI states

Design every state:

- Initial.

- Loading.

- Empty.

- Invalid URL.

- Unsupported playlist.

- Partial metadata.

- Unavailable tracks.

- Network error.

- Rate limited.

- Queue full.

- Processing.

- Cancelled.

- Partial success.

- Complete success.

- Expired.

- Server unavailable.

## Accessibility

Implement:

- Keyboard navigation.

- Visible focus indicators.

- Semantic HTML.

- Screen reader labels.

- Accessible form validation.

- Accessible dialogs.

- Progress announcements.

- Responsive layouts.

- Touch-friendly controls.

## Acceptance criteria

- UI is fully responsive.

- Every interactive element works.

- Loading and error states exist.

- No fake functionality.

- Dark and light modes work.

- Keyboard navigation works.

- Frontend communicates with real APIs.

---

# PHASE 9 — FRONTEND STATE MANAGEMENT AND INTEGRATION

## Objective

Connect the frontend and backend reliably.

## State management

Separate:

- Local UI state.

- Playlist metadata.

- Selected track state.

- Download configuration.

- Job state.

- Server cache.

- Session state.

Use TanStack Query or equivalent for server state where appropriate.

Avoid unnecessary global state.

## API client

Implement a centralized typed API client.

Handle:

- Network failures.

- HTTP timeouts.

- Structured backend errors.

- Invalid responses.

- Request cancellation.

- Duplicate requests.

- Retry policies.

- Authentication/session credentials.

Do not automatically retry non-idempotent job creation without an idempotency key.

## Persistence

Allow users to refresh the page and recover their current job.

Persist only necessary non-sensitive information.

Do not store secret download tokens in insecure browser storage.

Do not permanently retain playlist history unless explicitly enabled in a future feature.

## Estimated file size

For constant-bitrate audio:

Estimated bytes = duration in seconds × bitrate in bits per second / 8

Use the selected tracks only.

Handle unknown durations.

For original audio and video, use available source metadata or display a range.

Clearly label estimates.

## Acceptance criteria

- Frontend and backend are fully integrated.

- Refresh recovery works.

- Invalid API responses are handled.

- Duplicate clicks do not create duplicate jobs.

- Format and quality selections remain valid.

- Browser navigation does not corrupt state.

---

# PHASE 10 — SECURITY, PRIVACY AND ABUSE PREVENTION

## Objective

Harden the application before any public deployment.

## Threat model

Evaluate:

- SSRF.

- Command injection.

- Path traversal.

- Cross-site scripting.

- CSRF.

- Unauthorized job access.

- Insecure direct object references.

- Denial of service.

- Resource exhaustion.

- Malicious metadata.

- Unsafe redirects.

- Dependency vulnerabilities.

- Storage exhaustion.

- Queue flooding.

- Session hijacking.

## Backend security

Implement:

- Strict source URL allowlists.

- Validation of redirects and network destinations.

- Blocking access to private, loopback and link-local networks.

- Network egress restrictions where practical.

- Safe subprocess invocation.

- No shell execution with user input.

- Fixed allowlisted FFmpeg options.

- Safe filename generation.

- Non-root worker execution.

- Restricted filesystem permissions.

- Request body limits.

- Resource limits.

- Job ownership verification.

- Secure random identifiers.

- Expiring download credentials.

Do not allow users to submit arbitrary yt-dlp or FFmpeg arguments.

## Rate limiting

Implement configurable limits for:

- Playlist extraction.

- Job creation.

- Active jobs per session.

- Requests per IP.

- File delivery abuse.

- Concurrent SSE connections.

- Global queue capacity.

Use an in-memory, thread-safe rate limiter for the single-process MVP. Expose a RateLimiter protocol so a Redis-backed implementation can replace it in the production-readiness milestone without changing callers.

Account for trusted reverse proxy configuration.

Do not trust arbitrary forwarded IP headers.

Return HTTP 429 with meaningful retry information.

## Privacy

- Store only necessary temporary data.

- Automatically delete downloaded files.

- Avoid logging full sensitive URLs.

- Redact credentials and tokens.

- Avoid collecting unnecessary personal information.

- Document data retention.

- Provide a privacy policy.

- Provide a terms-of-use page.

- Provide an abuse-reporting mechanism.

## Copyright and source compliance

- Require users to confirm that they are authorized to download the selected content.

- Explain that publicly accessible content is not necessarily authorized for downloading.

- Review applicable source platform terms.

- Do not bypass technical restrictions.

- Do not support DRM circumvention.

- Do not access private content through user cookies or credentials.

- Stop processing when the source explicitly denies access.

- Document the limitations of user authorization confirmation.

- Require a separate compliance review before public launch.

## Acceptance criteria

- Critical security tests pass.

- Unauthorized access is prevented.

- Resource limits are enforced.

- Secrets are not exposed.

- No known unresolved critical security vulnerabilities.

- Compliance limitations are documented.

---

# PHASE 11 — PERFORMANCE AND SCALABILITY

## Objective

Ensure the application remains responsive and predictable under load.

## Optimize playlist extraction

- Use metadata-only extraction.

- Avoid unnecessary per-track requests.

- Use bounded caching for non-sensitive metadata.

- Avoid repeated extraction of identical canonical URLs within a short period.

- Limit extraction concurrency.

- Respect source request limits.

## Optimize media processing

- Avoid unnecessary transcoding.

- Preserve original media when requested.

- Limit FFmpeg threads.

- Limit concurrent media processing.

- Separate API and worker processes.

- Avoid unnecessary file copies.

- Avoid loading large files into memory.

## Capacity planning

Calculate:

- Average file size.

- Maximum file size.

- Temporary storage overhead.

- Archive storage overhead.

- Inbound bandwidth.

- Outbound bandwidth.

- CPU utilization.

- Memory utilization.

- Queue waiting time.

- Concurrent job capacity.

Example workload:

100 tracks × 4 minutes × 320 kbps ≈ 960 MB of final audio.

Temporary source files and archive copies may require substantially more storage.

## Initial configurable limits

- Maximum 50 tracks per job.

- Maximum 20 minutes per track.

- Maximum 4 hours total known playlist duration.

- Maximum 1 GB final output per job.

- Maximum 3 GB temporary disk allocation per job.

- Maximum 2 simultaneous tracks per job.

- Maximum 1 active job per anonymous session.

- Maximum 30 minutes completed file retention.

These are initial engineering assumptions.

Benchmark them and adjust according to available server resources.

Enforce actual byte and duration limits during processing, not just before processing.

## Load testing

Use controlled local media fixtures rather than repeatedly requesting external platforms.

Test:

- 1 simultaneous user.

- 5 simultaneous users.

- 10 simultaneous users.

- 25 simultaneous users.

- Queue saturation.

- Slow downloads.

- Worker failure.

- Disk pressure.

- Backend process restart (jobs must disappear; leftover files must be cleaned).

- Network interruption.

## Acceptance criteria

- API remains responsive under supported load.

- Memory consumption is bounded.

- Storage consumption is bounded.

- Queue backpressure works.

- No unbounded task creation.

- Capacity limits are documented.

---

# PHASE 12 — ERROR HANDLING AND EDGE CASES

## Objective

Systematically identify and handle situations that could break the application.

Create an edge-case test matrix covering all of the following.

## Playlist edge cases

- Invalid URL.

- Unsupported domain.

- Missing playlist identifier.

- Deleted playlist.

- Empty playlist.

- Single-track playlist.

- Private playlist.

- Unlisted playlist.

- Dynamic playlist.

- Playlist with unavailable tracks.

- Playlist with duplicate tracks.

- Playlist with missing metadata.

- Playlist modified after extraction.

- Playlist exceeding track limits.

- Playlist with unknown durations.

## Media edge cases

- Requested quality unavailable.

- Unsupported codec.

- Unsupported format.

- Corrupt source file.

- Corrupt converted file.

- Conversion failure.

- Download timeout.

- Conversion timeout.

- Zero-byte file.

- Missing audio stream.

- Missing video stream.

- Unexpectedly large file.

- Unexpectedly long duration.

- Missing artwork.

- Invalid metadata.

- Unicode filenames.

- Duplicate filenames.

## User interaction edge cases

- Repeatedly clicking Fetch Playlist.

- Repeatedly clicking Start Download.

- No tracks selected.

- Changing format during job creation.

- Refreshing during processing.

- Closing browser during processing.

- Opening multiple tabs.

- Losing internet connection.

- Cancelling during download.

- Cancelling during conversion.

- Cancelling during packaging.

- Retrying failed tracks repeatedly.

- Downloading an expired archive.

- Downloading while cleanup is running.

## Infrastructure edge cases

- FFmpeg unavailable.

- FFprobe unavailable.

- Required JavaScript runtime unavailable.

- Executor saturation.

- Backend process crash (in-memory jobs lost; orphan files remain until cleanup).

- API restart.

- Disk full.

- Filesystem permission denied.

- Storage directory missing.

- Queue full.

- Server timeout.

- DNS failure.

- External source unavailable.

- External source rate limited.

- Dependency behavior changes.

- Container shutdown during processing.

## Required behavior

Every failure must:

- Produce a structured internal error.

- Display an understandable user-facing message.

- Preserve consistent job state.

- Clean up unnecessary temporary files.

- Avoid leaking internal information.

- Allow retry only when appropriate.

## Acceptance criteria

- Edge-case matrix is documented.

- Critical scenarios have automated tests.

- Failures do not crash the entire application.

- Jobs do not remain permanently stuck.

- Cleanup is reliable.

---

# PHASE 13 — COMPLETE TESTING AND QUALITY ASSURANCE

## Objective

Verify functionality, security, accessibility and reliability.

## Backend unit tests

Test:

- URL normalization.

- URL validation.

- Playlist parsing.

- Metadata normalization.

- Format validation.

- Quality validation.

- Filename sanitization.

- Size estimation.

- Job state transitions.

- Retry classification.

- Expiration calculations.

- Authorization checks.

- Resource quotas.

## Backend integration tests

Test:

- FastAPI endpoints.

- In-memory job manager.

- Bounded executor execution.

- Background job lifecycle.

- SSE events.

- File generation.

- FFmpeg conversion using local fixtures.

- ZIP packaging.

- Partial success.

- Cancellation.

- Retry.

- Cleanup.

- Process restart: in-memory jobs gone; orphan files cleaned. Durable worker recovery is out of MVP.

## Frontend tests

Use appropriate maintained tools such as Vitest, React Testing Library and Playwright.

Test:

- URL input.

- Playlist preview.

- Track selection.

- Format selection.

- Quality selection.

- Estimated size.

- Loading states.

- Error states.

- Progress updates.

- Reconnection.

- Completion screen.

- Download actions.

- Expiration.

- Responsive design.

- Accessibility.

## End-to-end scenarios

Scenario 1:

Valid playlist → select all → MP3 → process → download ZIP.

Scenario 2:

Valid playlist → select specific tracks → process → download individual files.

Scenario 3:

Playlist contains unavailable tracks → partial success → download successful files.

Scenario 4:

Temporary failure → retry failed tracks → regenerate archive safely.

Scenario 5:

Start job → refresh browser → recover progress → complete download.

Scenario 6:

Start job → cancel → verify cleanup.

Scenario 7:

Job expires → access denied → verify files deleted.

Scenario 8:

Attempt to access another session's job → access denied.

Scenario 9:

Queue reaches capacity → new job rejected gracefully.

Scenario 10:

Worker crashes during processing → recover or terminate job safely.

## Quality gates

Require:

- Successful production frontend build.

- Successful backend linting.

- Successful type checking.

- Successful unit tests.

- Successful integration tests.

- Successful end-to-end tests for critical flows.

- Dependency vulnerability scanning.

- No unresolved critical bugs.

Target meaningful coverage of critical services rather than relying solely on a coverage percentage.

Document tests that cannot be executed and why.

---

# PHASE 14 — CI FOR THE MVP

## Objective

Make a fresh clone reproducible on Windows 11 and Linux **without Docker**.

## CI pipeline

Configure GitHub Actions (Windows and/or Ubuntu runners) to run:

- Frontend lint.

- Frontend type checking.

- Frontend tests.

- Frontend production build.

- Backend lint.

- Backend type checking.

- Backend tests.

- Integration tests that do not require Redis or Docker.

- Dependency vulnerability scans.

Do not require Docker image builds in this phase.

Do not automatically deploy unreviewed changes to production.

## Acceptance criteria

- Fresh repository clone can be started using documented venv + npm commands.

- Health checks pass on a host with FFmpeg, FFprobe and Deno.

- CI checks pass without Docker, Redis or Celery.

- Secrets remain outside the repository.

---

# PHASE 15 — PRODUCTION-READINESS MILESTONE (NOT MVP)

## Objective

Only after the MVP is complete and explicitly approved: introduce Docker, Redis, Celery or equivalent distributed workers, and production hosting.

This phase must **not** start during initial development.

## Scope

- Docker and Docker Compose for API, optional dedicated worker, Redis, reverse proxy.

- Redis for durable job state, rate limits and pub/sub.

- Celery (or another approved distributed worker) implementing the existing JobManager/QueueManager interfaces.

- Shared storage volume or S3 adapter implementing the existing Storage interface.

- Reverse proxy: Caddy or Nginx with HTTPS.

- Frontend: Vercel or Docker-hosted Next.js; do not stream ZIPs through serverless functions.

- Backend: Docker-compatible VPS.

Evaluate actual hosting costs and restrictions before selecting a provider.

Do not assume free-tier hosting supports sustained media processing.

Do not rewrite core download, conversion, validation or API contract logic in this phase. Swap implementations behind existing abstractions.

## Reverse proxy configuration

Configure:

- HTTPS.

- Secure headers.

- Request size limits.

- API timeouts.

- SSE streaming.

- Disabled buffering for SSE.

- Large file streaming.

- Trusted proxy headers.

- Connection limits.

Avoid routing large archive responses through frontend serverless functions.

## Production environment

Configure:

- Allowed origins.

- Secure sessions.

- Rate limits.

- Worker concurrency.

- Storage quotas.

- File retention.

- Log retention.

- Monitoring.

- Alerting.

- Dependency update strategy.

## Deployment verification

Verify:

- Frontend loads.

- Backend health checks pass.

- HTTPS works.

- API connectivity works.

- SSE works.

- Background jobs work.

- Archive delivery works.

- Large file delivery works.

- Cleanup works.

- Security headers are present.

- Redis, if introduced, is not publicly exposed.

- Resource limits are enforced.

## Rollback strategy

Document:

- Previous image rollback.

- Configuration rollback.

- Worker shutdown.

- Queue draining.

- Job state recovery.

- Emergency service disablement.

Do not launch publicly until compliance, security and capacity reviews are approved.

---

# PHASE 16 — OBSERVABILITY AND MAINTENANCE

## Objective

Detect production problems before they affect large numbers of users.

## Structured logging

Include:

- Request ID.

- Job ID.

- Track entry ID.

- Processing stage.

- Error code.

- Processing duration.

- Retry count.

Exclude:

- Credentials.

- Cookies.

- Secret tokens.

- Sensitive user information.

- Unnecessary full URLs.

## Metrics

Track:

- API request latency.

- API error rate.

- Playlist extraction success rate.

- Playlist extraction duration.

- Job success rate.

- Partial success rate.

- Track failure rate.

- Conversion failure rate.

- Queue depth.

- Queue waiting time.

- Active workers.

- Worker heartbeat.

- CPU usage.

- Memory usage.

- Disk usage.

- Archive size.

- Cleanup failures.

- Source rate-limit errors.

## Alerts

Configure alerts for:

- High disk usage.

- Worker/executor unavailable.

- Queue saturation.

- High failure rate.

- Stale jobs.

- Cleanup failure.

- Repeated extraction failures.

- Critical dependency vulnerabilities.

## Dependency maintenance

yt-dlp and external source behavior can change frequently.

Implement:

- Dependency version tracking.

- Scheduled compatibility checks.

- Opt-in authorized-source smoke tests.

- Controlled dependency upgrades.

- Regression tests before updates.

- Rollback support.

Never update production dependencies blindly.

## Acceptance criteria

- Critical failures are observable.

- Logs are useful and privacy-conscious.

- Resource usage is measurable.

- Maintenance procedures are documented.

---

# PHASE 17 — FINAL PRODUCT REVIEW AND FUTURE ROADMAP

## Objective

Perform a complete review before declaring the MVP ready.

## Final audit

Review:

- Architecture.

- Code quality.

- API design.

- Frontend design.

- Accessibility.

- Error handling.

- Security.

- Privacy.

- Source compliance.

- Performance.

- Storage management.

- Queue management.

- Deployment.

- Monitoring.

- Documentation.

- Test coverage.

- Known limitations.

Remove:

- Dead code.

- Unused dependencies.

- Debug statements.

- Temporary test files.

- Mock production responses.

- Placeholder UI.

- Hardcoded credentials.

- Unnecessary configuration.

## Future features

Only implement after the MVP is stable:

- Advanced video downloading.

- Larger playlist support.

- Progressive Web App.

- Browser extension.

- Optional user accounts.

- Optional download history.

- Multiple playlist processing.

- Object storage integration.

- Distributed worker pools.

- Advanced metadata editing.

- Export playlist manifests.

- Desktop application for authorized local media processing.

- Additional explicitly permitted media sources.

Do not introduce future features that undermine MVP stability.

## Definition of done

The MVP is complete only when:

- A user can submit a supported playlist URL.

- Actual playlist metadata is displayed.

- Users can select tracks.

- Users can choose valid formats and quality.

- Authorized media processing works.

- Background jobs work via the bounded in-process executor.

- Real-time progress works (SSE with polling fallback).

- ZIP delivery works.

- Individual file delivery works.

- Partial success works.

- Retry works.

- Cancellation works.

- Browser refresh recovery works **while the backend process remains running**.

- Temporary files expire.

- Resource limits are enforced.

- Security controls are verified.

- Automated tests pass.

- A fresh clone starts with documented Windows venv + npm commands (no Docker).

- Known limitations are documented, including that **in-memory jobs do not survive backend restarts**.

- No unresolved critical bugs remain.

---

# FINAL INSTRUCTION TO CURSOR

Do not start implementing the entire application immediately.

This document is the source of product and architecture requirements.

**MVP-first:** native Windows 11, Python venv, FastAPI, Next.js, in-process bounded jobs, in-memory state, local disk. No Docker, Redis, Celery or PostgreSQL until the production-readiness milestone is explicitly approved.

If the repository already contains Docker, Redis or Celery artifacts from an earlier plan, do not expand them. After architecture approval, align the codebase with this document; until then, **do not start implementation of the revised architecture**.

Work strictly phase by phase. Preserve all functional, security, validation, error-handling, edge-case, testing and quality requirements in this prompt while simplifying infrastructure.

Prioritize reliability, security, maintainability and actual functionality over speed of implementation.

Never claim that the application is production-ready unless the relevant tests and deployment checks have actually been completed. In-memory MVP job state is not a production multi-instance deployment.
