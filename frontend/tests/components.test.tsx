import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CassetteDeck } from "@/components/cassette-deck";
import { CompletionPanel } from "@/components/completion-panel";
import { DownloadConfig } from "@/components/download-config";
import { ErrorBanner } from "@/components/error-banner";
import { PlaylistPreviewPanel } from "@/components/playlist-preview";
import { ProcessingPanel } from "@/components/processing-panel";
import { ApiError } from "@/lib/api";
import type { JobFile, JobSnapshot, PlaylistPreview } from "@/lib/types";

const samplePlaylist: PlaylistPreview = {
  playlist_id: "PL1234567890",
  title: "Retro Mixtape",
  description: null,
  owner_name: "Test Channel",
  thumbnail_url: null,
  canonical_url: "https://www.youtube.com/playlist?list=PL1234567890",
  playlist_type: "playlist",
  total_discovered: 2,
  total_available: 1,
  total_unavailable: 1,
  total_known_duration_seconds: 180,
  unknown_duration_count: 0,
  truncated: false,
  warnings: [],
  playlist_ref: "ref_12345678",
  playlist_ref_expires_at: "2026-12-26T12:00:00Z",
  tracks: [
    {
      entry_id: "e1",
      source_video_id: "dQw4w9WgXcQ",
      position: 1,
      title: "Available Song",
      artist: "Artist A",
      duration_seconds: 180,
      thumbnail_url: null,
      availability: "available",
      availability_reason: null,
      canonical_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    },
    {
      entry_id: "e2",
      source_video_id: "aaaaaaaaaaa",
      position: 2,
      title: "Unavailable Song",
      artist: "Artist B",
      duration_seconds: null,
      thumbnail_url: null,
      availability: "unavailable",
      availability_reason: "Private video",
      canonical_url: null,
    },
  ],
};

describe("PlaylistPreviewPanel", () => {
  it("renders playlist tracks and toggles selection", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <PlaylistPreviewPanel
        playlist={samplePlaylist}
        selected={new Set(["e1"])}
        onChangeSelected={onChange}
      />,
    );

    expect(screen.getByText("Retro Mixtape")).toBeInTheDocument();
    expect(screen.getByText("Available Song")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /clear/i }));
    expect(onChange).toHaveBeenCalledWith(new Set());
  });
});

describe("DownloadConfig", () => {
  it("enables Start download only when authorized and tracks selected", async () => {
    const user = userEvent.setup();
    const onStart = vi.fn();
    const { rerender } = render(
      <DownloadConfig
        selectedTracks={[samplePlaylist.tracks[0]]}
        format="mp3"
        quality="192"
        includeMetadata={true}
        authorized={false}
        busy={false}
        onFormat={vi.fn()}
        onQuality={vi.fn()}
        onMetadata={vi.fn()}
        onAuthorized={vi.fn()}
        onStart={onStart}
      />,
    );

    expect(screen.getByRole("button", { name: /start download/i })).toBeDisabled();

    rerender(
      <DownloadConfig
        selectedTracks={[samplePlaylist.tracks[0]]}
        format="mp3"
        quality="192"
        includeMetadata={true}
        authorized={true}
        busy={false}
        onFormat={vi.fn()}
        onQuality={vi.fn()}
        onMetadata={vi.fn()}
        onAuthorized={vi.fn()}
        onStart={onStart}
      />,
    );

    const btn = screen.getByRole("button", { name: /start download/i });
    expect(btn).toBeEnabled();
    await user.click(btn);
    expect(onStart).toHaveBeenCalledTimes(1);
  });
});

describe("CassetteDeck", () => {
  it("switches retro cassette shell themes interactively", async () => {
    const user = userEvent.setup();
    render(
      <CassetteDeck
        mode="dubbing"
        completed={2}
        failed={0}
        total={10}
        format="mp3"
        quality="192"
      />,
    );

    const ddBtn = screen.getByRole("button", { name: /doordarshan teal/i });
    expect(ddBtn).toHaveAttribute("aria-pressed", "false");
    await user.click(ddBtn);
    expect(ddBtn).toHaveAttribute("aria-pressed", "true");
  });
});

