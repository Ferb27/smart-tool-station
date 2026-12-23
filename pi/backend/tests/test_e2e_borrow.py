# Mượn dụng cụ từ đầu đến cuối: broker thật + backend FastAPI + ESP32 giả (paho) phản ứng với lệnh.
import json
import time

import paho.mqtt.client as mqtt
from fastapi.testclient import TestClient

from app.auth import create_user
from app.main import create_app
from conftest import PORT


def wait_for(cond, timeout=8):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class FakeEsp32:
    """Giả lập ESP32: nghe lệnh unlock/lock, đổi khối lượng hộp như người lấy đồ."""

    def __init__(self, take_grams):
        self.delta = -take_grams     # khối lượng hộp đổi khi mở: âm = lấy đồ ra, dương = cất đồ vào
        self.g = 500.0
        self.lock = "locked"
        self.n = 0
        self.cmds = []
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="esp32-fake")
        self.c.on_message = self.on_message
        self.c.connect("127.0.0.1", PORT)
        self.c.subscribe([("lab/kioskA/cmd", 1), ("lab/cabB/cmd", 1)])
        self.c.loop_start()

    def send(self, topic, data, retain=False, wait=True):
        payload = data if isinstance(data, str) else json.dumps(data)
        info = self.c.publish(topic, payload, qos=1, retain=retain)
        if wait:        # không được chờ bên trong callback của paho (sẽ tự khóa luồng mạng)
            info.wait_for_publish()

    def eid(self):
        self.n += 1
        return f"E1-{self.n}"

    def box_state(self, g, wait=True):
        self.send("lab/cabB/slot/1/state",
                  {"eid": self.eid(), "g": g, "stable": True, "lock": self.lock, "n": 0},
                  retain=True, wait=wait)

    def on_message(self, client, userdata, msg):
        cmd = json.loads(msg.payload)
        self.cmds.append((msg.topic, cmd))
        if msg.topic != "lab/cabB/cmd":
            return
        self.send("lab/cabB/ack", {"cid": cmd["cid"], "ok": True}, wait=False)
        if cmd["action"] == "unlock":
            self.lock = "open"
            self.box_state(self.g, wait=False)
            self.g += self.delta                               # người dùng lấy đồ ra hoặc cất đồ vào
            self.box_state(self.g, wait=False)
        else:
            self.lock = "locked"
            self.box_state(self.g, wait=False)

    def stop(self):
        self.c.loop_stop()


def test_borrow_full_flow(broker, tmp_path, monkeypatch):
    monkeypatch.setenv("MQTT_PORT", str(PORT))
    app = create_app(db_path=str(tmp_path / "t.db"))
    esp = FakeEsp32(take_grams=112.0)          # lấy kìm cắt
    try:
        with TestClient(app) as client:
            uid = create_user(app.state.db, "20221234", "Khoa", "123456")
            app.state.db.execute("UPDATE users SET card_uid='04A1B2C3' WHERE id=?", (uid,))
            r = client.post("/api/login/student", json={"mssv": "20221234", "pin": "123456"})
            assert r.status_code == 200
            assert wait_for(lambda: client.get("/api/health").json()["mqtt"])
            esp.send("lab/ctrl/status", "online", retain=True)
            esp.box_state(500.0)
            assert wait_for(lambda: client.get("/api/state").json().get("box", {}).get("g") == 500.0)

            esp.send("lab/kioskA/card", {"eid": esp.eid(), "uid": "04A1B2C3"})
            assert wait_for(lambda: "session" in client.get("/api/state").json())

            tool_id = [t for t in client.get("/api/tools").json() if t["name"] == "Kim cat"][0]["id"]
            r = client.post("/api/borrow", json={"tool_id": tool_id, "qty": 1})
            assert r.status_code == 200, r.text

            assert wait_for(lambda: client.get("/api/transactions").json()[0]["status"] == "borrowed")
            assert wait_for(lambda: [c for t, c in esp.cmds if c.get("action") == "lock"])
            tools = {t["name"]: t for t in client.get("/api/tools").json()}
            assert tools["Kim cat"]["qty_available"] == 0

            # người thứ hai mượn đúng món đã hết: bị từ chối
            esp.send("lab/kioskA/card", {"eid": esp.eid(), "uid": "04A1B2C3"})
            assert wait_for(lambda: "session" in client.get("/api/state").json())
            r = client.post("/api/borrow", json={"tool_id": tool_id, "qty": 1})
            assert r.status_code == 409 and r.json()["detail"]["error"] == "out_of_stock"
    finally:
        esp.stop()


