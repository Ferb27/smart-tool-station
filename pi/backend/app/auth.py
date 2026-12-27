# Đăng nhập (T28): sinh viên bằng MSSV + PIN 6 số, quản lý bằng một mật khẩu chung.
# PIN và mật khẩu băm pbkdf2-sha256 (có muối), không lưu bản rõ. Phiên lưu trong bảng sessions của SQLite,
# cookie chỉ chứa mã ngẫu nhiên nên khởi động lại Pi không mất phiên và có thể thu hồi.
import hashlib
import hmac
import os
import re
import secrets
import time

from .db import now

ITERATIONS = 200_000
SESSION_SECONDS = 8 * 3600        # cookie phiên 8 giờ
MAX_FAILS = 5                     # sai 5 lần thì khóa 60 s (PIN chỉ có 1 triệu khả năng)
LOCK_SECONDS = 60
PIN_RE = re.compile(r"^\d{6}$")
MSSV_RE = re.compile(r"^\d{6,12}$")


def hash_secret(secret, salt=None, iterations=ITERATIONS):
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", secret.encode(), salt, iterations)
    return f"pbkdf2${iterations}${salt.hex()}${h.hex()}"


def check_secret(secret, stored):
    try:
        _, it, salt, h = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", secret.encode(), bytes.fromhex(salt), int(it))
        return hmac.compare_digest(calc.hex(), h)
    except (AttributeError, ValueError):       # stored là None hoặc sai định dạng
        return False


def create_user(db, mssv, name, pin, role="student"):
    """Thêm người dùng chưa có thẻ. Trả id; ValueError('bad_mssv' | 'bad_name' | 'bad_pin' | 'mssv_exists')."""
    name = (name or "").strip()
    if not MSSV_RE.match(mssv or ""):
        raise ValueError("bad_mssv")
    if not 1 <= len(name) <= 60:
        raise ValueError("bad_name")
    if not PIN_RE.match(pin or ""):
        raise ValueError("bad_pin")
    if db.query("SELECT 1 FROM users WHERE mssv=?", (mssv,)):
        raise ValueError("mssv_exists")
    return db.execute("INSERT INTO users (mssv, name, role, pin_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                      (mssv, name, role, hash_secret(pin), now()))


DUMMY_HASH = hash_secret("x")


class Auth:
    def __init__(self, db, manager_hash=None, clock=time.time):
        self.db = db
        self.manager_hash = manager_hash or os.getenv("MANAGER_PASSWORD_HASH", "")
        self.clock = clock
        self.fails = {}            # khóa (mssv hoặc "manager") -> [số lần sai, khóa đến lúc]

    # ---------- chống dò mật khẩu ----------
    def _locked_for(self, key):
        n, until = self.fails.get(key, (0, 0))
        left = until - self.clock()
        return int(left) + 1 if left > 0 else 0

    def _fail(self, key):
        n, until = self.fails.get(key, (0, 0))
        n += 1
        self.fails[key] = [0, self.clock() + LOCK_SECONDS] if n >= MAX_FAILS else [n, 0]

    # ---------- đăng nhập, trả (mã phiên, None) hoặc (None, lỗi) ----------
    def login_student(self, mssv, pin):
        key = f"s:{mssv}"
        if self._locked_for(key):
            return None, "locked"
        rows = self.db.query("SELECT * FROM users WHERE mssv=? AND role='student'", (mssv,))
        user = rows[0] if rows else None
        # kiểm tra băm cả khi không có người dùng để thời gian trả lời không lộ MSSV nào tồn tại
        ok = check_secret(pin, user["pin_hash"] if user else DUMMY_HASH)      # một lần băm như khi MSSV có thật
        if not (user and ok and user["active"]):
            self._fail(key)
            return None, "bad_credentials"
        self.fails.pop(key, None)
        return self._new_session("student", user["id"]), None

    def login_manager(self, password):
        if not self.manager_hash:
            return None, "manager_disabled"
        if self._locked_for("manager"):
            return None, "locked"
        if not check_secret(password, self.manager_hash):
            self._fail("manager")
            return None, "bad_credentials"
        self.fails.pop("manager", None)
        return self._new_session("manager", None), None

    def _new_session(self, role, user_id):
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO sessions (token, role, user_id, expires) VALUES (?, ?, ?, ?)",
                        (token, role, user_id, self.clock() + SESSION_SECONDS))
        return token

    # ---------- tra phiên theo cookie ----------
    def get(self, token):
        """Trả {role, user_id, name, mssv} hoặc None (không có, hết hạn, tài khoản bị khóa)."""
        if not token:
            return None
        rows = self.db.query("SELECT * FROM sessions WHERE token=?", (token,))
        if not rows:
            return None
        s = rows[0]
        if s["expires"] < self.clock():
            self.logout(token)
            return None
        if s["role"] == "manager":
            return {"role": "manager", "user_id": None, "name": "Quan ly", "mssv": None}
        user = self.db.query("SELECT * FROM users WHERE id=?", (s["user_id"],))
        if not user or not user[0]["active"]:
            self.logout(token)
            return None
        return {"role": "student", "user_id": user[0]["id"], "name": user[0]["name"], "mssv": user[0]["mssv"]}

    def logout(self, token):
        self.db.execute("DELETE FROM sessions WHERE token=?", (token,))

    def purge(self):
        self.db.execute("DELETE FROM sessions WHERE expires < ?", (self.clock(),))

    def change_pin(self, user_id, old_pin, new_pin):
        """Trả None nếu xong, hoặc mã lỗi 'bad_pin' / 'bad_credentials'."""
        if not PIN_RE.match(new_pin or ""):
            return "bad_pin"
        user = self.db.query("SELECT * FROM users WHERE id=?", (user_id,))[0]
        if not check_secret(old_pin or "", user["pin_hash"]):
            return "bad_credentials"
        self.db.execute("UPDATE users SET pin_hash=? WHERE id=?", (hash_secret(new_pin), user_id))
        return None
