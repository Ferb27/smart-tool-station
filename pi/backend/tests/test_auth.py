import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import auth
from app.db import Database
from app.main import create_app
from app.rules import ENROLL_SECONDS
from conftest import MANAGER_HASH, MANAGER_PW, login_manager
from test_rules import Env, env  # noqa: F401  (fixture env)


# ---------- băm và đăng nhập ----------
def test_hash_roundtrip_and_salt():
    h1, h2 = auth.hash_secret("123456", iterations=1000), auth.hash_secret("123456", iterations=1000)
    assert h1 != h2                                    # muối khác nhau
    assert auth.check_secret("123456", h1) and not auth.check_secret("123457", h1)
    assert "123456" not in h1
    assert not auth.check_secret("x", None) and not auth.check_secret("x", "rac")


def make_auth(tmp_path):
    t = {"now": 1_800_000_000.0}
    db = Database(str(tmp_path / "t.db"))
    a = auth.Auth(db, MANAGER_HASH, clock=lambda: t["now"])
    uid = auth.create_user(db, "20221234", "Khoa", "123456")
    return a, db, t, uid


def test_student_login_and_session(tmp_path):
    a, db, t, uid = make_auth(tmp_path)
    token, err = a.login_student("20221234", "123456")
    assert err is None and a.get(token)["name"] == "Khoa"
    assert a.login_student("20221234", "000000") == (None, "bad_credentials")
    assert a.login_student("99999999", "123456") == (None, "bad_credentials")   # không lộ MSSV nào có
    a.logout(token)
    assert a.get(token) is None


def test_session_expires_after_8_hours(tmp_path):
    a, db, t, uid = make_auth(tmp_path)
    token, _ = a.login_student("20221234", "123456")
    t["now"] += 8 * 3600 - 1
    assert a.get(token)
    t["now"] += 2
    assert a.get(token) is None
    assert db.query("SELECT * FROM sessions") == []     # phiên hết hạn bị xóa


def test_lockout_after_five_failures(tmp_path):
    a, db, t, uid = make_auth(tmp_path)
    for _ in range(5):
        assert a.login_student("20221234", "000000")[1] == "bad_credentials"
    assert a.login_student("20221234", "123456") == (None, "locked")    # đúng PIN cũng bị khóa
    t["now"] += 61
    assert a.login_student("20221234", "123456")[1] is None


def test_deactivated_user_cannot_login_and_loses_session(tmp_path):
    a, db, t, uid = make_auth(tmp_path)
    token, _ = a.login_student("20221234", "123456")
    db.execute("UPDATE users SET active=0 WHERE id=?", (uid,))
    assert a.get(token) is None
    assert a.login_student("20221234", "123456")[1] == "bad_credentials"


def test_manager_login_needs_hash(tmp_path, monkeypatch):
    monkeypatch.delenv("MANAGER_PASSWORD_HASH", raising=False)
    a, db, t, uid = make_auth(tmp_path)
    assert a.login_manager(MANAGER_PW)[1] is None and a.login_manager("sai")[1] == "bad_credentials"
    off = auth.Auth(db)                                  # không cấu hình thì không ai vào được
    assert off.login_manager(MANAGER_PW) == (None, "manager_disabled")


def test_create_user_validation(tmp_path):
    db = Database(str(tmp_path / "t.db"))
    for args, code in [(("abc", "A", "123456"), "bad_mssv"), (("20221234", " ", "123456"), "bad_name"),
                       (("20221234", "A", "12345"), "bad_pin"), (("20221234", "A", "12345a"), "bad_pin")]:
        with pytest.raises(ValueError, match=code):
            auth.create_user(db, *args)
    auth.create_user(db, "20221234", "A", "123456")
    with pytest.raises(ValueError, match="mssv_exists"):
        auth.create_user(db, "20221234", "B", "123456")
    assert "123456" not in str(db.query("SELECT pin_hash FROM users"))


def test_change_pin(tmp_path):
    a, db, t, uid = make_auth(tmp_path)
    assert a.change_pin(uid, "000000", "654321") == "bad_credentials"
    assert a.change_pin(uid, "123456", "12") == "bad_pin"
    assert a.change_pin(uid, "123456", "654321") is None
    assert a.login_student("20221234", "654321")[1] is None


# ---------- API ----------
@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as c:
        c.app = app
        yield c


def student_client(app, mssv="20221234", pin="123456"):
    c = TestClient(app)
    r = c.post("/api/login/student", json={"mssv": mssv, "pin": pin})
    assert r.status_code == 200, r.text
    return c


