# Trang web nhỏ để tự bấm thử từng linh kiện của ESP32. Dụng cụ tạm, không phải web của trạm.
# Chạy trên Pi:  python thu_linh_kien.py   rồi mở địa chỉ in ra (cùng Wi-Fi). Ctrl+C để tắt.
# Mật khẩu MQTT đọc từ /etc/tram/env (đổi bằng biến ENV_FILE), không nằm trong trang web.
import json
import os
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import paho.mqtt.client as mqtt

PORT = int(os.getenv("TEST_PORT", "8001"))
KIOSK, BOX = "lab/kioskA/cmd", "lab/cabB/cmd"
# chỉ gửi được đúng các lệnh này
COMMANDS = {
    "beep1": (KIOSK, {"beep": 1}), "beep3": (KIOSK, {"beep": 3}),
    "lamp_on": (KIOSK, {"lamp": 1}), "lamp_off": (KIOSK, {"lamp": 0}),
    "lcd": (KIOSK, {"lcd": ["Thu man OLED", "1234567890ABCDEF"]}),
    "unlock": (BOX, {"action": "unlock"}), "lock": (BOX, {"action": "lock"}),
    "weights": (KIOSK, "weights"),
}


def build(name, angle="", cid="t"):
    """Trả (topic, payload) của một nút bấm; KeyError/ValueError nếu lệnh lạ."""
    if name == "servo":
        return KIOSK, f"servo {max(0, min(180, int(angle)))}"
    topic, body = COMMANDS[name]
    return topic, body if isinstance(body, str) else json.dumps(dict(body, cid=cid))


PAGE = """<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Thử linh kiện</title><style>
body{font:16px system-ui,sans-serif;max-width:560px;margin:0 auto;padding:12px}
fieldset{margin:0 0 12px;border:1px solid #bbb;border-radius:8px}
button{font:inherit;padding:10px 14px;margin:4px 4px 4px 0}
input{font:inherit;width:5em;padding:8px}
td{padding:2px 10px 2px 0}.big{font:600 22px monospace}#log{font:13px monospace;color:#555}
</style></head><body>
<h3>Thử linh kiện ESP32</h3>
<p id="esp">Đang nối...</p>
<fieldset><legend>Còi và màn OLED</legend>
<button data-c="beep1">Bíp 1</button><button data-c="beep3">Bíp 3</button><button data-c="lcd">Hiện chữ OLED</button></fieldset>
<fieldset><legend>Đèn khay (6 LED trắng)</legend>
<button data-c="lamp_on">Bật</button><button data-c="lamp_off">Tắt</button></fieldset>
<fieldset><legend>Hộp: LED và khóa</legend>
<button data-c="unlock">Mở: LED xanh, servo 90°</button><button data-c="lock">Khóa: LED đỏ, servo 0°</button>
<div>Tự khóa lại sau 30 giây.</div></fieldset>
<fieldset><legend>Servo (tìm góc)</legend>
Góc <input id="angle" type="number" min="0" max="180" value="0"> <button data-c="servo">Quay</button>
<div>Không đổi LED. Đổi góc từng ít một, servo kẹt có thể làm ESP32 sụt nguồn.</div></fieldset>
<fieldset><legend>Hai cân (số raw)</legend>
<label><input type="checkbox" id="auto" checked style="width:auto"> đọc mỗi giây</label>
<button id="mark">Đặt mốc (lúc cân trống)</button>
<table><tr><td>Cân khay</td><td class="big" id="tray">—</td><td id="trayd"></td></tr>
<tr><td>Cân hộp</td><td class="big" id="box">—</td><td id="boxd"></td></tr></table>
<div id="scaleAge"></div></fieldset>
<fieldset><legend>Cảm biến (tự hiện)</legend>
<table><tr><td>Thẻ RFID</td><td id="card">quẹt thẻ để thử</td></tr>
<tr><td>Nút báo hỏng</td><td id="button">bấm nút để thử</td></tr>
<tr><td>DHT11</td><td id="env">—</td></tr></table></fieldset>
<div id="log"></div>
<script>
var k = new URLSearchParams(location.search).get("k"), mark = null, last = null;
function $(id) { return document.getElementById(id); }
function send(c, quiet) {
  fetch("/cmd?k=" + k + "&c=" + c + "&a=" + $("angle").value, { method: "POST" }).then(function (r) {
    if (!quiet) { $("log").textContent = r.ok ? "Đã gửi " + c : "Lỗi gửi " + c; }
  }).catch(function () { $("log").textContent = "Mất kết nối tới Pi"; });
}
document.querySelectorAll("[data-c]").forEach(function (b) { b.onclick = function () { send(b.dataset.c); }; });
$("mark").onclick = function () { mark = last; };
function ago(m) { return Math.round(m.age) + " giây trước"; }
function refresh() {
  fetch("/state?k=" + k).then(function (r) { return r.json(); }).then(function (s) {
    var st = s["lab/ctrl/status"], ota = s["lab/ctrl/ota/status"];
    $("esp").textContent = "ESP32: " + (st ? st.text : "chưa thấy") + (ota ? " · firmware " + JSON.parse(ota.text).version : "");
    if (s["lab/kioskA/card"]) { $("card").textContent = JSON.parse(s["lab/kioskA/card"].text).uid + " (" + ago(s["lab/kioskA/card"]) + ")"; }
    if (s["lab/kioskA/button"]) { $("button").textContent = "đã bấm " + ago(s["lab/kioskA/button"]); }
    var e = s["lab/cabB/env"];
    if (e) { var d = JSON.parse(e.text); $("env").textContent = d.t + " °C · " + d.rh + " % (" + ago(e) + ")"; }
    var w = s.weights;
    var m = w && /khay=.*?raw (-?\\d+).*hop=.*?raw (-?\\d+)/.exec(w.text);
    if (m) {
      last = [Number(m[1]), Number(m[2])];
      $("tray").textContent = last[0]; $("box").textContent = last[1];
      $("trayd").textContent = mark ? "đổi " + (last[0] - mark[0]) : "";
      $("boxd").textContent = mark ? "đổi " + (last[1] - mark[1]) : "";
      $("scaleAge").textContent = "Đọc lúc " + ago(w);
    }
  }).catch(function () { $("esp").textContent = "Mất kết nối tới Pi"; });
}
setInterval(function () { refresh(); if ($("auto").checked) { send("weights", true); } }, 1000);
</script></body></html>"""


