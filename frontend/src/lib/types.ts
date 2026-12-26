export type TrackAvailability = "available" | "unavailable" | "unknown";

export type TrackPreview = {
  entry_id: string;
  source_video_id: string | null;
  position: number;
  title: string | null;
  artist: string | null;
  duration_seconds: number | null;
  thumbnail_url: string | null;
  availability: TrackAvailability;
  availability_reason: string | null;
  canonical_url: string | null;
};

export type PlaylistPreview = {
  playlist_id: string;
  title: string | null;
  description: string | null;
  owner_name: string | null;
  thumbnail_url: string | null;
  canonical_url: string;
  playlist_type: string;
  total_discovered: number;
  total_available: number;
  total_unavailable: number;
  total_known_duration_seconds: number | null;
  unknown_duration_count: number;
  truncated: boolean;
  warnings: string[];
  tracks: TrackPreview[];
  playlist_ref: string;
  playlist_ref_expires_at: string;
};

export type JobTrack = {
  entry_id: string;
  state: string;
  title: string | null;
  error: string | null;
  error_code?: string | null;
  error_message?: string | null;
  error_retryable?: boolean;
  stream_url?: string | null;
};

export type JobSnapshot = {
  job_id: string;
  status: string;
  created_at: string | null;
  updated_at: string | null;
  expires_at: string | null;
  output_format: string;
  quality: string;
  seq: number;
  stage: string;
  progress: number | null;
  eta_seconds: number | null;
  completed_tracks?: number;
  failed_tracks?: number;
  archive_available: boolean;
  archive_download_url?: string | null;
  tracks: JobTrack[];
  errors: string[];
};

export type JobAccepted = {
  job_id: string;
  status: string;
  expires_at: string | null;
};

export type JobFile = {
  file_id: string;
  entry_id: string;
  display_name: string;
  size_bytes: number | null;
  content_type: string;
  download_path: string;
};
