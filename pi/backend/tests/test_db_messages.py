import json

from app.db import Database
from app.messages import handle_message


def make_db(tmp_path):
    return Database(str(tmp_path / "t.db"))


def msg(db, state, topic, payload):
    if not isinstance(payload, (bytes, str)):
        payload = json.dumps(payload)
    if isinstance(payload, str):
        payload = payload.encode()
    return handle_message(db, state, topic, payload)


def test_schema_wal_and_seed(tmp_path):
    db = make_db(tmp_path)
    names = [r["name"] for r in db.query("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in ("users", "tools", "transactions", "processed_events"):
        assert t in names
    assert db.query("PRAGMA journal_mode")[0]["journal_mode"] == "wal"
    assert db.query("PRAGMA synchronous")[0]["synchronous"] == 2   # FULL
    pin = db.query("SELECT * FROM tools WHERE kind='battery'")[0]
    assert (pin["qty_total"], pin["unit_mass_g"]) == (6, 13.7)
    assert len(db.query("SELECT * FROM tools")) == 5


def test_seed_not_duplicated_on_reopen(tmp_path):
    make_db(tmp_path).close()
    assert len(make_db(tmp_path).query("SELECT * FROM tools")) == 5


def test_card_saved_and_state_updated(tmp_path):
    db, state = make_db(tmp_path), {}
    assert msg(db, state, "lab/kioskA/card", {"eid": "E1-1", "uid": "04A1B2C3"}) == "ok"
    assert state["card"]["uid"] == "04A1B2C3"
    rows = db.query("SELECT * FROM processed_events")
    assert rows[0]["eid"] == "E1-1" and rows[0]["topic"] == "lab/kioskA/card"


def test_duplicate_eid_ignored(tmp_path):
    db, state = make_db(tmp_path), {}
    p = {"eid": "E1-2", "m": 352.4, "stable": True}
    assert msg(db, state, "lab/kioskA/tray", p) == "ok"
    state["tray"]["m"] = 999        # nếu bản trùng được xử lý lại thì số này bị ghi đè
    assert msg(db, state, "lab/kioskA/tray", p) == "duplicate"
    assert state["tray"]["m"] == 999
    assert len(db.query("SELECT * FROM processed_events")) == 1


def test_retained_box_state_restores_after_restart(tmp_path):
    # backend khởi động lại: eid đã có trong DB nhưng state trống -> vẫn khôi phục state
    db = make_db(tmp_path)
    p = {"eid": "E1-9", "g": 352.1, "stable": True, "lock": "locked", "n": 0}
    msg(db, {}, "lab/cabB/slot/1/state", p)
    new_state = {}
    assert msg(db, new_state, "lab/cabB/slot/1/state", p) == "duplicate"
    assert new_state["box"]["lock"] == "locked"


def test_empty_box_payload_drops_stale_state(tmp_path):
    db, state = make_db(tmp_path), {}
    msg(db, state, "lab/cabB/slot/1/state", {"eid": "E1-9", "g": 352.1, "stable": True, "lock": "locked"})
    assert msg(db, state, "lab/cabB/slot/1/state", b"") == "ok"
    assert "box" not in state


def test_status_plain_string_and_json_string(tmp_path):
    db, state = make_db(tmp_path), {}
    assert msg(db, state, "lab/ctrl/status", b"online") == "ok"
    assert state["status"]["value"] == "online"
    msg(db, state, "lab/ctrl/status", b'"offline"')
    assert state["status"]["value"] == "offline"


def test_env_has_no_eid(tmp_path):
    db, state = make_db(tmp_path), {}
    assert msg(db, state, "lab/cabB/env", {"t": 29.4, "rh": 72.5}) == "ok"
    assert state["env"]["rh"] == 72.5
    assert db.query("SELECT * FROM processed_events") == []


def test_bad_messages(tmp_path):
    db, state = make_db(tmp_path), {}
    assert msg(db, state, "lab/kioskA/card", b"khong phai json") == "bad"
    assert msg(db, state, "lab/kioskA/card", b"[1, 2]") == "bad"
    assert msg(db, state, "lab/kioskA/card", {"uid": "04A1B2C3"}) == "bad"   # thiếu eid
    assert msg(db, state, "lab/kioskA/card", {"eid": "", "uid": "x"}) == "bad"
    assert state == {} and db.query("SELECT * FROM processed_events") == []


def test_own_commands_and_unknown_topics_ignored(tmp_path):
    db, state = make_db(tmp_path), {}
    assert msg(db, state, "lab/kioskA/cmd", {"cid": "C-1", "lamp": 1}) == "ignored"
    assert msg(db, state, "lab/ctrl/ota", {"version": "1"}) == "ignored"
    assert msg(db, state, "other/topic", b"x") == "ignored"
    assert state == {}


def test_ack_updates_state_without_eid(tmp_path):
    db, state = make_db(tmp_path), {}
    assert msg(db, state, "lab/cabB/ack", {"cid": "C-89", "ok": True}) == "ok"
    assert state["ack_box"]["cid"] == "C-89"


def test_old_db_gets_mo_let_once(tmp_path):
    """CSDL tạo trước khi có mỏ lết được bổ sung đúng một dòng, mở lại không nhân đôi."""
    path = str(tmp_path / "old.db")
    db = Database(path)
    db.conn.execute("DELETE FROM tools WHERE name='Mo let'")
    db.conn.commit()
    db.conn.close()
    for _ in range(2):
        db = Database(path)
        rows = db.conn.execute("SELECT qty_total, unit_mass_g FROM tools WHERE name='Mo let'").fetchall()
        assert len(rows) == 1 and rows[0]["qty_total"] == 1
        db.conn.close()


def test_old_db_retires_removed_tool_and_keeps_history(tmp_path):
    """CSDL cũ còn "Kim bam cos": ngừng dùng (số lượng 0) nhưng giữ dòng và giao dịch đã ghi."""
    path = str(tmp_path / "old.db")
    db = Database(path)
    tool = db.execute("INSERT INTO tools (name, kind, qty_total, qty_available, unit_mass_g, tolerance_g)"
                      " VALUES ('Kim bam cos', 'tool', 1, 1, 145, 5)")
    user = db.execute("INSERT INTO users (name, created_at) VALUES ('A', 'x')")
    db.execute("INSERT INTO transactions (user_id, tool_id, status) VALUES (?, ?, 'returned')", (user, tool))
    db.close()
    db = Database(path)
    row = db.query("SELECT g.name, g.qty_total, g.qty_available FROM transactions t JOIN tools g ON g.id = t.tool_id")
    assert row == [{"name": "Kim bam cos", "qty_total": 0, "qty_available": 0}]
    db.close()


def test_old_db_gets_measured_masses_and_aa_cells(tmp_path):
    """CSDL cũ còn khối lượng cũ và pin 18650: đổi sang số đo thật; số đã chỉnh tay thì giữ."""
    path = str(tmp_path / "old.db")
    db = Database(path)
    db.execute("UPDATE tools SET unit_mass_g=112 WHERE name='Kim cat'")
    db.execute("UPDATE tools SET unit_mass_g=20 WHERE name='Nhip'")
    db.execute("UPDATE tools SET name='Pin 18650', unit_mass_g=46 WHERE name='Pin AA'")
    db.close()
    db = Database(path)
    mass = {r["name"]: r["unit_mass_g"] for r in db.query("SELECT name, unit_mass_g FROM tools")}
    assert mass["Kim cat"] == 47.0 and mass["Nhip"] == 20 and mass["Pin AA"] == 13.7
    assert "Pin 18650" not in mass
    db.close()
