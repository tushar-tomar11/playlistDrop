from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TrackPreview(BaseModel):
    entry_id: str
    source_video_id: str | None
    position: int = Field(ge=1)
    title: str | None
    artist: str | None
    duration_seconds: int | None = Field(default=None, ge=0)
    thumbnail_url: str | None
    availability: Literal["available", "unavailable", "unknown"]
    availability_reason: str | None
    canonical_url: str | None


class PlaylistPreview(BaseModel):
    playlist_id: str
    title: str | None
    description: str | None
    owner_name: str | None
    thumbnail_url: str | None
    canonical_url: str
    playlist_type: Literal["standard", "music", "unlisted_public", "unknown"]
    total_discovered: int = Field(ge=0)
    total_available: int = Field(ge=0)
    total_unavailable: int = Field(ge=0)
    total_known_duration_seconds: int | None = Field(default=None, ge=0)
    unknown_duration_count: int = Field(ge=0)
    truncated: bool
    warnings: list[str]
    tracks: list[TrackPreview]


class ResolveRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