describe("ProcessingPanel", () => {
  it("shows live progress, cassette deck, failure reasons, and cancel action", async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();
    const job: JobSnapshot = {
      job_id: "job_proc",
      status: "PROCESSING",
      created_at: "2026-12-25T10:00:00Z",
      updated_at: "2026-12-25T10:00:10Z",
      expires_at: "2026-12-25T10:30:00Z",
      output_format: "mp3",
      quality: "192",
      seq: 3,
      stage: "PROCESSING",
      progress: 50,
      eta_seconds: 30,
      archive_available: false,
      tracks: [
        { entry_id: "e1", state: "COMPLETED", title: "Track One", error: null },
        {
          entry_id: "e2",
          state: "FAILED",
          title: "Track Two",
          error: "TRACK_GEO_BLOCKED",
          error_code: "TRACK_GEO_BLOCKED",
          error_message: "Blocked in your region by the uploader or music label.",
          error_retryable: false,
        },
      ],
      errors: ["Blocked in your region by the uploader or music label."],
    };

    render(
      <ProcessingPanel
        job={job}
        connection="sse"
        onCancel={onCancel}
        cancelling={false}
      />,
    );

    expect(screen.getByTestId("cassette-deck")).toHaveAttribute("data-deck-mode", "jammed");
    expect(screen.getByRole("progressbar")).toBeInTheDocument();
    expect(screen.getAllByText(/Blocked in your region/i).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /cancel/i }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });
});

describe("CompletionPanel & ErrorBanner", () => {
  it("renders partial completion, ZIP link, failure reasons, and retry action", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    const job: JobSnapshot = {
      job_id: "job_done",
      status: "PARTIALLY_COMPLETED",
      created_at: "2026-12-25T10:00:00Z",
      updated_at: "2026-12-25T10:01:00Z",
      expires_at: "2026-12-25T10:31:00Z",
      output_format: "mp3",
      quality: "192",
      seq: 8,
      stage: "PARTIALLY_COMPLETED",
      progress: 100,
      eta_seconds: null,
      archive_available: true,
      tracks: [
        { entry_id: "e1", state: "COMPLETED", title: "Track One", error: null },
        {
          entry_id: "e2",
          state: "FAILED",
          title: "Track Two",
          error: "SOURCE_RATE_LIMITED",
          error_code: "SOURCE_RATE_LIMITED",
          error_message: "YouTube is temporarily rate limiting requests. Try again shortly.",
          error_retryable: true,
        },
      ],
      errors: ["YouTube is temporarily rate limiting requests. Try again shortly."],
    };
    const files: JobFile[] = [
      {
        file_id: "e1",
        entry_id: "e1",
        display_name: "01 - Track One.mp3",
        size_bytes: 102400,
        content_type: "audio/mpeg",
        download_path: "/api/v1/jobs/job_done/files/e1",
      },
    ];

    render(
      <CompletionPanel
        job={job}
        files={files}
        onRetry={onRetry}
        onAnother={vi.fn()}
        retrying={false}
      />,
    );

    expect(screen.getByText("Partial download ready")).toBeInTheDocument();
    expect(screen.getByText("01 - Track One.mp3")).toBeInTheDocument();
    expect(screen.getByText(/temporarily rate limiting requests/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry failed/i }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("renders accessible alert banner for API errors", () => {
    render(<ErrorBanner error={new ApiError(429, "RATE_LIMITED", "Too many requests.", true)} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Too many requests.");
    expect(alert).toHaveTextContent("You can try again.");
  });
});

describe("Direct signed ZIP link & cold-start wake-up notice", () => {
  it("uses job.archive_download_url when present", () => {
    const job: JobSnapshot = {
      job_id: "job_direct",
      status: "COMPLETED",
      created_at: "2026-12-26T10:00:00Z",
      updated_at: "2026-12-26T10:01:00Z",
      expires_at: "2026-12-26T10:31:00Z",
      output_format: "mp3",
      quality: "192",
      seq: 5,
      stage: "COMPLETED",
      progress: 100,
      eta_seconds: null,
      archive_available: true,
      archive_download_url: "https://backend.example.com/api/v1/jobs/job_direct/archive?dl_token=123.abc",
      tracks: [{ entry_id: "e1", state: "COMPLETED", title: "Track One", error: null }],
      errors: [],
    };
    render(
      <CompletionPanel
        job={job}
        files={[]}
        onRetry={vi.fn()}
        onAnother={vi.fn()}
        retrying={false}
      />,
    );
    const link = screen.getByRole("link", { name: /download zip/i });
    expect(link).toHaveAttribute(
      "href",
      "https://backend.example.com/api/v1/jobs/job_direct/archive?dl_token=123.abc",
    );
  });

  it("shows cold-start wake-up notice when initial session takes >4s", async () => {
    vi.useFakeTimers();
    const origMatchMedia = window.matchMedia;
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      value: vi.fn().mockImplementation(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })),
    });
    try {
      const { QueryClient, QueryClientProvider } = await import("@tanstack/react-query");
      const { DropApp } = await import("@/components/drop-app");
      const { act } = await import("@testing-library/react");
      const fetchSpy = vi
        .spyOn(globalThis, "fetch")
        .mockImplementation(() => new Promise(() => {}));
      const qc = new QueryClient();
      render(
        <QueryClientProvider client={qc}>
          <DropApp />
        </QueryClientProvider>,
      );
      expect(screen.queryByTestId("cold-start-notice")).not.toBeInTheDocument();
      await act(async () => {
        vi.advanceTimersByTime(4100);
      });
      expect(screen.getByTestId("cold-start-notice")).toHaveTextContent(/warming up the tape deck/i);
      fetchSpy.mockRestore();
    } finally {
      Object.defineProperty(window, "matchMedia", { writable: true, value: origMatchMedia });
      vi.useRealTimers();
    }
  });
});

