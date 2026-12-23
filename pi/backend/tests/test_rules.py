import json

import pytest

from app.db import Database, iso
from app.messages import handle_message
from app.rules import Rules, ascii16, SESSION_SECONDS, UNLOCK_SECONDS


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
        return [a["kind"] for a in self.db.query("SELECT * FROM alerts")]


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
    env.box(500 - 112.0 + 0, "open")                        # kìm cắt nặng 112 g
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"
    assert env.tx()["status"] == "borrowed" and env.tx()["qty"] == 1
    assert env.tool("Kim cat")["qty_available"] == 0
    assert env.tx()["due_at"] == iso(env.t + 2 * 3600)
    assert env.rules.job is None and "borrow" not in env.state
    assert env.last_lcd()[0] == "Da muon xong"


def test_close_button_ends_job_early(env):
    env.start("Kim cat")
    assert env.state["borrow"]["user_id"] == env.user
    assert env.rules.close_box(env.user + 1) == (False, "not_your_session")
    assert env.rules.close_box(env.user) == (True, "cancelled")      # chưa lấy gì
    assert env.cmds("lab/cabB/cmd")[-1]["action"] == "lock"
    assert env.rules.close_box(env.user) == (False, "no_job")


def test_wrong_item_then_corrected_within_30s(env):
    env.start("Kim cat")
    env.box(500 - 145.0)         # lấy nhầm kìm bấm cos (145 g)
    assert env.rules.job is not None
    env.box(500.0)               # đặt lại
    env.box(500 - 112.0)         # lấy đúng
    assert env.tx()["status"] == "borrowed"


def test_wrong_item_at_timeout_is_anomaly(env):
    env.start("Kim cat")
    env.box(500 - 145.0)
    env.t += UNLOCK_SECONDS
    env.rules.tick()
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
    assert env.start("Pin 18650", 3)[0]
    env.box(500 - 3 * 46.0 + 1.0)      # lệch 1 g, trong dung sai 2 + 1,5 x 3
    assert env.tx()["status"] == "borrowed" and env.tx()["qty"] == 3
    assert env.tool("Pin 18650")["qty_available"] == 3
    env.t += SESSION_SECONDS
    env.swipe()
    assert env.rules.borrow(env.tool("Pin 18650")["id"], 2) == (False, "over_limit")  # 3 + 2 > 4
    ok, _ = env.rules.borrow(env.tool("Pin 18650")["id"], 1)
    assert ok
    env.box(500 - 46.0 - 3 * 46.0)      # hộp đã khóa ở 500; lấy thêm 1 cell
    env.box(500 - 46.0)
    assert env.tx()["qty"] == 1
    assert "low_stock" in env.alerts()   # còn 2 cell


def test_battery_fewer_cells_accepted_at_timeout_with_alert(env):
    env.start("Pin 18650", 3)
    env.box(500 - 2 * 46.0)              # chỉ lấy 2 cell
    assert env.rules.job is not None      # chưa khớp 3 nên chờ
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["status"] == "borrowed" and env.tx()["qty"] == 2
    assert env.tool("Pin 18650")["qty_available"] == 4
    assert "qty_differs" in env.alerts()


def test_battery_weight_outside_tolerance_is_anomaly(env):
    env.start("Pin 18650", 2)
    env.box(500 - 2 * 46.0 - 9.0)        # lệch 9 g > 2 + 3
    env.t += UNLOCK_SECONDS
    env.rules.tick()
    assert env.tx()["status"] == "anomaly"


def test_weight_must_be_stable_to_count(env):
    env.start("Kim cat")
    env.box(500 - 112.0, stable=False)
    assert env.rules.job is not None
    env.box(500 - 112.0, stable=True)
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
    assert env.rules.borrow(env.tool("Pin 18650")["id"], 0) == (False, "over_limit")
    assert env.rules.borrow(env.tool("Pin 18650")["id"], 5) == (False, "over_limit")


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
    assert env.rules.on_event("button", {"btn": "fault"}) == "ignored"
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
    assert env.rules.set_fault(env.tool("Pin 18650")["id"], True) is False   # pin không báo hỏng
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
    assert [s for s in texts if len(s) > 16] == []