def read_env(path):
    with open(path, encoding="utf-8") as f:
        return dict(line.strip().split("=", 1) for line in f if "=" in line and not line.startswith("#"))


def main():
    env = read_env(os.getenv("ENV_FILE", "/etc/tram/env"))
    key = secrets.token_urlsafe(6)          # người khác trong cùng Wi-Fi không có mã thì không bấm được
    seen = {}                               # topic (hoặc "weights") -> (nội dung, giờ nhận)

    def on_message(client, userdata, msg):
        text = msg.payload.decode("utf-8", errors="replace")
        topic = "weights" if '"khay=' in text else msg.topic
        seen[topic] = (json.loads(text)["msg"] if topic == "weights" else text, time.time())

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="tram-thu-linh-kien")
    if env.get("MQTT_USER"):
        client.username_pw_set(env["MQTT_USER"], env.get("MQTT_PASSWORD", ""))
    client.on_connect = lambda c, *a: c.subscribe("lab/#", qos=1)
    client.on_message = on_message
    client.connect_async(env.get("MQTT_BROKER", "127.0.0.1"), int(env.get("MQTT_PORT", "1883")))
    client.loop_start()

    count = [int(time.time())]              # cid không trùng, kể cả sau khi chạy lại

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, body=b"", kind="text/plain"):
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def args(self):
            url = urlparse(self.path)
            q = {name: v[0] for name, v in parse_qs(url.query).items()}
            return url.path, q, secrets.compare_digest(q.get("k", ""), key)

        def do_GET(self):
            path, _, ok = self.args()
            if not ok:
                return self.reply(403, b"Sai ma")
            if path == "/state":
                now = time.time()
                data = {t: {"text": v, "age": now - at} for t, (v, at) in dict(seen).items()}
                return self.reply(200, json.dumps(data).encode(), "application/json")
            return self.reply(200, PAGE.encode(), "text/html")

        def do_POST(self):
            path, q, ok = self.args()
            if not ok or path != "/cmd":
                return self.reply(403)
            count[0] += 1
            try:
                topic, payload = build(q.get("c"), q.get("a", ""), f"t{count[0]}")
            except (KeyError, ValueError):
                return self.reply(400)
            client.publish(topic, payload, qos=1)
            return self.reply(200)

        def log_message(self, *a):
            pass                            # trang hỏi mỗi giây, không ghi log

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Mo: http://<IP cua Pi>:{PORT}/?k={key}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
