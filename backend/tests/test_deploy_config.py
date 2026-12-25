import pytest
from app.api.middleware import cookie_secure
from app.core.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError


def test_cookie_samesite_defaults_to_lax() -> None:
    settings = Settings(_env_file=None)
    assert settings.session_cookie_samesite == "lax"


def test_cookie_samesite_none_is_accepted_case_insensitively() -> None:
    settings = Settings(_env_file=None, session_cookie_samesite="None")  # type: ignore[arg-type]
    assert settings.session_cookie_samesite == "none"
    assert settings.session_cookie_secure is True
    assert cookie_secure(settings) is True


def test_cookie_samesite_invalid_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, session_cookie_samesite="sometimes")  # type: ignore[arg-type]


def test_storage_root_alias(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STORAGE_PATH", raising=False)
    monkeypatch.setenv("STORAGE_ROOT", "/tmp/playlistdrop-storage")
    settings = Settings(_env_file=None)
    assert settings.storage_path == "/tmp/playlistdrop-storage"


def test_frontend_url_is_allowed_cors_origin() -> None:
    settings = Settings(
        _env_file=None,
        frontend_url="https://playlistdrop-livid.vercel.app/",
        allowed_origins="http://127.0.0.1:3000",
    )
    assert "https://playlistdrop-livid.vercel.app" in settings.allowed_origin_list
    assert settings.allowed_origin_list.count("http://127.0.0.1:3000") == 1


def test_session_cookie_cross_site_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SESSION_COOKIE_SAMESITE", "none")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FRONTEND_URL", "https://playlistdrop-livid.vercel.app")
    get_settings.cache_clear()
    try:
        application = create_app()
        with TestClient(application, base_url="https://testserver") as client:
            response = client.get(
                "/api/v1/session",
                headers={"Origin": "https://playlistdrop-livid.vercel.app"},
            )
        assert response.status_code == 200
        cookie = response.headers.get("set-cookie", "").lower()
        assert "samesite=none" in cookie
        assert "secure" in cookie
        assert "httponly" in cookie
        assert (
            response.headers.get("access-control-allow-origin")
            == "https://playlistdrop-livid.vercel.app"
        )
        assert response.headers.get("access-control-allow-credentials") == "true"
    finally:
        get_settings.cache_clear()


def test_session_cookie_local_dev_stays_lax(client: TestClient) -> None:
    response = client.get("/api/v1/session")
    cookie = response.headers.get("set-cookie", "").lower()
    assert "samesite=lax" in cookie
    assert "secure" not in cookie
