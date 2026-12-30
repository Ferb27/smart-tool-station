import json

import pytest

from app.ai import AiError
from app.messages import handle_message
from app.rules import SESSION_SECONDS, UNLOCK_SECONDS
from test_rules import Env, env  # noqa: F401  (fixture env)


def with_ai(env, label="kim_cat", conf=0.95, err=None):
    """AI giả chạy ngay trong luồng gọi (không tạo luồng) và đếm số lần được gọi."""
    env.calls = []

    def ai(eid):
        env.calls.append(eid)
        if err:
            raise AiError(err)
        return {"label": label, "confidence": conf, "accepted": conf >= 0.8}

    env.rules.ai = ai
    env.rules.spawn = lambda fn: fn()
    return env


def set_box(env, g, lock="locked"):
    env.state["box"] = {"g": g, "stable": True, "lock": lock}


def tray(env, m, stable=True, eid="E1-50"):
    data = {"eid": eid, "m": m, "stable": stable}
    env.state["tray"] = dict(data)                 # messages.py ghi state trước khi gọi luật
    return env.rules.on_event("tray", data)


def borrow_done(env, name, qty, grams):
    """Mượn xong như thật: hộp nhẹ đi `grams`, ghi giao dịch, hộp khóa lại ở khối lượng mới."""
    assert env.start(name, qty)[0]
    env.box(500 - grams)
    set_box(env, 500 - grams)
    env.t += SESSION_SECONDS + 1
    env.rules.tick()
    assert env.rules.job is None
    return 500 - grams


def unlocks(env):
    return [c for c in env.cmds("lab/cabB/cmd") if c["action"] == "unlock"]


def last_cmd(env, topic):
    return env.cmds(topic)[-1]


def test_return_tool_full_flow(env):
    g = borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    assert tray(env, 47.4) == "checking"
    assert env.calls == ["E1-50"]                               # ảnh lưu theo eid của bản tin khay
    assert last_cmd(env, "lab/cabB/cmd")["action"] == "unlock"
    assert env.state["return"]["tool"] == "Kim cat" and env.rules.session is None
    env.box(g + 47.0, "open")                                  # sinh viên cất kìm vào hộp
    assert last_cmd(env, "lab/cabB/cmd")["action"] == "lock"
    tx = env.tx()
    assert tx["status"] == "returned" and tx["qty_returned"] == 1 and tx["returned_at"]
    assert env.tool("Kim cat")["qty_available"] == 1
    assert env.last_lcd() == ["Da tra xong", "Cam on"]
    assert env.state["last_result"]["kind"] == "return" and "return" not in env.state
    assert env.told()[-1] == "Nguyễn Minh Khoa (1) trả 1 Kim cat"


def test_item_already_on_tray_before_swipe(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    assert tray(env, 47.0) is None and env.calls == []         # chưa quẹt thẻ thì chưa xét
    env.swipe()
    assert env.calls == ["E1-50"] and env.rules.job["mode"] == "return"


@pytest.mark.parametrize("kwargs, lcd0, alert", [
    ({"err": "camera_error"}, "Chua nhan dien", "ai_unavailable"),
    ({"err": "model_missing"}, "Chua nhan dien", "ai_unavailable"),
])
def test_ai_unavailable_rejects(env, kwargs, lcd0, alert):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env, **kwargs)
    env.swipe()
    tray(env, 47.0)
    assert env.last_lcd()[0] == lcd0 and alert in env.alerts()
    assert env.rules.job is None and env.tx()["status"] == "borrowed"
    assert len(unlocks(env)) == 1                                # chỉ lần mở lúc mượn


