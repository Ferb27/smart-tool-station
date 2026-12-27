# Xử lý bản tin MQTT từ ESP32 (đặc tả: docs/mqtt_spec.md).
# T19 chỉ lưu sự kiện và cập nhật trạng thái mới nhất; luật mượn/trả làm ở T27.
import json
import logging

from .db import now

log = logging.getLogger("tram")

# topic ESP32 gửi lên -> tên khóa trong state
TOPICS = {
    "lab/kioskA/card": "card",
    "lab/kioskA/tray": "tray",
    "lab/kioskA/button": "button",
    "lab/kioskA/ack": "ack_kiosk",
    "lab/cabB/ack": "ack_box",
    "lab/cabB/slot/1/state": "box",
    "lab/cabB/env": "env",
    "lab/ctrl/status": "status",
    "lab/ctrl/ota/status": "ota",
}

# các loại bản tin bắt buộc có eid (để loại trùng)
NEED_EID = {"card", "tray", "button", "box"}


def handle_message(db, state, topic, payload, rules=None):
    """Xử lý một bản tin. Trả về: 'ok', 'duplicate', 'bad' hoặc 'ignored'."""
    key = TOPICS.get(topic)
    if key is None:
        return "ignored"   # lệnh của chính backend (cmd, ota) hoặc topic lạ

    text = payload.decode("utf-8", errors="replace")

    # Last Will / online là chuỗi thường, không phải JSON
    if key == "status":
        state["status"] = {"value": text.strip().strip('"'), "time": now()}
        if state["status"]["value"] == "online":
            state.pop("tray", None)     # ESP32 vừa nối lại: số cân khay trước đó không còn tin được
        return "ok"

    if key == "box" and not text:        # ESP32 xóa bản retained cũ: cân hộp chưa hiệu chuẩn
        state.pop("box", None)
        return "ok"

    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("payload không phải đối tượng JSON")
    except ValueError as e:
        log.warning("Bo qua ban tin hong o %s: %s", topic, e)
        return "bad"

    if key in NEED_EID:
        eid = data.get("eid")
        if not isinstance(eid, str) or not eid:
            log.warning("Bo qua ban tin thieu eid o %s", topic)
            return "bad"
        if not db.save_event(eid, topic, text):
            # Trùng eid: không xử lý lại. Nhưng nếu backend vừa khởi động lại thì state còn trống,
            # bản retained cũ của hộp vẫn dùng để khôi phục state.
            if key not in state:
                state[key] = dict(data, time=now())
            return "duplicate"

    if key == "ota":                      # không lưu vào state: Ota giữ trạng thái riêng
        if rules and rules.ota:
            rules.ota.on_status(data)
        return "ok"
    state[key] = dict(data, time=now())
    if rules and key in ("card", "button", "box", "ack_box", "tray"):
        rules.on_event(key, data)   # luật nghiệp vụ (app/rules.py), chỉ chạy với bản tin mới
    return "ok"