def test_close_box_api(broker, tmp_path, monkeypatch):
    monkeypatch.setenv("MQTT_PORT", str(PORT))
    app = create_app(db_path=str(tmp_path / "t.db"))
    esp = FakeEsp32(take_grams=0.0)            # mở hộp nhưng không lấy gì
    try:
        with TestClient(app) as client:
            uid = create_user(app.state.db, "20221234", "Khoa", "123456")
            app.state.db.execute("UPDATE users SET card_uid='04A1B2C3' WHERE id=?", (uid,))
            client.post("/api/login/student", json={"mssv": "20221234", "pin": "123456"})
            assert wait_for(lambda: client.get("/api/health").json()["mqtt"])
            esp.send("lab/ctrl/status", "online", retain=True)
            esp.box_state(500.0)
            assert wait_for(lambda: client.get("/api/state").json().get("box", {}).get("g") == 500.0)
            esp.send("lab/kioskA/card", {"eid": esp.eid(), "uid": "04A1B2C3"})
            assert wait_for(lambda: "session" in client.get("/api/state").json())
            tool_id = [t for t in client.get("/api/tools").json() if t["name"] == "Kim cat"][0]["id"]
            assert client.post("/api/borrow", json={"tool_id": tool_id, "qty": 1}).status_code == 200
            r = client.post("/api/box/close")
            assert r.status_code == 200 and r.json()["status"] == "cancelled", r.text
            assert wait_for(lambda: [c for t, c in esp.cmds if c.get("action") == "lock"])
            assert client.post("/api/box/close").json()["detail"]["error"] == "no_job"
    finally:
        esp.stop()


def test_borrow_then_return_full_flow(broker, tmp_path, monkeypatch):
    monkeypatch.setenv("MQTT_PORT", str(PORT))
    app = create_app(db_path=str(tmp_path / "t.db"))
    esp = FakeEsp32(take_grams=112.0)
    try:
        with TestClient(app) as client:
            uid = create_user(app.state.db, "20221234", "Khoa", "123456")
            app.state.db.execute("UPDATE users SET card_uid='04A1B2C3' WHERE id=?", (uid,))
            # AI giả luôn trả "kim cat": phần chụp ảnh và model chưa có (T23)
            app.state.rules.ai = lambda eid: {"label": "kim_cat", "confidence": 0.97, "accepted": True}
            client.post("/api/login/student", json={"mssv": "20221234", "pin": "123456"})
            assert wait_for(lambda: client.get("/api/health").json()["mqtt"])
            esp.send("lab/ctrl/status", "online", retain=True)
            esp.box_state(500.0)
            assert wait_for(lambda: client.get("/api/state").json().get("box", {}).get("g") == 500.0)

            esp.send("lab/kioskA/card", {"eid": esp.eid(), "uid": "04A1B2C3"})
            assert wait_for(lambda: "session" in client.get("/api/state").json())
            tool_id = [t for t in client.get("/api/tools").json() if t["name"] == "Kim cat"][0]["id"]
            assert client.post("/api/borrow", json={"tool_id": tool_id, "qty": 1}).status_code == 200
            assert wait_for(lambda: client.get("/api/transactions").json()[0]["status"] == "borrowed")
            assert wait_for(lambda: client.get("/api/state").json()["box"]["lock"] == "locked")

            # trả: quẹt thẻ, đặt kìm lên khay (112 g, ổn định), backend hỏi AI rồi mở hộp, hộp nặng thêm 112 g
            esp.delta = +112.0
            esp.send("lab/kioskA/card", {"eid": esp.eid(), "uid": "04A1B2C3"})
            assert wait_for(lambda: "session" in client.get("/api/state").json())
            esp.send("lab/kioskA/tray", {"eid": esp.eid(), "m": 112.3, "stable": True})
            assert wait_for(lambda: client.get("/api/transactions").json()[0]["status"] == "returned")
            assert wait_for(lambda: [t for t in client.get("/api/tools").json() if t["name"] == "Kim cat"][0]["qty_available"] == 1)
            assert wait_for(lambda: [c for t, c in esp.cmds if c.get("action") == "lock"][1:])   # khóa lại sau khi trả
            assert client.get("/api/state").json()["last_result"]["kind"] == "return"
    finally:
        esp.stop()
