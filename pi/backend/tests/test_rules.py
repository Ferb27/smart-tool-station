import json

import pytest

from app.db import Database, iso
from app.messages import handle_message
from app.rules import Rules, ascii16, SESSION_SECONDS, SETTLE_SECONDS, UNLOCK_SECONDS


class Env:
    """Backend giả: đồng hồ chỉnh tay, ghi lại các lệnh gửi ra, ESP32 giả."""

    def __init__(self, tmp_path):
        self.t = 1_800_000_000.0
        self.sent = []
        self.updates = 0
        self.db = Database(str(tmp_path / "t.db"))
        self.state = {"status": {"value": "online"},
                      "box": {"g": 500.0, "stable": True, "lock": "locked"}}
        self.rules = Rules(self.db, self.state, publish=lambda t, p: self.sent.append((t, p)),
                           on_update=self.bump, clock=lambda: self.t)
        self.n = 0
        self.uid = "04A1B2C3"
        self.user = self.db.execute(
            "INSERT INTO users (mssv, name, card_uid, created_at) VALUES ('1', 'Nguyễn Minh Khoa', ?, 'x')",
            (self.uid,))

    def bump(self):
        self.updates += 1

    def tool(self, name):
        return self.db.query("SELECT * FROM tools WHERE name=?", (name,))[0]

    def swipe(self, uid=None):
        return self.rules.on_event("card", {"uid": uid or self.uid})

    def box(self, g, lock="open", stable=True):
        self.rules.on_event("box", {"g": g, "stable": stable, "lock": lock})

    def expire(self):
        """Hết 30 s mở hộp, rồi hết cả thời gian chờ đóng nắp nếu số cân lệch."""
        for seconds in (UNLOCK_SECONDS, SETTLE_SECONDS):
            self.t += seconds
            self.rules.tick()

    def cmds(self, topic):
        return [p for t, p in self.sent if t == topic]

    def last_lcd(self):
        return [p for p in self.cmds("lab/kioskA/cmd") if "lcd" in p][-1]["lcd"]

    def start(self, tool_name, qty=1):
        self.swipe()
        return self.rules.borrow(self.tool(tool_name)["id"], qty)

    def tx(self):
        return self.db.query("SELECT * FROM transactions ORDER BY id DESC")[0]

    def alerts(self):
        """Chỉ cảnh báo; tin mượn/trả xong xem bằng told()."""
        return [a["kind"] for a in self.db.query("SELECT * FROM alerts WHERE kind NOT IN ('borrow_ok', 'return_ok')")]

    def told(self):
        return [a["message"] for a in self.db.query("SELECT * FROM alerts WHERE kind IN ('borrow_ok', 'return_ok')")]


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)


def test_ascii16():
    assert ascii16("Nguyễn Minh Khoa") == "Nguyen Minh Khoa"[:16]
    assert ascii16("Đặng Thị Ánh Tuyết Rất Dài") == "Dang Thi Anh Tuy"[:16]
    assert len(ascii16("x" * 40)) == 16


def test_unknown_inactive_cards(env):
    assert env.swipe("FFFFFFFF") == "unknown_card"
    assert env.last_lcd()[0].startswith("The chua")
    env.db.execute("UPDATE users SET active=0")
    assert env.swipe() == "inactive"
    assert env.rules.session is None


def test_card_opens_session_and_it_expires(env):
    assert env.swipe() == "session"
    assert env.state["session"]["name"] == "Nguyễn Minh Khoa"
    assert env.last_lcd() == ["Nguyen Minh Khoa", "Chon mon qua web"]
    env.t += SESSION_SECONDS - 1
    env.rules.tick()
    assert "session" in env.state
    env.t += 2
    env.rules.tick()
    assert "session" not in env.state
    assert env.rules.borrow(1) == (False, "no_session")


