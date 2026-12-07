# Giả lập ESP32 để thử backend khi chưa có phần cứng (thay cho mosquitto_pub).
# Chạy: python tools/sim_esp32.py --host 127.0.0.1 [--user esp32 --password ...]
# Gửi lần lượt: online, quẹt thẻ, đặt đồ lên khay, trạng thái hộp, nhiệt độ, rồi gửi lặp một bản tin (cùng eid).
import argparse
import json
import time

import paho.mqtt.client as mqtt

p = argparse.ArgumentParser()
p.add_argument("--host", default="127.0.0.1")
p.add_argument("--port", type=int, default=1883)
p.add_argument("--user", default="")
p.add_argument("--password", default="")
p.add_argument("--boot", type=int, default=int(time.time()) % 100000, help="số lần khởi động trong eid")
p.add_argument("--exit-uncleanly", action="store_true", help="đứt kết nối không DISCONNECT để broker phát Last Will")
args = p.parse_args()

seq = 0


def eid():
    global seq
    seq += 1
    return f"E{args.boot}-{seq}"


c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="esp32-sim")
if args.user:
    c.username_pw_set(args.user, args.password)
c.will_set("lab/ctrl/status", "offline", qos=1, retain=True)   # Last Will như ESP32 thật
c.on_message = lambda cl, u, m: print("<- lenh:", m.topic, m.payload.decode())
c.connect(args.host, args.port, keepalive=30)
c.subscribe([("lab/kioskA/cmd", 1), ("lab/cabB/cmd", 1)])
c.loop_start()


def send(topic, data, retain=False):
    payload = data if isinstance(data, str) else json.dumps(data)
    c.publish(topic, payload, qos=1, retain=retain).wait_for_publish()
    print("->", topic, payload)
    time.sleep(0.3)


send("lab/ctrl/status", "online", retain=True)
send("lab/cabB/slot/1/state", {"eid": eid(), "g": 352.1, "stable": True, "lock": "locked", "n": 0}, retain=True)
send("lab/kioskA/card", {"eid": eid(), "uid": "04A1B2C3"})
send("lab/kioskA/tray", {"eid": eid(), "m": 112.3, "stable": True})
send("lab/cabB/env", {"t": 29.4, "rh": 72.5})
dup = {"eid": eid(), "btn": "fault"}
send("lab/kioskA/button", dup)
send("lab/kioskA/button", dup)   # QoS 1 gửi lặp: backend phải bỏ

time.sleep(1)
if args.exit_uncleanly:
    c._sock.close()              # đóng socket đột ngột
    time.sleep(1)
else:
    c.publish("lab/ctrl/status", "offline", qos=1, retain=True).wait_for_publish()
    c.disconnect()
