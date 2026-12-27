# T33: thông báo Telegram/Email, nhắc quá hạn, sao lưu, khôi phục, tắt hệ thống
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from restore_backup import restore

from app.backup import backup_db, latest_backup_today
from app.db import Database, iso
from app.main import create_app
from app.notify import Notifier
from conftest import MANAGER_HASH, login_manager

NOW = datetime(2026, 12, 6, 10, 0, 0).timestamp()


@pytest.fixture
def db(tmp_path):
    d = Database(str(tmp_path / "t.db"))
    d.execute("INSERT INTO users (id, mssv, name, created_at) VALUES (1, '20221234', 'An', 'x')")
    return d


def borrow(db, due_hours_ago):
    return db.execute(
        "INSERT INTO transactions (user_id, tool_id, qty, status, borrowed_at, due_at) VALUES (1, 1, 1, 'borrowed', 'x', ?)",
        (iso(NOW - due_hours_ago * 3600),))


def add_alert(db, kind="fault", age_s=10):
    return db.execute("INSERT INTO alerts (kind, message, created_at) VALUES (?, 'm', ?)", (kind, iso(NOW - age_s)))


class Recorder:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def __call__(self, subject, text):
        if self.fail:
            raise OSError("mat mang")
        self.sent.append((subject, text))


def test_overdue_reminded_once_per_day(db):
    borrow(db, due_hours_ago=1)          # quá hạn
    db.execute("INSERT INTO transactions (user_id, tool_id, status, due_at) VALUES (1, 2, 'borrowed', ?)",
               (iso(NOW + 100 * 3600),))     # chưa quá hạn
    clock = [NOW]
    n = Notifier(db, {}, clock=lambda: clock[0])
    assert n.scan_overdue() == 1
    assert n.scan_overdue() == 0          # quét lại sau 5 phút: chưa nhắc lần hai
    clock[0] += 23 * 3600
    assert n.scan_overdue() == 0
    clock[0] += 2 * 3600                  # qua 24 giờ
    assert n.scan_overdue() == 1
    assert [a["kind"] for a in db.query("SELECT kind FROM alerts")] == ["overdue", "overdue"]
    assert db.query("SELECT message FROM alerts")[0]["message"].endswith("hạn 09:00 ngày 06/12")


def test_returned_not_reminded(db):
    tx = borrow(db, due_hours_ago=1)
    db.execute("UPDATE transactions SET status='returned' WHERE id=?", (tx,))
    assert Notifier(db, {}, clock=lambda: NOW).scan_overdue() == 0


def test_send_pending_marks_sent_and_skips_no_ai(db):
    add_alert(db, "debt")
    add_alert(db, "no_ai")
    tg = Recorder()
    n = Notifier(db, {"telegram": tg}, clock=lambda: NOW)
    assert n.send_pending() == 1
    assert tg.sent[0] == ("[Trạm dụng cụ] Trả thiếu", "m\n(09:59 ngày 06/12)")
    assert n.send_pending() == 0          # không gửi lại


def test_send_pending_retries_when_offline(db):
    add_alert(db)
    bad, good = Recorder(fail=True), Recorder()
    n = Notifier(db, {"telegram": bad}, clock=lambda: NOW)
    assert n.send_pending() == 0
    assert db.query("SELECT sent FROM alerts")[0]["sent"] == 0
    n.senders = {"telegram": good}        # mạng có lại
    assert n.send_pending() == 1


def test_one_channel_failing_still_counts_as_sent(db):
    add_alert(db)
    n = Notifier(db, {"telegram": Recorder(fail=True), "email": Recorder()}, clock=lambda: NOW)
    assert n.send_pending() == 1


def test_no_channel_leaves_alerts_alone_and_old_ones_ignored(db):
    add_alert(db)
    assert Notifier(db, {}, clock=lambda: NOW).send_pending() == 0
    assert db.query("SELECT sent FROM alerts")[0]["sent"] == 0
    old = add_alert(db, age_s=2 * 86400)
    rec = Recorder()
    Notifier(db, {"telegram": rec}, clock=lambda: NOW).send_pending()
    assert db.query("SELECT sent FROM alerts WHERE id=?", (old,))[0]["sent"] == 0    # cũ hơn 24 giờ: bỏ