def test_overdue_and_debt_block(env):
    tool_id = env.tool("Nhip")["id"]
    env.db.execute("INSERT INTO transactions (user_id, tool_id, status, due_at) VALUES (?, ?, 'borrowed', ?)",
                   (env.user, tool_id, iso(env.t - 60)))
    # quá hạn hoặc nợ vẫn quẹt được (để trả đồ) nhưng không mượn thêm được
    assert env.swipe() == "session" and env.last_lcd() == ["Dang qua han", "Chi duoc tra do"]
    assert env.rules.borrow(env.tool("Kim cat")["id"]) == (False, "blocked")
    env.db.execute("UPDATE transactions SET status='returned'")
    env.db.execute("UPDATE transactions SET debt_qty=2")
    assert env.swipe() == "session" and env.last_lcd()[0] == "Dang no pin"
    assert env.rules.borrow(env.tool("Kim cat")["id"]) == (False, "blocked")
    env.db.execute("UPDATE transactions SET debt_qty=0")
    assert env.swipe() == "session" and env.state["session"]["blocked"] is None
    assert env.rules.borrow(env.tool("Kim cat")["id"])[0]


def test_borrow_tool_success(env):
    ok, tx_id = env.start("Kim cat")
    assert ok
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "unlock"
    assert env.tool("Kim cat")["qty_available"] == 1      # chưa trừ tồn kho khi chưa lấy
    env.box(500 - 47.0 + 0, "open")                        # kìm cắt nặng 47 g
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"
    assert env.tx()["status"] == "borrowed" and env.tx()["qty"] == 1
    assert env.tool("Kim cat")["qty_available"] == 0
    assert env.tx()["due_at"] == iso(env.t + 2 * 3600)
    assert env.rules.job is None and "borrow" not in env.state
    assert env.last_lcd()[0] == "Da muon xong"
    assert len(env.told()) == 1 and env.told()[0].startswith("Nguyễn Minh Khoa (1) mượn 1 Kim cat, hạn ")


def test_close_button_ends_job_early(env):
    env.start("Kim cat")
    assert env.state["borrow"]["user_id"] == env.user
    assert env.rules.close_box(env.user + 1) == (False, "not_your_session")
    assert env.rules.close_box(env.user) == (True, "cancelled")      # chưa lấy gì
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"
    assert env.rules.close_box(env.user) == (False, "no_job")


def test_wrong_item_then_corrected_within_30s(env):
    env.start("Kim cat")
    env.box(500 - 145.0)         # lấy nhầm món nặng 145 g
    assert env.rules.job is not None
    env.box(500.0)               # đặt lại
    env.box(500 - 47.0)         # lấy đúng
    assert env.tx()["status"] == "borrowed"


def test_wrong_item_at_timeout_is_anomaly(env):
    env.start("Kim cat")
    env.box(500 - 145.0)
    env.expire()
    assert env.tx()["status"] == "anomaly"
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"
    assert env.tool("Kim cat")["qty_available"] == 1
    assert "anomaly" in env.alerts()


def test_nothing_taken_is_cancelled(env):
    env.start("Nhip")
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["status"] == "cancelled"
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"
    assert env.alerts() == []


def test_not_cancelled_before_30s(env):
    env.start("Nhip")
    env.t += UNLOCK_SECONDS - 1
    env.rules.tick()
    assert env.rules.job is not None


def test_battery_exact_and_low_stock_alert(env):
    assert env.start("Pin AA", 3)[0]
    env.box(500 - 3 * 13.7 + 1.0)      # lệch 1 g, trong dung sai 2 + 0,5 x 3
    assert env.tx()["status"] == "borrowed" and env.tx()["qty"] == 3
    assert env.tool("Pin AA")["qty_available"] == 3
    env.t += SESSION_SECONDS
    env.swipe()
    assert env.rules.borrow(env.tool("Pin AA")["id"], 2) == (False, "over_limit")  # 3 + 2 > 4
    ok, _ = env.rules.borrow(env.tool("Pin AA")["id"], 1)
    assert ok
    env.box(500 - 13.7 - 3 * 13.7)      # hộp đã khóa ở 500; lấy thêm 1 cell
    env.box(500 - 13.7)
    assert env.tx()["qty"] == 1
    assert "low_stock" in env.alerts()   # còn 2 cell


