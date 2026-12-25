from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class CreateJobRequest(BaseModel):
    model_config = {"extra": "forbid"}

    playlist_ref: str = Field(min_length=8, max_length=128)
    entry_ids: list[str] = Field(min_length=1, max_length=150)
    media_type: Literal["audio"] = "audio"
    output_format: str
    quality: str
    include_metadata: bool = True
    authorization_confirmed: bool

    @field_validator("entry_ids")
    @classmethod
    def no_url_entries(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("duplicate entry ids")
        for item in value:
            if "://" in item or ".." in item:
                raise ValueError("invalid entry id")
        return value
