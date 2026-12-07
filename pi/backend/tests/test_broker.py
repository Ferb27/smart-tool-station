# Thử với broker MQTT thật (amqtt chạy trong tiến trình) + script giả lập ESP32.
# Chưa dùng Mosquitto thật nên ACL, user/password và retained của Mosquitto chưa được thử ở đây.
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.db import Database
from app.mqtt_client import MqttService

from conftest import PORT
SIM = Path(__file__).resolve().parents[1] / "tools" / "sim_esp32.py"


def wait_for(cond, timeout=8):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


def run_sim(*extra):
    return subprocess.run([sys.executable, str(SIM), "--port", str(PORT), *extra],
                          capture_output=True, text=True, timeout=30)


def test_sim_events_reach_sqlite_and_dedup(broker, tmp_path):
    db, state, updates = Database(str(tmp_path / "t.db")), {}, []
    svc = MqttService(db, state, on_update=lambda: updates.append(1), host="127.0.0.1", port=PORT)
    svc.start()
    try:
        assert wait_for(lambda: svc.connected)
        r = run_sim("--boot", "7")
        assert r.returncode == 0, r.stderr

        # 4 sự kiện có eid (state hộp, thẻ, khay, nút); nút gửi 2 lần nhưng chỉ lưu 1
        assert wait_for(lambda: len(db.query("SELECT * FROM processed_events")) == 4)
        time.sleep(0.5)
        eids = sorted(e["eid"] for e in db.query("SELECT eid FROM processed_events"))
        assert eids == ["E7-1", "E7-2", "E7-3", "E7-4"]
        assert state["card"]["uid"] == "04A1B2C3"
        assert state["tray"]["m"] == 112.3
        assert state["box"]["lock"] == "locked"
        assert state["env"]["rh"] == 72.5
        assert state["status"]["value"] == "offline"   # sim ngắt kết nối đàng hoàng và ghi offline
        assert updates
    finally:
        svc.stop()


def test_last_will_sets_offline(broker, tmp_path):
    db, state = Database(str(tmp_path / "t.db")), {}
    svc = MqttService(db, state, on_update=lambda: None, host="127.0.0.1", port=PORT)
    svc.start()
    try:
        assert wait_for(lambda: svc.connected)
        run_sim("--boot", "8", "--exit-uncleanly")
        assert wait_for(lambda: state.get("status", {}).get("value") == "offline")
    finally:
        svc.stop()


def test_backend_starts_before_broker(tmp_path):
    # backend bật trước, broker chưa chạy: không được sập, về sau tự nối được
    db, state = Database(str(tmp_path / "t.db")), {}
    svc = MqttService(db, state, on_update=lambda: None, host="127.0.0.1", port=PORT + 1)
    svc.start()
    time.sleep(1)
    assert svc.connected is False
    svc.stop()