def test_battery_fewer_cells_accepted_at_timeout_with_alert(env):
    env.start("Pin AA", 3)
    env.box(500 - 2 * 13.7)              # chỉ lấy 2 cell
    assert env.rules.job is not None      # chưa khớp 3 nên chờ
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["status"] == "borrowed" and env.tx()["qty"] == 2
    assert env.tool("Pin AA")["qty_available"] == 4
    assert "qty_differs" in env.alerts()


def test_battery_more_cells_warns_on_screen_and_tells_manager(env):
    env.start("Pin AA", 2)
    env.box(500 - 4 * 13.7)
    assert env.state["borrow"]["taken"] == 4 and env.last_lcd() == ["Lay du: 4 pin", "Chi muon 2 pin"]
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["qty"] == 4 and env.tool("Pin AA")["qty_available"] == 2
    assert env.last_lcd() == ["Lay 4, chon 2", "Da bao quan ly"]
    msg = env.db.query("SELECT message FROM alerts WHERE kind='qty_differs'")[0]["message"]
    assert msg.startswith("Nguyễn Minh Khoa (1) chọn 2 Pin AA nhưng lấy 4")


def test_battery_taken_after_box_locked_is_counted(env):
    env.start("Pin AA", 2)
    env.box(500 - 2 * 13.7)                      # đủ số: chấm xong ngay
    env.box(500 - 4 * 13.7, "locked")            # nắp còn mở, lấy thêm 2 viên
    assert env.tx()["qty"] == 4 and env.tool("Pin AA")["qty_available"] == 2
    assert env.alerts().count("qty_differs") == 1
    env.box(500 - 4 * 13.7, "locked")
    env.t += UNLOCK_SECONDS
    env.box(500 - 5 * 13.7, "locked")            # quá thời gian theo dõi
    assert env.tx()["qty"] == 4 and env.alerts().count("qty_differs") == 1


def test_battery_weight_outside_tolerance_is_anomaly(env):
    env.start("Pin AA", 2)
    env.box(500 - 2 * 13.7 - 9.0)        # lệch 9 g, không khớp số viên nào
    env.expire()
    assert env.tx()["status"] == "anomaly"


def test_weight_must_be_stable_to_count(env):
    env.start("Kim cat")
    env.box(500 - 47.0, stable=False)
    assert env.rules.job is not None
    env.box(500 - 47.0, stable=True)
    assert env.rules.job is None


@pytest.mark.parametrize("change, code", [
    (lambda e: e.state.update(status={"value": "offline"}), "esp32_offline"),
    (lambda e: e.state["box"].update(lock="open"), "box_not_ready"),
    (lambda e: e.state["box"].update(stable=False), "box_not_ready"),
    (lambda e: e.state.pop("box"), "box_not_ready"),
    (lambda e: e.db.execute("UPDATE tools SET faulty=1"), "tool_faulty"),
    (lambda e: e.db.execute("UPDATE tools SET qty_available=0"), "out_of_stock"),
])
def test_borrow_refused(env, change, code):
    env.swipe()
    change(env)
    assert env.rules.borrow(env.tool("Kim cat")["id"]) == (False, code)
    assert env.cmds("lab/cabB/cmd") == []


def test_borrow_bad_requests(env):
    env.swipe()
    assert env.rules.borrow(999) == (False, "no_tool")
    assert env.rules.borrow(env.tool("Kim cat")["id"], 2) == (False, "bad_qty")
    assert env.rules.borrow(env.tool("Pin AA")["id"], 0) == (False, "over_limit")
    assert env.rules.borrow(env.tool("Pin AA")["id"], 5) == (False, "over_limit")


def test_second_person_blocked_while_box_open(env):
    env.start("Nhip")
    assert env.swipe() == "busy"
    assert env.rules.borrow(1) == (False, "busy")


