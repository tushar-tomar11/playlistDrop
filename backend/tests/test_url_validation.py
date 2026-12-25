import pytest
from app.services.url_validation import normalize_playlist_url
from app.utils.errors import AppError

VALID = "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890"


def test_normalizes_tracking_and_www() -> None:
    result = normalize_playlist_url(
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890&si=abc&feature=share"
    )
    assert result.canonical_url == VALID
    assert result.playlist_id == "PLabcdefghijk1234567890"


def test_watch_url_with_list() -> None:
    result = normalize_playlist_url(
        "https://www.youtube.com/watch?v=dQw4w9wgGcQ&list=PLabcdefghijk1234567890"
    )
    assert result.canonical_url == VALID


def test_youtu_be_with_list() -> None:
    result = normalize_playlist_url(
        "https://youtu.be/dQw4w9wgGcQ?list=PLabcdefghijk1234567890"
    )
    assert result.canonical_url.endswith("list=PLabcdefghijk1234567890")


def test_music_host() -> None:
    result = normalize_playlist_url(
        "https://music.youtube.com/playlist?list=PLabcdefghijk1234567890"
    )
    assert result.host == "music.youtube.com"
    assert result.playlist_type == "music"
    assert "music.youtube.com" in result.canonical_url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "http://www.youtube.com/playlist?list=PLabcdefghijk1234567890",
        "https://evil.example/playlist?list=PLabcdefghijk1234567890",
        "https://www.youtube.com.evil.com/playlist?list=PLabcdefghijk1234567890",
        "https://127.0.0.1/playlist?list=PLabcdefghijk1234567890",
        "https://169.254.169.254/playlist?list=PLabcdefghijk1234567890",
        "file:///etc/passwd",
        "https://user:pass@www.youtube.com/playlist?list=PLabcdefghijk1234567890",
        "ftp://www.youtube.com/playlist?list=PLabcdefghijk1234567890",
        "https://www.youtube.com/playlist",
        "https://www.youtube.com/playlist?list=not-valid",
        "javascript:alert(1)",
        "https://www.youtube.com/playlist?list=PLabcdefghijk1234567890 " + ("x" * 3000),
    ],
)
def test_rejects_unsafe_or_invalid(url: str) -> None:
    with pytest.raises(AppError) as exc:
        normalize_playlist_url(url)
    assert exc.value.code in {"INVALID_URL", "UNSUPPORTED_SOURCE"}
    assert "yt-dlp" not in exc.value.user_message.lower()


@pytest.mark.parametrize(
    "list_id",
    ["RDxxxxxxxxxxxxxxxxxxxx", "WL", "LLxxxxxxxxxxxxxxxxxxxx", "UUxxxxxxxxxxxxxxxxxxxx"],
)
def test_rejects_mix_and_login_playlists(list_id: str) -> None:
    with pytest.raises(AppError) as exc:
        normalize_playlist_url(f"https://www.youtube.com/playlist?list={list_id}")
    assert exc.value.code == "UNSUPPORTED_PLAYLIST_TYPE"
