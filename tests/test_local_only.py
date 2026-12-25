"""The app's API is unauthenticated, so only its own local UI may call it."""

import pytest

pytest.importorskip("fastapi", reason="needs requirements-app.txt")

from fastapi.testclient import TestClient

from app import main, server
from app.api import data

UI = "http://localhost:8741"


@pytest.fixture
def day_dir(tmp_path, monkeypatch):
    """Point the app at a throwaway data dir holding one collected day."""
    day = tmp_path / "2026-01-01"
    day.mkdir()
    (day / "posts.json").write_text("{}")
    monkeypatch.setattr(server, "FEED_DATA_DIR", tmp_path)
    monkeypatch.setattr(server, "get_collected_data_dir", lambda: tmp_path)
    monkeypatch.setattr(data, "_DATA_DIR", lambda: tmp_path)
    return day


@pytest.fixture
def client(day_dir):
    return TestClient(server.create_app(), base_url=UI)


def test_ui_can_load_read_and_delete(client, day_dir):
    assert client.get("/").status_code == 200
    assert client.get("/api/data/runs").status_code == 200
    assert client.get("/feed_data/2026-01-01/posts.json").status_code == 200
    res = client.delete("/api/data/path/2026-01-01", headers={"Origin": UI})
    assert res.status_code == 200
    assert not day_dir.exists()


@pytest.mark.parametrize(
    "origin", ["https://evil.example", "null", "http://localhost:3000", "http://localhost.evil.example:8741"]
)
def test_other_sites_cannot_delete(client, day_dir, origin):
    res = client.delete("/api/data/path/2026-01-01", headers={"Origin": origin})
    assert res.status_code == 403
    assert day_dir.exists()


def test_other_sites_get_no_cors_grant(client):
    res = client.options(
        "/api/data/path/2026-01-01",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "DELETE"},
    )
    assert res.status_code == 403
    assert "access-control-allow-origin" not in res.headers


@pytest.mark.parametrize("host", ["evil.example:8741", "192.168.1.20:8741", "[bad"])
def test_non_local_host_is_rejected(client, host):
    res = client.get("/feed_data/2026-01-01/posts.json", headers={"Host": host})
    assert res.status_code == 403


def test_server_binds_to_loopback(monkeypatch):
    seen = {}
    monkeypatch.setattr(server, "create_app", lambda: None)
    monkeypatch.setattr(main.uvicorn, "run", lambda app, **kw: seen.update(kw))
    main.run_uvicorn(8741)
    assert seen["host"] == "127.0.0.1"