def test_endpoints_need_login(client):
    for method, url in [("get", "/api/state"), ("get", "/api/tools"), ("get", "/api/events"),
                        ("get", "/api/transactions"), ("get", "/api/alerts"), ("get", "/api/me"),
                        ("post", "/api/borrow"), ("post", "/api/ai/classify"), ("get", "/api/users")]:
        assert getattr(client, method)(url).status_code == 401, url
    assert client.get("/api/health").status_code == 200


def test_login_cookie_flags_and_logout(client):
    r = client.post("/api/login/manager", json={"password": MANAGER_PW})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "max-age=28800" in cookie and "samesite=lax" in cookie
    assert client.get("/api/me").json()["role"] == "manager"
    client.post("/api/logout")
    assert client.get("/api/me").status_code == 401


def test_login_errors(client):
    assert client.post("/api/login/manager", json={"password": "sai"}).status_code == 401
    r = None
    for _ in range(5):
        r = client.post("/api/login/student", json={"mssv": "20221234", "pin": "000000"})
    assert client.post("/api/login/student", json={"mssv": "20221234", "pin": "000000"}).status_code == 429


def test_roles_are_separated(client):
    login_manager(client)
    assert client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"}).status_code == 200
    s = student_client(client.app)
    assert s.get("/api/me").json()["name"] == "Khoa"
    for method, url in [("get", "/api/events"), ("get", "/api/alerts"), ("get", "/api/users"),
                        ("post", "/api/tools/1/clear_fault"), ("post", "/api/users/1/enroll"),
                        ("post", "/api/ai/classify")]:
        assert getattr(s, method)(url).status_code == 403, url
    assert s.post("/api/tools/1/fault").status_code == 403          # chưa mượn thì không báo hỏng được
    client.app.state.db.execute("INSERT INTO transactions (user_id, tool_id, status, borrowed_at)"
                                " SELECT id, 1, 'returned', 'x' FROM users WHERE mssv='20221234'")
    assert s.post("/api/tools/1/fault").status_code == 200          # đã mượn: được báo hỏng
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404
    assert client.post("/api/borrow", json={"tool_id": 1}).status_code == 403   # quản lý không mượn


def test_student_sees_only_own_transactions_and_no_card_uid(client):
    login_manager(client)
    db, state = client.app.state.db, client.app.state.state
    a = client.post("/api/users", json={"mssv": "20221234", "name": "A", "pin": "123456"}).json()["id"]
    b = client.post("/api/users", json={"mssv": "20225678", "name": "B", "pin": "123456"}).json()["id"]
    for uid in (a, b):
        db.execute("INSERT INTO transactions (user_id, tool_id, qty, status) VALUES (?, 1, 1, 'borrowed')", (uid,))
    state["card"] = {"uid": "04A1B2C3"}
    state["enroll"] = {"status": "waiting"}
    s = student_client(client.app)
    assert [t["user_id"] for t in s.get("/api/transactions").json()] == [a]
    assert len(client.get("/api/transactions").json()) == 2
    assert "card" not in s.get("/api/state").json() and "enroll" not in s.get("/api/state").json()
    assert "card" in client.get("/api/state").json()


def test_websocket_requires_login_and_filters_by_role(client):
    login_manager(client)
    client.post("/api/users", json={"mssv": "20221234", "name": "A", "pin": "123456"})
    client.app.state.state["card"] = {"uid": "04A1B2C3"}
    with pytest.raises(WebSocketDisconnect) as e:
        with TestClient(client.app).websocket_connect("/ws"):
            pass
    assert e.value.code == 4401
    with client.websocket_connect("/ws") as ws:
        assert "card" in ws.receive_json()
    with student_client(client.app).websocket_connect("/ws") as ws:
        assert "card" not in ws.receive_json()


def test_user_management_api(client):
    login_manager(client)
    r = client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"})
    uid = r.json()["id"]
    assert client.post("/api/users", json={"mssv": "20221234", "name": "X", "pin": "123456"}).status_code == 409
    assert client.post("/api/users", json={"mssv": "20221234", "name": "X", "pin": "1"}).status_code == 400
    users = client.get("/api/users").json()
    assert users[0]["has_card"] == 0 and "pin_hash" not in users[0]
    client.post(f"/api/users/{uid}/active", json={"active": False})
    assert client.post("/api/login/student", json={"mssv": "20221234", "pin": "123456"}).status_code == 401


def test_change_pin_api(client):
    login_manager(client)
    client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"})
    s = student_client(client.app)
    assert s.post("/api/me/pin", json={"old_pin": "000000", "new_pin": "654321"}).status_code == 401
    assert s.post("/api/me/pin", json={"old_pin": "123456", "new_pin": "6543"}).status_code == 400
    assert s.post("/api/me/pin", json={"old_pin": "123456", "new_pin": "654321"}).status_code == 200
    student_client(client.app, pin="654321")