def test_no_ai_configured_rejects_unless_optional(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    env.rules.spawn = lambda fn: fn()
    env.swipe()
    tray(env, 47.0)
    assert env.rules.job is None and "ai_unavailable" in env.alerts()
    env.rules.ai_optional = True                                # chỉ để thử phần cứng khi chưa có model
    tray(env, 0.0)
    tray(env, 47.0)
    assert env.rules.job is not None and "no_ai" in env.alerts()


def test_rejections(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    for label, conf, weight, lcd0 in [
            ("kim_cat", 0.5, 47.0, "Khong chac chan"),
            ("khay_trong_vat_la", 0.99, 47.0, "Vat la tren khay"),
            ("nhip", 0.99, 15.0, "Ban khong muon"),             # AI đúng nhưng người này không mượn nhíp
            ("kim_cat", 0.99, 145.0, "Khoi luong lech")]:       # AI nói kìm cắt nhưng khối lượng lệch
        with_ai(env, label, conf)
        env.swipe()
        tray(env, 0.0)
        tray(env, weight)
        assert env.last_lcd()[0] == lcd0, (label, env.last_lcd())
        assert env.rules.job is None and env.tx()["status"] == "borrowed"
    assert len(unlocks(env)) == 1


def test_no_retry_until_tray_emptied(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env, "kim_cat", 0.5)
    env.swipe()
    tray(env, 47.0)
    tray(env, 48.0)                                            # cân dao động, vẫn cùng một vật
    assert len(env.calls) == 1
    tray(env, 0.0)                                              # lấy vật ra
    with_ai(env, "kim_cat", 0.95)
    tray(env, 47.0)
    assert env.rules.job is not None


def test_nothing_to_return(env):
    with_ai(env)
    env.swipe()
    tray(env, 47.0)
    assert env.last_lcd() == ["Khong co do", "can tra"] and env.calls == []


def test_box_not_ready_rejects(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    env.state["box"]["lock"] = "open"
    tray(env, 47.0)
    assert env.rules.job is None and env.last_lcd()[0] == "Hop chua xong"


def test_session_expired_while_ai_runs_is_dropped(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    pending = []
    env.rules.spawn = pending.append
    env.swipe()
    tray(env, 47.0)
    assert env.rules.ret is not None and len(pending) == 1
    env.t += SESSION_SECONDS + 1
    env.rules.tick()
    pending[0]()                                                # AI trả lời muộn
    assert env.rules.job is None and env.cmds("lab/cabB/cmd")[-1]["action"] != "unlock"


def test_card_during_ai_check_is_busy(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.rules.spawn = lambda fn: None
    env.swipe()
    tray(env, 47.0)
    assert env.swipe() == "busy" and env.rules.borrow(1) == (False, "busy")


def test_return_timeout_nothing_put_in_box(env):
    g = borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    tray(env, 47.0)
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["status"] == "borrowed" and env.tool("Kim cat")["qty_available"] == 0
    assert last_cmd(env, "lab/cabB/cmd")["action"] == "lock"
    assert env.last_lcd()[0] == "Da huy tra" and env.rules.job is None


def test_return_wrong_weight_in_box_is_anomaly(env):
    g = borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    tray(env, 47.0)
    env.box(g + 60.0, "open")                                   # bỏ vào hộp thứ khác
    env.expire()
    assert env.tx()["status"] == "borrowed" and "anomaly" in env.alerts()
    assert env.last_lcd()[0] == "Chua khop can"


def test_return_can_correct_within_30s(env):
    g = borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    tray(env, 47.0)
    env.box(g + 60.0, "open")
    env.box(g + 47.0, "open")
    assert env.tx()["status"] == "returned"


def test_return_battery_all(env):
    g = borrow_done(env, "Pin AA", 3, 3 * 13.7)
    assert env.tool("Pin AA")["qty_available"] == 3
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 3 * 13.7 + 1.0)
    assert env.rules.job["qty"] == 3
    env.box(g + 3 * 13.7, "open")
    assert env.tx()["status"] == "returned" and env.tx()["debt_qty"] == 0
    assert env.tool("Pin AA")["qty_available"] == 6


def test_return_battery_short_writes_debt_then_repays(env):
    g = borrow_done(env, "Pin AA", 3, 3 * 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7)                                         # chỉ trả 2 trong 3 cell
    assert env.rules.job["qty"] == 2
    env.box(g + 2 * 13.7, "open")
    assert env.rules.job is not None                            # thiếu viên: chờ, có thể đang bỏ tiếp
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    tx = env.tx()
    assert tx["status"] == "returned" and tx["qty_returned"] == 2 and tx["debt_qty"] == 1
    assert "debt" in env.alerts() and env.last_lcd() == ["Thieu 1 pin", "Da bao quan ly"]
    assert env.tool("Pin AA")["qty_available"] == 5
    set_box(env, g + 2 * 13.7)
    # đang nợ: quẹt thẻ được nhưng chưa mượn được
    env.t += SESSION_SECONDS + 1
    env.rules.tick()
    env.swipe()
    assert env.state["session"]["blocked"] == "Dang no pin"
    assert env.rules.borrow(env.tool("Kim cat")["id"]) == (False, "blocked")
    # trả bù cell còn thiếu
    tray(env, 0.0)
    tray(env, 13.7, eid="E1-77")
    assert env.rules.job["qty"] == 1
    env.box(g + 3 * 13.7, "open")
    tx = env.tx()
    assert tx["debt_qty"] == 0 and tx["qty_returned"] == 3
    assert env.tool("Pin AA")["qty_available"] == 6


def test_return_more_batteries_than_held(env):
    borrow_done(env, "Pin AA", 1, 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7)
    assert env.last_lcd()[0] == "Nhieu hon da giu" and env.rules.job is None
    assert "qty_differs" in env.alerts()


def test_return_short_is_reminded_and_can_be_completed(env):
    g = borrow_done(env, "Pin AA", 4, 4 * 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7)                                          # đang mượn 4, chỉ đặt 2 lên khay
    assert env.last_lcd() == ["Thieu 2 pin", "Bo not trong 30s"] and env.rules.state["return"]["missing"] == 2
    env.box(g + 3 * 13.7, "open")
    assert env.last_lcd() == ["Thieu 1 pin", "Bo not vao hop"]
    env.box(g + 4 * 13.7, "open")                                # bỏ nốt: trả đủ, không phải bất thường
    assert env.tx()["status"] == "returned" and env.tx()["debt_qty"] == 0
    assert env.last_lcd() == ["Da tra xong", "Cam on"] and "qty_differs" not in env.alerts()


def test_return_last_battery_after_timeout_clears_debt(env):
    g = borrow_done(env, "Pin AA", 3, 3 * 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7)
    env.box(g + 2 * 13.7, "open")
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["debt_qty"] == 1
    env.box(g + 3 * 13.7, "locked")                              # hết giờ mới bỏ nốt, nắp còn mở
    assert env.tx()["debt_qty"] == 0 and env.tool("Pin AA")["qty_available"] == 6
    assert env.last_lcd() == ["Da tra xong", "Cam on"] and env.rules.state["last_result"]["shortage"] == 0


def test_return_puts_more_into_box_than_held(env):
    g = borrow_done(env, "Pin AA", 2, 2 * 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7)
    env.box(g + 1 * 13.7, "open")
    env.box(g + 4 * 13.7, "open")               # bỏ một lúc 4 viên: nhắc ngay khi hộp còn mở
    assert env.rules.state["return"]["taken"] == 4 and env.last_lcd() == ["Bo du: 4 pin", "Chi tra 2 pin"]
    env.expire()
    assert env.tx()["status"] == "borrowed" and "anomaly" in env.alerts()
    assert env.last_lcd() == ["Bo 4, giu 2", "Da bao quan ly"]


def test_return_battery_added_after_box_locked_tells_manager(env):
    g = borrow_done(env, "Pin AA", 2, 2 * 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7)
    env.box(g + 2 * 13.7, "open")               # đủ số: chấm xong ngay
    env.box(g + 4 * 13.7, "locked")             # nắp còn mở, bỏ thêm 2 viên
    assert env.tx()["status"] == "returned" and env.tool("Pin AA")["qty_available"] == 6
    assert "qty_differs" in env.alerts() and env.last_lcd() == ["Bo du: 4 pin", "Da bao quan ly"]


def test_return_battery_with_odd_weight_rejected(env):
    borrow_done(env, "Pin AA", 2, 2 * 13.7)
    with_ai(env, "pin_aa")
    env.swipe()
    tray(env, 2 * 13.7 + 20.0)                                  # lẫn thêm vật khác
    assert env.last_lcd()[0] == "Khoi luong lech" and env.rules.job is None


def test_fault_flag_before_and_during_return(env):
    g = borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    env.rules.on_event("button", {"btn": "fault"})
    tray(env, 47.0)
    env.box(g + 47.0, "open")
    row = env.db.query("SELECT faulty FROM tools WHERE name='Kim cat'")[0]
    assert row["faulty"] == 1 and "fault" in env.alerts()

    env.db.execute("UPDATE tools SET faulty=0, qty_available=0 WHERE name='Kim cat'")
    env.db.execute("UPDATE transactions SET status='borrowed', qty_returned=0, returned_at=NULL")
    env.alerts_before = len(env.alerts())
    set_box(env, g)
    env.t += SESSION_SECONDS + 1
    env.rules.tick()
    env.swipe()
    tray(env, 0.0)
    tray(env, 47.0)
    env.rules.on_event("button", {"btn": "fault"})              # bấm nút lúc hộp đang mở
    env.box(g + 47.0, "open")
    assert env.db.query("SELECT faulty FROM tools WHERE name='Kim cat'")[0]["faulty"] == 1


def test_overdue_user_can_return_then_borrow(env):
    g = borrow_done(env, "Kim cat", 1, 47.0)
    env.t += 3 * 3600                                           # quá hạn 2 giờ
    with_ai(env)
    env.swipe()
    assert env.state["session"]["blocked"] == "Dang qua han"
    tray(env, 47.0)
    env.box(g + 47.0, "open")
    assert env.tx()["status"] == "returned"
    set_box(env, 500)
    env.swipe()
    assert env.state["session"]["blocked"] is None
    assert env.rules.borrow(env.tool("Kim cat")["id"])[0]


def test_tray_message_reaches_rules_through_handler(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    payload = json.dumps({"eid": "E9-1", "m": 47.0, "stable": True}).encode()
    assert handle_message(env.db, env.state, "lab/kioskA/tray", payload, rules=env.rules) == "ok"
    assert env.calls == ["E9-1"] and env.rules.job["mode"] == "return"


def test_manual_return_after_restart_mid_return(env):
    borrow_done(env, "Kim cat", 1, 47.0)
    with_ai(env)
    env.swipe()
    tray(env, 47.0)                                             # hộp đang mở để cất
    tx_id = env.tx()["id"]
    assert env.rules.manual_return(tx_id) == (False, "busy")     # đang mở hộp thì chưa cho ghi
    env.rules.job = None                                         # Pi khởi động lại: mất việc đang chờ
    assert env.tx()["status"] == "borrowed"
    assert env.rules.manual_return(tx_id) == (True, 1)
    tx = env.tx()
    assert (tx["status"], tx["qty_returned"], tx["note"]) == ("returned", 1, "quan ly ghi da tra")
    assert tx["returned_at"] and env.tool("Kim cat")["qty_available"] == 1
    assert env.rules.manual_return(tx_id) == (False, "not_outstanding")   # bấm lại không cộng kho lần nữa
    assert env.rules.manual_return(9999) == (False, "not_outstanding")


def test_manual_return_clears_battery_debt_and_restocks(env):
    tx_id = env.db.execute("INSERT INTO transactions (user_id, tool_id, qty, qty_returned, debt_qty, status, returned_at)"
                           " VALUES (?, ?, 3, 2, 1, 'returned', 'cu')", (env.user, env.tool("Pin AA")["id"]))
    env.db.execute("UPDATE tools SET qty_available=5 WHERE name='Pin AA'")
    assert env.rules.manual_return(tx_id) == (True, 1)
    tx = env.tx()
    assert (tx["qty_returned"], tx["debt_qty"], tx["returned_at"]) == (3, 0, "cu")
    assert env.tool("Pin AA")["qty_available"] == 6