def test_old_database_is_migrated(tmp_path):
    path = str(tmp_path / "old.db")
    con = sqlite3.connect(path)
    con.executescript("""CREATE TABLE alerts (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL);
        INSERT INTO alerts (kind, message, created_at) VALUES ('fault', 'cu', 'x');""")
    con.close()
    d = Database(path)
    assert d.query("SELECT sent FROM alerts")[0]["sent"] == 1       # cảnh báo cũ coi như đã gửi
    d.query("SELECT reminded_at FROM transactions")


def test_backup_keeps_seven_and_restore_roundtrip(db, tmp_path):
    usb = tmp_path / "usb"
    usb.mkdir()
    base = datetime(2026, 12, 1, 2, 0, 0)
    for day in range(9):
        out = backup_db(tmp_path / "t.db", usb, when=base + timedelta(days=day))
    names = sorted(p.name for p in usb.glob("tram-*.db"))
    assert len(names) == 7 and names[-1] == out.name and names[0].startswith("tram-20261203")
    assert latest_backup_today(usb, when=base + timedelta(days=8))
    assert not latest_backup_today(usb, when=base + timedelta(days=20))

    # hỏng dữ liệu rồi khôi phục từ bản trên USB
    db.execute("DELETE FROM users")
    db.close()
    live = tmp_path / "t.db"
    restore(usb, live)
    again = Database(str(live))
    assert again.query("SELECT name FROM users")[0]["name"] == "An"
    assert list(tmp_path.glob("t.db.truoc-khoi-phuc-*"))            # CSDL cu van con


def test_backup_refuses_missing_usb_and_restore_refuses_bad_file(db, tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_db(tmp_path / "t.db", tmp_path / "khong-co-usb")
    bad = tmp_path / "tram-bad.db"
    bad.write_bytes(b"khong phai sqlite" * 100)
    with pytest.raises(Exception):
        restore(bad, tmp_path / "x.db")
    assert not (tmp_path / "x.db").exists()


def test_daily_job_backs_up_once_and_alerts_when_usb_missing(tmp_path, monkeypatch):
    usb = tmp_path / "usb"
    usb.mkdir()
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app):
        monkeypatch.setenv("BACKUP_DIR", str(usb))
        app.state.daily_job()
        app.state.daily_job()                                       # lần hai cùng ngày: không sao lưu nữa
        assert len(list(usb.glob("tram-*.db"))) == 1
        monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "rut-usb"))
        app.state.daily_job()
        assert app.state.db.query("SELECT kind FROM alerts")[-1]["kind"] == "backup_failed"


def test_shutdown_needs_manager_confirm_and_idle_box(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        assert client.post("/api/system/shutdown", json={"confirm": True}).status_code == 401
        login_manager(client)
        calls = []
        app.state.run_shutdown = lambda: calls.append(1) or 0
        assert client.post("/api/system/shutdown", json={}).status_code == 400
        app.state.rules.job = {"mode": "borrow"}                    # hộp đang mở
        assert client.post("/api/system/shutdown", json={"confirm": True}).status_code == 409
        app.state.rules.job = None
        assert client.post("/api/system/shutdown", json={"confirm": True}).status_code == 200
        assert calls == [1]
        app.state.run_shutdown = lambda: 1                          # sudo từ chối
        assert client.post("/api/system/shutdown", json={"confirm": True}).status_code == 500


def test_zero_box_needs_manager_idle_and_online(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        assert client.post("/api/box/zero").status_code == 401
        login_manager(client)
        sent = []
        app.state.mqtt = None
        assert client.post("/api/box/zero").status_code == 503
        app.state.mqtt = type("M", (), {"publish": lambda self, *a: sent.append(a), "stop": lambda self: None})()
        assert client.post("/api/box/zero").status_code == 503      # ESP32 chưa online
        app.state.state["status"] = {"value": "online"}
        app.state.rules.job = {"mode": "borrow"}                    # hộp đang mở
        assert client.post("/api/box/zero").status_code == 409
        app.state.rules.job, app.state.rules.recheck = None, {"tx_id": 1}
        assert sent == []
        assert client.post("/api/box/zero").status_code == 200
        assert sent == [("lab/kioskA/cmd", "cal zero box")]
        assert app.state.rules.recheck is None                      # đổi điểm 0 không phải là lấy/trả đồ