describe("CassetteAudioPlayer (retro radio + live track playback)", () => {
  it("starts in standby, plays Bharat Lo-Fi Radio in Auto mode while waiting, and switches modes", async () => {
    const user = userEvent.setup();
    const { CassetteAudioPlayer } = await import("@/components/cassette-audio-player");
    render(
      <CassetteAudioPlayer
        tracks={[
          { entry_id: "e1", state: "DOWNLOADING", title: "Chaiyya Chaiyya", error: null },
        ]}
      />,
    );

    const led = screen.getByTestId("audio-led-readout");
    expect(led).toHaveTextContent(/standby/i);

    await user.click(screen.getByRole("button", { name: /listen while dubbing/i }));
    expect(screen.getByRole("button", { name: /pause audio/i })).toBeInTheDocument();
    expect(led).toHaveTextContent(/on air · bharat lo-fi radio \(waiting for track 1/i);

    await user.click(screen.getByRole("button", { name: /lo-fi radio/i }));
    expect(screen.getByRole("button", { name: /lo-fi radio/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(led).toHaveTextContent(/fm 88\.9/i);

    await user.click(screen.getByRole("button", { name: /my tracks/i }));
    expect(led).toHaveTextContent(/waiting for track 1 to finish/i);

    const muteBtn = screen.getByRole("button", { name: /mute audio/i });
    await user.click(muteBtn);
    expect(screen.getByRole("button", { name: /unmute audio/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("plays completed tracks via stream_url and advances with Next track", async () => {
    const user = userEvent.setup();
    const playSpy = vi
      .spyOn(HTMLMediaElement.prototype, "play")
      .mockImplementation(() => Promise.resolve());
    const pauseSpy = vi
      .spyOn(HTMLMediaElement.prototype, "pause")
      .mockImplementation(() => {});
    const loadSpy = vi
      .spyOn(HTMLMediaElement.prototype, "load")
      .mockImplementation(() => {});
    try {
      const { CassetteAudioPlayer } = await import("@/components/cassette-audio-player");
      render(
        <CassetteAudioPlayer
          tracks={[
            {
              entry_id: "e1",
              state: "COMPLETED",
              title: "Tauba Tauba",
              error: null,
              stream_url: "https://backend.example.com/api/v1/jobs/j1/files/e1?inline=1&dl_token=t1",
            },
            {
              entry_id: "e2",
              state: "COMPLETED",
              title: "Kesariya",
              error: null,
              stream_url: "https://backend.example.com/api/v1/jobs/j1/files/e2?inline=1&dl_token=t2",
            },
          ]}
        />,
      );

      await user.click(screen.getByRole("button", { name: /listen while dubbing/i }));
      const led = screen.getByTestId("audio-led-readout");
      const audio = screen.getByTestId("cassette-track-audio") as HTMLAudioElement;
      expect(led).toHaveTextContent("NOW PLAYING · 01 Tauba Tauba");
      expect(audio.getAttribute("src")).toBe(
        "https://backend.example.com/api/v1/jobs/j1/files/e1?inline=1&dl_token=t1",
      );

      await user.click(screen.getByRole("button", { name: /next track/i }));
      expect(led).toHaveTextContent("NOW PLAYING · 02 Kesariya");
      expect(audio.getAttribute("src")).toBe(
        "https://backend.example.com/api/v1/jobs/j1/files/e2?inline=1&dl_token=t2",
      );
    } finally {
      playSpy.mockRestore();
      pauseSpy.mockRestore();
      loadSpy.mockRestore();
    }
  });
});
