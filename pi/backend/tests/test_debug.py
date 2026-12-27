from fastapi.testclient import TestClient

from app.main import create_app
from conftest import MANAGER_HASH, login_manager


def test_debug_reset_and_outputs(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        assert client.post("/api/debug/reset").status_code in (401, 403)      # chưa đăng nhập
        login_manager(client)
        db = app.state.db
        db.execute("INSERT INTO users (mssv, name, created_at) VALUES ('1', 'A', 'x')")
        db.execute("INSERT INTO transactions (user_id, tool_id, status) VALUES (1, 1, 'borrowed')")
        db.execute("INSERT INTO alerts (kind, message, created_at) VALUES ('fault', 'm', 'x')")
        db.execute("UPDATE tools SET qty_available=0, faulty=1 WHERE id=1")

        assert client.post("/api/debug/reset").json()["ok"]
        assert db.query("SELECT * FROM transactions") == [] and db.query("SELECT * FROM alerts") == []
        assert db.query("SELECT qty_available, qty_total, faulty FROM tools WHERE id=1") == [
            {"qty_available": 1, "qty_total": 1, "faulty": 0}]
        assert len(db.query("SELECT * FROM users")) == 1
        assert len(list((tmp_path / "sao-luu-debug").glob("*.db"))) == 1

        assert client.post("/api/debug/beep").status_code == 503              # ESP32 offline
        sent = []
        app.state.mqtt = object()
        app.state.state["status"] = {"value": "online"}
        app.state.rules.publish = lambda topic, payload: sent.append((topic, payload))
        for action in ("lamp_on", "lamp_off", "beep", "unlock", "lock"):
            assert client.post("/api/debug/" + action).status_code == 200
        assert [p.get("lamp", p.get("beep", p.get("action"))) for _, p in sent] == [1, 0, 1, "unlock", "lock"]
        assert client.post("/api/debug/bay").status_code == 422
        app.state.mqtt = None
