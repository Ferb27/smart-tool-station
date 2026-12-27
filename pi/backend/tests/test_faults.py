# T43: kiểm thử lỗi phía backend (không cần phần cứng). Các tình huống còn lại (rút nguồn ESP32 thật,
# ngắt Wi-Fi thật, Pi khởi động lại) phải thử trên máy thật, xem docs/KiemThuLoi.md.
import json

import pytest

from app.db import iso
from app.messages import handle_message
from app.rules import Rules, BORROW_HOURS, UNLOCK_SECONDS
from test_rules import Env, env  # noqa: F401
from test_return import borrow_done, tray, unlocks, with_ai


def hold_batteries(env, n):
    """Người dùng đang giữ n cell pin (ghi thẳng vào CSDL, không qua luồng mượn)."""
    pin = env.tool("Pin AA")
    env.db.execute("INSERT INTO transactions (user_id, tool_id, qty, status, borrowed_at, due_at)"
                   " VALUES (?, ?, ?, 'borrowed', 'x', ?)", (env.user, pin["id"], n, "2999-01-01T00:00:00"))
    env.db.execute("UPDATE tools SET qty_available = qty_available - ? WHERE id=?", (n, pin["id"]))


def try_return(env, label, grams):
    """Quẹt thẻ, đặt vật lên khay (có AI giả trả `label`); trả LCD dòng 1."""
    with_ai(env, label, 0.97)
    env.swipe()
    tray(env, 0.0)
    tray(env, grams)
    return env.last_lcd()[0]


def test_screwdriver_set_missing_one_is_rejected(env):
    borrow_done(env, "Bo tua vit", 1, 240.0)
    assert try_return(env, "bo_tua_vit", 206.0) == "Khoi luong lech"      # thiếu một cây (~30 g)
    assert env.rules.job is None and env.tx()["status"] == "borrowed"
    assert len(unlocks(env)) == 1                                          # hộp không mở thêm lần nào
    assert try_return(env, "bo_tua_vit", 240.0) != "Khoi luong lech"       # đủ bộ thì nhận


def test_mixing_batteries_and_tool_is_rejected(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    hold_batteries(env, 2)
    for label in ("kim_cat", "pin_aa"):                                 # AI nhận là gì thì cũng sai khối lượng
        assert try_return(env, label, 47.0 + 2 * 13.7) == "Khoi luong lech", label
        assert env.rules.job is None
    assert len(unlocks(env)) == 1


def test_wrong_tool_returned_is_rejected(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    assert try_return(env, "bo_tua_vit", 240.0) == "Ban khong muon"      # món không có trong danh sách đang mượn
    assert env.rules.job is None and len(unlocks(env)) == 1


def test_duplicate_tray_eid_runs_ai_once(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    payload = json.dumps({"eid": "E9-1", "m": 47.0, "stable": True}).encode()
    for _ in range(3):                                                     # QoS 1 giao lại cùng một bản tin
        handle_message(env.db, env.state, "lab/kioskA/tray", payload, rules=env.rules)
    assert env.calls == ["E9-1"] and len(unlocks(env)) == 2                # 1 lần mượn + 1 lần trả


def test_power_cut_box_open_nothing_taken_is_cancelled(env):
    assert env.start("Kim cat")[0]
    env.state["status"]["value"] = "offline"                               # Last Will: ESP32 mất điện
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["status"] == "cancelled" and env.tool("Kim cat")["qty_available"] == 1
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"                # vẫn gửi lệnh khóa cho khi nó sống lại
    assert env.rules.job is None


def test_power_cut_after_odd_weight_is_anomaly_not_borrow(env):
    assert env.start("Kim cat")[0]
    env.box(500 - 145.0)                                                   # lấy nhầm món 145 g rồi mất điện
    env.state["status"]["value"] = "offline"
    env.expire()
    assert env.tx()["status"] == "anomaly" and "anomaly" in env.alerts()
    assert env.tool("Kim cat")["qty_available"] == 1                       # không trừ kho khi chưa chắc


def test_esp32_back_with_locked_weight_finishes_borrow_once(env):
    assert env.start("Kim cat")[0]
    env.state["status"]["value"] = "offline"
    env.state["status"]["value"] = "online"                                # sống lại, hộp đã tự khóa, nhẹ đi 47 g
    env.box(453.0, "locked")
    assert env.tx()["status"] == "borrowed" and env.tool("Kim cat")["qty_available"] == 0
    env.box(453.0, "locked")                                               # bản retained gửi lại
    assert env.tool("Kim cat")["qty_available"] == 0                       # không trừ kho hai lần


def test_backend_restart_mid_borrow_flags_pending(env):
    assert env.start("Kim cat")[0]
    assert env.tx()["status"] == "pending"
    again = Rules(env.db, {}, publish=lambda t, p: None, clock=lambda: env.t)    # Pi khởi động lại
    assert again.recover_pending() == 1
    assert env.tx()["status"] == "anomaly" and "anomaly" in env.alerts()
    assert env.tool("Kim cat")["qty_available"] == 1
    assert again.recover_pending() == 0                                    # chạy lại không báo lặp


def test_manager_records_anomaly_as_borrowed(env):
    assert env.start("Kim cat")[0]
    tx_id = env.tx()["id"]
    assert env.rules.resolve_anomaly(tx_id, "borrowed") == (False, "busy")       # đang mở hộp
    env.rules.job = None                                                         # Pi khởi động lại
    assert env.rules.resolve_anomaly(tx_id, "borrowed") == (False, "not_anomaly")    # còn pending
    env.rules.recover_pending()
    assert env.rules.resolve_anomaly(tx_id, "borrowed") == (True, "borrowed")
    tx = env.tx()
    assert (tx["status"], tx["note"]) == ("borrowed", "quan ly ghi da muon")
    assert tx["borrowed_at"] == iso(env.t) and tx["due_at"] == iso(env.t + BORROW_HOURS * 3600)
    assert env.tool("Kim cat")["qty_available"] == 0
    assert env.rules.resolve_anomaly(tx_id, "borrowed") == (False, "not_anomaly")    # bấm lại không trừ kho nữa
    assert env.rules.manual_return(tx_id) == (True, 1)                           # sau đó trả được bình thường


def test_manager_cancels_anomaly_and_stock_never_negative(env):
    tool_id = env.tool("Kim cat")["id"]
    first, second = [env.db.execute("INSERT INTO transactions (user_id, tool_id, status) VALUES (?, ?, 'anomaly')",
                                    (env.user, tool_id)) for _ in range(2)]
    assert env.rules.resolve_anomaly(first, "cancelled") == (True, "cancelled")
    assert env.tx()["status"] == "anomaly" and env.tool("Kim cat")["qty_available"] == 1   # hủy không đụng kho
    env.db.execute("UPDATE tools SET qty_available=0 WHERE id=?", (tool_id,))
    assert env.rules.resolve_anomaly(second, "borrowed") == (True, "borrowed")
    assert env.tool("Kim cat")["qty_available"] == 0
    assert env.rules.resolve_anomaly(9999, "cancelled") == (False, "not_anomaly")
