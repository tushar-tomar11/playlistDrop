import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_default_settings_load() -> None:
    settings = Settings(_env_file=None)
    assert settings.max_playlist_size == 150
    assert settings.api_prefix == "/api/v1"
    assert "http://127.0.0.1:3000" in settings.allowed_origin_list
    assert not hasattr(settings, "redis_url")


def test_unknown_redis_setting_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, redis_url="redis://127.0.0.1:6379/0")


def test_invalid_max_playlist_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, max_playlist_size=0)


def test_api_prefix_requires_slash() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_prefix="api/v1")
