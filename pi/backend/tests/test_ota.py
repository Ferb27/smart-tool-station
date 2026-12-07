# T34: cập nhật firmware ESP32 qua Wi-Fi (phía backend). ESP32 giả: nhận lệnh, tải file, tự kiểm SHA-256.
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.messages import handle_message
from conftest import MANAGER_HASH, login_manager

BIN = b"firmware-gia" * 1000


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("OTA_DIR", str(tmp_path / "ota"))
    (tmp_path / "ota").mkdir()
    (tmp_path / "ota" / "esp32.bin").write_bytes(BIN)
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        login_manager(client)
        sent = []
        app.state.rules.publish = lambda topic, payload: sent.append((topic, payload))
        esp_online(app, "0.3.0", 5)
        yield app, client, sent


def esp_online(app, version, boot, kind="boot", **extra):
    handle_message(app.state.db, app.state.state, "lab/ctrl/status", b"online", app.state.rules)
    handle_message(app.state.db, app.state.state, "lab/ctrl/ota/status",
                   json.dumps(dict({"state": kind, "version": version, "boot": boot}, **extra)).encode(), app.state.rules)


def alerts(app):
    return [a["kind"] for a in app.state.db.query("SELECT kind FROM alerts ORDER BY id")]


def test_success_flow_with_token_download(env):
    app, client, sent = env
    r = client.post("/api/ota/start", json={"version": "0.3.1"})
    assert r.status_code == 200
    topic, cmd = sent[0]
    assert topic == "lab/ctrl/ota" and cmd["version"] == "0.3.1"
    assert cmd["sha256"] == hashlib.sha256(BIN).hexdigest()

    path = cmd["url"].split("8000")[1]                     # /ota/esp32.bin?t=...
    anon = TestClient(app)                                 # ESP32 không có cookie
    got = anon.get(path)
    assert got.status_code == 200 and got.content == BIN
    assert hashlib.sha256(got.content).hexdigest() == cmd["sha256"]
    assert anon.get("/ota/esp32.bin?t=sai").status_code == 403
    assert anon.get("/ota/esp32.bin").status_code == 403

    esp_online(app, "0.3.1", 6)                            # khởi động lại, chạy bản mới
    assert app.state.ota.info["state"] == "ok" and app.state.ota.info["fw"] == "0.3.1"
    assert alerts(app) == ["ota_ok"]
    assert anon.get(path).status_code == 403               # mã hết tác dụng sau khi xong


def test_rollback_is_reported(env):
    app, client, sent = env
    client.post("/api/ota/start", json={"version": "0.3.1"})
    esp_online(app, "0.3.0", 7)                            # bản mới hỏng, bootloader quay về 0.3.0
    assert app.state.ota.info["state"] == "failed"
    assert alerts(app) == ["ota_failed"]


def test_reconnect_without_reboot_is_not_a_result(env):
    app, client, sent = env
    client.post("/api/ota/start", json={"version": "0.3.1"})
    esp_online(app, "0.3.0", 5)                            # chỉ nối lại MQTT, boot không đổi
    assert app.state.ota.info["state"] == "sent" and alerts(app) == []


def test_esp32_reports_failure_and_timeout(env):
    app, client, sent = env
    client.post("/api/ota/start", json={"version": "0.3.1"})
    esp_online(app, "0.3.0", 5, kind="failed", err="sha256")
    assert alerts(app) == ["ota_failed"] and "sha256" in app.state.ota.info["detail"]

    client.post("/api/ota/start", json={"version": "0.3.2"})
    app.state.ota.clock = lambda: 1e12                     # 5 phút không ai trả lời
    app.state.ota.tick()
    assert alerts(app) == ["ota_failed", "ota_failed"]


def test_refusals(env, tmp_path):
    app, client, sent = env
    assert client.post("/api/ota/start", json={"version": "abc"}).status_code == 400
    assert client.post("/api/ota/start", json={"version": "0.3.0"}).status_code == 409     # cùng bản đang chạy
    app.state.rules.session = {"user_id": 1, "expires": 1e12}                               # có người đang dùng
    assert client.post("/api/ota/start", json={"version": "0.3.1"}).status_code == 409
    app.state.rules.session = None
    app.state.state["status"]["value"] = "offline"
    assert client.post("/api/ota/start", json={"version": "0.3.1"}).status_code == 503
    app.state.state["status"]["value"] = "online"
    app.state.ota.file.unlink()
    assert client.post("/api/ota/start", json={"version": "0.3.1"}).status_code == 404
    assert sent == []                                       # không lần nào phát lệnh
    assert TestClient(app).post("/api/ota/start", json={"version": "0.3.1"}).status_code == 401


def test_students_do_not_see_ota_state(env):
    from app.main import view_for
    app, client, sent = env
    assert "ota" in view_for(app.state.state, "manager") and "ota" not in view_for(app.state.state, "student")
