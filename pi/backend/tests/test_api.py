from fastapi.testclient import TestClient

from app.main import create_app
from conftest import MANAGER_HASH, login_manager
from app.messages import handle_message


def test_rest_and_websocket(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        login_manager(client)
        assert client.get("/api/health").json() == {"ok": True, "mqtt": False}
        assert len(client.get("/api/tools").json()) == 5
        assert client.get("/api/state").json() == {"borrow_minutes": 120}

        # giả lập một bản tin từ ESP32 đi qua handler
        handle_message(app.state.db, app.state.state, "lab/kioskA/card",
                       b'{"eid":"E1-1","uid":"04A1B2C3"}')
        assert client.get("/api/state").json()["card"]["uid"] == "04A1B2C3"
        ev = client.get("/api/events?limit=5").json()
        assert [e["eid"] for e in ev] == ["E1-1"]

        with client.websocket_connect("/ws") as ws:
            assert ws.receive_json()["card"]["uid"] == "04A1B2C3"   # nhận state ngay khi nối


def test_events_limit_is_clamped(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        login_manager(client)
        assert client.get("/api/events?limit=-5").status_code == 200
        assert client.get("/api/events?limit=99999").status_code == 200


def test_web_ui_served(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        login_manager(client)
        r = client.get("/")
        assert r.status_code == 200 and "html" in r.headers["content-type"]
        assert client.get("/api/health").status_code == 200   # API không bị web che


def test_pi_temperature(tmp_path):
    from app.main import pi_temp, view_for
    f = tmp_path / "temp"
    f.write_text("45277\n")
    assert pi_temp(f) == 45.3
    assert pi_temp(tmp_path / "khong-co") is None
    assert "pi" not in view_for({"pi": {"temp": 45.3}}, "student")
    assert view_for({"pi": {"temp": 45.3}}, "manager")["pi"]["temp"] == 45.3