def test_borrow_must_match_card_holder(client):
    login_manager(client)
    for m in ("20221234", "20225678"):
        client.post("/api/users", json={"mssv": m, "name": m, "pin": "123456"})
    app = client.app
    app.state.state.update({"status": {"value": "online"}, "box": {"g": 500.0, "stable": True, "lock": "locked"}})
    app.state.db.execute("UPDATE users SET card_uid='04A1B2C3' WHERE mssv='20221234'")
    app.state.rules.publish = lambda t, p: None
    app.state.rules.on_event("card", {"uid": "04A1B2C3"})
    other = student_client(app, "20225678")
    r = other.post("/api/borrow", json={"tool_id": 1})
    assert r.status_code == 403 and r.json()["detail"]["error"] == "not_your_session"
    assert student_client(app, "20221234").post("/api/borrow", json={"tool_id": 1}).status_code == 200


# ---------- đăng ký thẻ (Rules) ----------
def test_enroll_assigns_card(env):  # noqa: F811
    uid = auth.create_user(env.db, "20225678", "Tran B", "123456")
    ok, name = env.rules.start_enroll(uid)
    assert ok and name == "Tran B" and env.state["enroll"]["status"] == "waiting"
    cmd = env.cmds("lab/kioskA/cmd")[-1]
    assert cmd["mode"] == "enroll" and cmd["lcd"] == ["Quet the moi", "tai quay"]
    assert env.swipe("0AAA1111") == "enrolled"
    assert env.db.query("SELECT card_uid FROM users WHERE id=?", (uid,))[0]["card_uid"] == "0AAA1111"
    assert env.state["enroll"]["status"] == "done" and env.rules.enroll is None
    assert env.swipe("0AAA1111") == "session"            # thẻ vừa đăng ký dùng được ngay


def test_enroll_rejects_duplicate_uid_then_accepts_other(env):  # noqa: F811
    uid = auth.create_user(env.db, "20225678", "Tran B", "123456")
    env.rules.start_enroll(uid)
    assert env.swipe(env.uid) == "duplicate"             # thẻ của Khoa
    assert env.state["enroll"]["status"] == "duplicate" and env.rules.enroll
    assert env.db.query("SELECT card_uid FROM users WHERE id=?", (uid,))[0]["card_uid"] is None
    assert env.swipe("0BBB2222") == "enrolled"


def test_enroll_reregister_same_card_and_replace(env):  # noqa: F811
    env.rules.start_enroll(env.user)                     # Khoa quẹt lại đúng thẻ cũ: không báo trùng
    assert env.swipe(env.uid) == "enrolled"
    env.rules.start_enroll(env.user)                     # mất thẻ, đổi sang thẻ mới
    assert env.swipe("0CCC3333") == "enrolled"
    assert env.db.query("SELECT card_uid FROM users WHERE id=?", (env.user,))[0]["card_uid"] == "0CCC3333"


def test_enroll_timeout_cancel_and_errors(env):  # noqa: F811
    uid = auth.create_user(env.db, "20225678", "Tran B", "123456")
    env.rules.start_enroll(uid)
    env.t += ENROLL_SECONDS + 1
    env.rules.tick()
    assert env.state["enroll"]["status"] == "timeout" and env.rules.enroll is None
    assert env.swipe() == "session"                       # sau hết giờ quẹt thẻ bình thường
    env.rules.start_enroll(uid)
    assert env.rules.cancel_enroll() and env.state["enroll"]["status"] == "cancelled"
    assert not env.rules.cancel_enroll()
    assert env.rules.start_enroll(9999) == (False, "no_user")
    env.state["status"]["value"] = "offline"
    assert env.rules.start_enroll(uid) == (False, "esp32_offline")


def test_enroll_api(client):
    login_manager(client)
    uid = client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"}).json()["id"]
    sent = []
    client.app.state.rules.publish = lambda t, p: sent.append((t, p))
    assert client.post(f"/api/users/{uid}/enroll").status_code == 503     # chưa online
    client.app.state.state["status"] = {"value": "online"}
    assert client.post(f"/api/users/{uid}/enroll").status_code == 200
    assert client.post("/api/users/999/enroll").status_code == 404
    assert client.app.state.state["enroll"]["status"] == "waiting"
    client.app.state.rules.on_event("card", {"uid": "0AAA1111"})
    assert client.get("/api/users").json()[0]["has_card"] == 1