def test_esp32_ack_failure_ends_job(env):
    ok, _ = env.start("Nhip")
    cid = env.cmds("lab/cabB/cmd")[-1]["cid"]
    env.rules.on_event("ack_box", {"cid": "C-khac", "ok": False})   # ack của lệnh khác: bỏ qua
    assert env.rules.job is not None
    env.rules.on_event("ack_box", {"cid": cid, "ok": False})
    assert env.tx()["status"] == "cancelled"


def test_fault_button_sets_flag_only_with_session(env):
    for _ in range(2):                                      # chưa quẹt thẻ: báo quản lý một lần, không khóa món
        assert env.rules.on_event("button", {"btn": "fault"}) == "fault_unknown"
    assert env.alerts() == ["fault"] and env.last_lcd() == ["Da bao quan ly", "Chua ro mon nao"]
    assert env.db.query("SELECT COUNT(*) AS n FROM tools WHERE faulty=1")[0]["n"] == 0
    env.swipe()
    assert env.rules.on_event("button", {"btn": "fault"}) == "fault_flag"
    assert env.state["session"]["fault"] is True


def test_report_fault_blocks_borrowing_until_cleared(env):
    kc = env.tool("Kim cat")["id"]
    assert env.rules.set_fault(kc, True)
    assert "fault" in env.alerts()
    env.swipe()
    assert env.rules.borrow(kc) == (False, "tool_faulty")
    assert env.rules.set_fault(kc, False)
    assert env.rules.borrow(kc)[0] is True
    assert env.rules.set_fault(env.tool("Pin AA")["id"], True) is False   # pin không báo hỏng
    assert env.rules.set_fault(999, True) is False


def test_cids_are_unique(env):
    env.swipe()
    env.rules.borrow(env.tool("Nhip")["id"])
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    cids = [p["cid"] for _, p in env.sent]
    assert len(cids) == len(set(cids)) >= 3


def test_duplicate_card_event_handled_once(env):
    # qua handle_message: cùng eid chỉ chạy luật một lần
    payload = json.dumps({"eid": "E1-1", "uid": env.uid}).encode()
    for _ in range(2):
        handle_message(env.db, env.state, "lab/kioskA/card", payload, rules=env.rules)
    assert len(env.cmds("lab/kioskA/cmd")) == 1


def test_lcd_literals_fit_16_chars():
    # ascii16 cắt âm thầm, nên kiểm tra các chuỗi cố định trong rules.py không bị cắt
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "app" / "rules.py").read_text(encoding="utf-8")
    texts = [s for call in re.findall(r"(?:_kiosk|_reject)\(\[(.*?)\]", src) for s in re.findall(r'"([^"]*)"', call)]
    assert len(texts) > 10
    assert [s for s in texts if len(re.sub(r"\{[^}]*\}", "00", s)) > 16] == []   # {n} in ra tối đa 2 chữ số


def test_closed_too_early_is_fixed_by_weight_after_lock(env):
    env.start("Kim cat")
    assert env.rules.close_box(env.user) == (True, "cancelled")   # cân chưa kịp báo
    env.box(500 - 47.0, "locked")                                  # ESP32 gửi lại số sau khi khóa
    assert env.tx()["status"] == "borrowed" and env.tool("Kim cat")["qty_available"] == 0
    env.box(500 - 47.0, "locked")                                  # chỉ xét một lần
    assert env.tool("Kim cat")["qty_available"] == 0


def test_cancelled_stays_cancelled_when_weight_unchanged(env):
    env.start("Nhip")
    env.rules.close_box(env.user)
    env.box(500.0, "locked")
    env.box(400.0, "locked")                                       # lần gửi sau không đổi kết quả
    assert env.tx()["status"] == "cancelled"


def test_second_card_cannot_take_over_session(env):
    env.db.execute("INSERT INTO users (mssv, name, card_uid, created_at) VALUES ('2', 'B', 'BBBB0002', 'x')")
    assert env.swipe() == "session"
    assert env.swipe("BBBB0002") == "busy"
    assert env.rules.session["user_id"] == env.user


