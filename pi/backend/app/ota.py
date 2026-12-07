# Cập nhật firmware ESP32 qua Wi-Fi (T34). Quy trình:
#  1. Quản lý chép file .bin vào OTA_DIR/esp32.bin trên Pi, rồi bấm cập nhật trên web (POST /api/ota/start).
#  2. Backend gửi lab/ctrl/ota {version, url, sha256}. url có mã dùng một phiên (token) vì file .bin chứa
#     mật khẩu Wi-Fi/MQTT (secrets.h biên dịch vào), sinh viên cùng mạng không được tải.
#  3. ESP32 tải, kiểm tra SHA-256, ghi vào phân vùng OTA còn lại, khởi động lại, rồi báo lab/ctrl/ota/status.
#     Bản mới không nối được MQTT trong 2 phút thì bootloader tự quay về bản cũ (rollback).
#  4. Backend so version trong tin "boot" với bản đã yêu cầu để biết thành công hay đã rollback.
import hashlib
import re
import secrets
import time
from pathlib import Path

TOKEN_SECONDS = 600       # mã tải file có hiệu lực 10 phút
RESULT_SECONDS = 300      # 5 phút không thấy ESP32 báo gì thì coi là thất bại
MAX_BIN = 1310720         # phân vùng app của esp32dev (default.csv) = 0x140000 byte


class Ota:
    def __init__(self, rules, state, ota_dir, base_url, clock=time.time):
        self.rules, self.state, self.clock = rules, state, clock
        self.file = Path(ota_dir) / "esp32.bin"
        self.base_url = base_url.rstrip("/")
        self.token = None
        self.expires = 0
        self.info = {"fw": None, "boot": None, "state": "idle"}      # chỉ vào state (và web) khi có tin đầu tiên
        self.boot_before = None

    def start(self, version):
        """Gửi lệnh cập nhật. Trả (True, info) hoặc (False, mã lỗi)."""
        if not re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,3}", version or ""):
            return False, "bad_version"
        if not self.file.is_file() or not 0 < self.file.stat().st_size <= MAX_BIN:
            return False, "no_file"
        if (self.state.get("status") or {}).get("value") != "online" or self.info["boot"] is None:
            return False, "esp32_offline"       # chưa biết ESP32 đang chạy bản nào thì chưa dám cập nhật
        if version == self.info["fw"]:
            return False, "same_version"
        if self.info["state"] == "sent" and self.clock() - self.info["started"] < RESULT_SECONDS:
            return False, "in_progress"
        if self.rules.busy():
            return False, "busy"
        sha = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.token, self.expires = secrets.token_urlsafe(16), self.clock() + TOKEN_SECONDS
        self.boot_before = self.info["boot"]
        self.info.update(state="sent", target=version, started=self.clock(), detail=None)
        self.rules.publish("lab/ctrl/ota", {"version": version, "sha256": sha,
                                            "url": f"{self.base_url}/ota/esp32.bin?t={self.token}"})
        self._update()
        return True, {"version": version, "sha256": sha, "size": self.file.stat().st_size}

    def _update(self):
        self.state["ota"] = self.info
        self.rules.on_update()

    def token_ok(self, token):
        return bool(self.token) and secrets.compare_digest(token or "", self.token) and self.clock() < self.expires

    def _finish(self, ok, detail):
        target = self.info["target"]
        self.info.update(state="ok" if ok else "failed", detail=detail)
        self.token = None
        if ok:
            self.rules.alert("ota_ok", f"Firmware ESP32 da len {target}")
        else:
            self.rules.alert("ota_failed", f"Cap nhat firmware {target} that bai: {detail}")
        self._update()

    def on_status(self, data):
        """Tin lab/ctrl/ota/status từ ESP32 (luồng MQTT)."""
        kind, version, boot = data.get("state"), data.get("version"), data.get("boot")
        if kind == "boot" and isinstance(boot, int):
            self.info.update(fw=version, boot=boot)
            # boot lớn hơn lúc gửi lệnh = ESP32 đã khởi động lại (nối lại MQTT thì boot không đổi)
            if self.info["state"] == "sent" and boot > self.boot_before:
                if version == self.info["target"]:
                    self._finish(True, None)
                else:
                    self._finish(False, f"ESP32 quay ve ban {version} (rollback)")
            else:
                self._update()
        elif kind == "failed" and self.info["state"] == "sent":
            self._finish(False, str(data.get("err", "khong ro")))

    def tick(self):
        if self.info["state"] == "sent" and self.clock() - self.info["started"] >= RESULT_SECONDS:
            self._finish(False, "ESP32 khong tra loi")