def test_transactions_have_names_and_me_has_card(client):
    login_manager(client)
    uid = client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"}).json()["id"]
    client.app.state.db.execute("INSERT INTO transactions (user_id, tool_id, qty, status) VALUES (?, 1, 1, 'borrowed')", (uid,))
    row = client.get("/api/transactions").json()[0]
    assert (row["user_name"], row["mssv"], row["tool_name"]) == ("Khoa", "20221234", "Kim cat")
    s = student_client(client.app)
    assert s.get("/api/me").json()["has_card"] is False
    client.app.state.db.execute("UPDATE users SET card_uid='04A1B2C3' WHERE id=?", (uid,))
    me = s.get("/api/me").json()
    assert me["has_card"] is True and "card_uid" not in me


def test_web_files_are_not_cached_but_login_page_is_public(client):
    r = TestClient(client.app).get("/login.html")           # chưa đăng nhập vẫn mở được trang đăng nhập
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/api/health").headers


def test_clear_debt_is_manager_only(client):
    login_manager(client)
    uid = client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"}).json()["id"]
    tx = client.app.state.db.execute(
        "INSERT INTO transactions (user_id, tool_id, qty, qty_returned, debt_qty, status) VALUES (?, 5, 3, 2, 1, 'returned')", (uid,))
    s = student_client(client.app)
    assert s.post(f"/api/transactions/{tx}/clear_debt").status_code == 403
    assert client.post("/api/transactions/9999/clear_debt").status_code == 404
    assert client.post(f"/api/transactions/{tx}/clear_debt").json() == {"ok": True, "cleared": 1}
    assert client.app.state.db.query("SELECT debt_qty FROM transactions WHERE id=?", (tx,))[0]["debt_qty"] == 0


def test_manual_return_is_manager_only(client):
    login_manager(client)
    uid = client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"}).json()["id"]
    tx = client.app.state.db.execute(
        "INSERT INTO transactions (user_id, tool_id, qty, status) VALUES (?, 1, 1, 'borrowed')", (uid,))
    s = student_client(client.app)
    assert s.post(f"/api/transactions/{tx}/return").status_code == 403
    assert client.post(f"/api/transactions/{tx}/return").json() == {"ok": True, "qty": 1}
    assert client.post(f"/api/transactions/{tx}/return").status_code == 409


def test_resolve_anomaly_is_manager_only(client):
    login_manager(client)
    uid = client.post("/api/users", json={"mssv": "20221234", "name": "Khoa", "pin": "123456"}).json()["id"]
    tx = client.app.state.db.execute(
        "INSERT INTO transactions (user_id, tool_id, qty, status) VALUES (?, 1, 1, 'anomaly')", (uid,))
    s = student_client(client.app)
    assert s.post(f"/api/transactions/{tx}/resolve/borrowed").status_code == 403
    assert client.post(f"/api/transactions/{tx}/resolve/returned").status_code == 422
    client.app.state.rules.job = {"started": float("inf")}              # hộp đang mở
    assert client.post(f"/api/transactions/{tx}/resolve/borrowed").json()["detail"]["error"] == "busy"
    client.app.state.rules.job = None
    assert client.post(f"/api/transactions/{tx}/resolve/borrowed").json() == {"ok": True, "status": "borrowed"}
    assert client.post(f"/api/transactions/{tx}/resolve/cancelled").status_code == 409


def test_only_manager_changes_borrow_time(client):
    assert client.post("/api/settings", json={"borrow_minutes": 5}).status_code == 401
    login_manager(client)
    assert client.post("/api/settings", json={"borrow_minutes": 0}).status_code == 422
    assert client.post("/api/settings", json={"borrow_minutes": 5}).status_code == 200
    assert client.get("/api/state").json()["borrow_minutes"] == 5


def test_manager_sets_camera_address(client, monkeypatch):
    from app import ai

    def grab(self):
        if "10.0.0.9" not in self.url:
            raise ai.AiError("camera_error", "timeout")
        return b"\xff\xd8anh"
    monkeypatch.setattr(ai.HttpCamera, "grab", grab)
    assert client.post("/api/camera", json={"url": "10.0.0.9"}).status_code == 401
    login_manager(client)
    ok = client.post("/api/camera", json={"url": " http://10.0.0.9:8080/ "}).json()
    assert ok["camera_url"] == "http://10.0.0.9:8080/shot.jpg"
    assert client.post("/api/camera", json={"url": "10.0.0.8"}).status_code == 502     # không nối được: giữ cái cũ
    for bad in ("ftp://10.0.0.9", "10.0.0.9:abc", "   "):
        assert client.post("/api/camera", json={"url": bad}).status_code == 400
    assert client.app.state.ai.camera.url == ok["camera_url"]
    assert client.app.state.db.query("SELECT value FROM settings WHERE key='camera_url'")[0]["value"] == ok["camera_url"]
    assert client.get("/api/camera/image").content == b"\xff\xd8anh"