def test_anomaly_from_open_lid_is_fixed_after_lid_closes(env):
    env.start("Mo let")
    env.box(500 - 143.0 + 12)                  # nắp mở làm cân đọc dư 12 g
    env.expire()
    assert env.tx()["status"] == "anomaly"
    env.box(500 - 143.0 + 11, "locked")         # nắp đang đóng dở
    assert env.tx()["status"] == "anomaly"
    env.box(500 - 143.0, "locked")
    assert env.tx()["status"] == "borrowed" and env.tool("Mo let")["qty_available"] == 0
    env.box(500 - 143.0, "locked")             # không trừ kho lần hai
    assert env.tool("Mo let")["qty_available"] == 0


def test_resolved_anomaly_is_not_changed_again(env):
    env.start("Mo let")
    env.box(500 - 143.0 + 12)
    env.expire()
    assert env.rules.resolve_anomaly(env.tx()["id"], "cancelled") == (True, "cancelled")
    env.box(500 - 143.0, "locked")
    assert env.tx()["status"] == "cancelled" and env.tool("Mo let")["qty_available"] == 1


def test_mismatch_waits_for_lid_before_judging(env):
    env.start("Mo let")
    env.box(500 - 143.0 + 13)                     # nắp mở: lệch 13 g
    assert env.rules.close_box(env.user) == (True, "checking")
    assert env.tx()["status"] == "pending" and env.alerts() == []
    assert env.last_lcd() == ["Dong nap hop", "Dang kiem tra"]
    assert env.rules.close_box(env.user) == (True, "checking")   # bấm lại không kết luận sớm
    env.box(500 - 143.0 + 3, "locked")            # đóng nắp: trong dung sai hộp (10 g)
    assert env.tx()["status"] == "borrowed" and env.alerts() == []


def test_manager_sets_borrow_time(env):
    assert env.state["borrow_minutes"] == 120
    env.rules.set_borrow_minutes(15)
    env.start("Kim cat")
    env.box(500 - 47.0)
    assert env.tx()["due_at"] == iso(env.t + 15 * 60) and env.state["borrow_minutes"] == 15


@pytest.mark.parametrize("before_borrow, taken", [(True, True), (False, True), (False, False)])
def test_fault_button_while_borrowing(env, before_borrow, taken):
    env.swipe()
    if before_borrow:
        env.rules.on_event("button", {"btn": "fault"})
    assert env.rules.borrow(env.tool("Kim cat")["id"])[0]
    if not before_borrow:
        assert env.rules.on_event("button", {"btn": "fault"}) == "fault_flag"
    if taken:
        env.box(500 - 47.0)
    else:
        env.expire()
    assert env.tool("Kim cat")["faulty"] == 1 and env.alerts().count("fault") == 1


def test_box_negative_while_idle_zeroes_itself(env):
    zeros = lambda: env.cmds("lab/kioskA/cmd").count("cal zero box")

    def read(g, lock="locked"):     # ngoài test, handle_message ghi số này vào state
        env.state["box"] = {"g": g, "stable": True, "lock": lock}

    def wait(seconds):
        for _ in range(2):          # nhịp đầu ghi mốc, nhịp sau xét thời gian
            env.rules.tick()
            env.t += seconds

    read(-9.0)
    wait(29)
    assert zeros() == 0             # chưa đủ 30 s
    env.rules.tick()
    env.t += 2
    env.rules.tick()
    assert zeros() == 1
    for g, lock in ((-2.0, "locked"), (-9.0, "open"), (150.0, "locked")):
        read(g, lock)
        wait(60)
    read(-9.0)
    env.swipe()                     # có người đang dùng trạm
    env.rules.tick()
    env.t += 31
    env.rules.tick()
    assert zeros() == 1


def test_borrower_chooses_duration_up_to_managers_limit(env):
    env.swipe()
    kim = env.tool("Kim cat")["id"]
    for minutes in (0, 121):                                  # mặc định tối đa 2 giờ
        assert env.rules.borrow(kim, minutes=minutes) == (False, "bad_duration")
    assert env.rules.borrow(kim, minutes=60)[0]
    env.box(500 - 47.0)
    assert env.tx()["due_at"] == iso(env.t + 3600)
