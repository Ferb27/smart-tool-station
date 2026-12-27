# CSDL SQLite: tạo bảng, bật WAL, lưu sự kiện MQTT (loại trùng theo eid).
import sqlite3
import threading
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id        INTEGER PRIMARY KEY,
    mssv      TEXT UNIQUE,              -- mã số sinh viên (quản lý có thể để trống)
    name      TEXT NOT NULL,
    role      TEXT NOT NULL DEFAULT 'student',   -- 'student' hoặc 'manager'
    pin_hash  TEXT,                     -- pbkdf2-sha256, xem app/auth.py
    card_uid  TEXT UNIQUE,              -- UID thẻ RFID, ví dụ 04A1B2C3
    active    INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

-- Mỗi dụng cụ là một dòng (qty_total = 1). Pin AA là một dòng, qty_total = số cell.
CREATE TABLE IF NOT EXISTS tools (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE,
    kind          TEXT NOT NULL,        -- 'tool' hoặc 'battery'
    qty_total     INTEGER NOT NULL,
    qty_available INTEGER NOT NULL,
    unit_mass_g   REAL NOT NULL,        -- khối lượng một cái (pin: m_unit)
    tolerance_g   REAL NOT NULL,        -- dung sai khối lượng khi trả
    faulty        INTEGER NOT NULL DEFAULT 0   -- 1 = báo hỏng, chờ quản lý kiểm tra, không cho mượn
);

CREATE TABLE IF NOT EXISTS transactions (
    id           INTEGER PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id),
    tool_id      INTEGER NOT NULL REFERENCES tools(id),
    qty          INTEGER NOT NULL DEFAULT 1,   -- số lượng mượn (pin: 1 - 4)
    qty_returned INTEGER NOT NULL DEFAULT 0,
    debt_qty     INTEGER NOT NULL DEFAULT 0,   -- nợ (trả thiếu pin)
    -- pending (chờ lấy đồ), borrowed, cancelled (không lấy gì), anomaly (khối lượng lệch);
    -- returned và các trạng thái trả làm ở T31
    status       TEXT NOT NULL DEFAULT 'pending',
    note         TEXT,
    borrowed_at  TEXT,
    due_at       TEXT,
    returned_at  TEXT,
    reminded_at  TEXT                  -- lần nhắc quá hạn gần nhất (T33), nhắc tối đa 1 lần/ngày
);

-- Cảnh báo cho quản lý (pin sắp hết, lấy lệch, báo hỏng, quá hạn...). sent = 1: đã đẩy qua Telegram/Email (app/notify.py).
CREATE TABLE IF NOT EXISTS alerts (
    id         INTEGER PRIMARY KEY,
    kind       TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL,
    sent       INTEGER NOT NULL DEFAULT 0
);

-- Cài đặt quản lý chỉnh trên web (hiện có: borrow_minutes).
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Mỗi sự kiện từ ESP32 có eid duy nhất; eid đã có trong bảng này là bản tin trùng.
CREATE TABLE IF NOT EXISTS processed_events (
    eid         TEXT PRIMARY KEY,
    topic       TEXT NOT NULL,
    payload     TEXT NOT NULL,
    received_at TEXT NOT NULL
);

-- Phiên đăng nhập web (T28). token là mã ngẫu nhiên trong cookie; expires là giây epoch.
CREATE TABLE IF NOT EXISTS sessions (
    token   TEXT PRIMARY KEY,
    role    TEXT NOT NULL,              -- 'student' hoặc 'manager'
    user_id INTEGER,                    -- trống với quản lý (đăng nhập bằng mật khẩu chung)
    expires REAL NOT NULL
);

-- Kết quả nhận diện ảnh (T30); ảnh nằm ở images/<eid>.jpg. T40 dùng bảng này để đo độ chính xác.
CREATE TABLE IF NOT EXISTS ai_results (
    eid         TEXT PRIMARY KEY,
    label       TEXT NOT NULL,
    confidence  REAL NOT NULL,
    capture_ms  INTEGER NOT NULL,
    infer_ms    INTEGER NOT NULL,
    created_at  TEXT NOT NULL
);
"""

# Dữ liệu mẫu. Khối lượng đo trên cân khay ngày 26/12/2026; dung sai dụng cụ 5 g.
SEED_TOOLS = [
    ("Kim cat", "tool", 1, 47.0, 5.0),
    ("Bo tua vit", "tool", 1, 240.0, 5.0),
    ("Mo let", "tool", 1, 143.0, 5.0),
    ("Nhip", "tool", 1, 15.0, 5.0),
    ("Pin AA", "battery", 6, 13.7, 2.0),
]


def iso(ts):
    """Đổi mốc thời gian (giây) sang chuỗi, so sánh được theo thứ tự chữ."""
    return datetime.fromtimestamp(ts).isoformat(timespec="seconds")


def now():
    return datetime.now().isoformat(timespec="seconds")


class Database:
    def __init__(self, path):
        # MQTT chạy ở luồng riêng nên cần check_same_thread=False và khóa
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self._migrate()
        if self.conn.execute("SELECT COUNT(*) FROM tools").fetchone()[0] == 0:
            self.conn.executemany(
                "INSERT INTO tools (name, kind, qty_total, qty_available, unit_mass_g, tolerance_g)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [(n, k, q, q, m, t) for n, k, q, m, t in SEED_TOOLS],
            )
            self.conn.commit()
        elif not self.conn.execute("SELECT 1 FROM tools WHERE name='Mo let'").fetchone():
            # CSDL tạo trước khi có mỏ lết: bổ sung dụng cụ này
            m = next(t for t in SEED_TOOLS if t[0] == "Mo let")
            self.conn.execute(
                "INSERT INTO tools (name, kind, qty_total, qty_available, unit_mass_g, tolerance_g)"
                " VALUES (?, ?, ?, ?, ?, ?)", (m[0], m[1], m[2], m[2], m[3], m[4]))
            self.conn.commit()

    def _migrate(self):
        # CSDL tạo trước T33 chưa có hai cột mới. Cảnh báo cũ đánh dấu đã gửi để khỏi nhắn lại một loạt.
        def has(table, col):
            return any(r["name"] == col for r in self.conn.execute(f"PRAGMA table_info({table})"))
        if not has("alerts", "sent"):
            self.conn.execute("ALTER TABLE alerts ADD COLUMN sent INTEGER NOT NULL DEFAULT 0")
            self.conn.execute("UPDATE alerts SET sent=1")
        if not has("transactions", "reminded_at"):
            self.conn.execute("ALTER TABLE transactions ADD COLUMN reminded_at TEXT")
        # nhóm bỏ kìm bấm cos (tên cũ: kìm tuốt dây). Giữ dòng để còn lịch sử giao dịch; qty_total = 0 là ngừng dùng.
        self.conn.execute("UPDATE tools SET qty_total=0, qty_available=0 WHERE name IN ('Kim bam cos', 'Kim tuot day')")
        # đổi pin 18650 sang AA và sửa khối lượng theo số đo thật. Chỉ đổi dòng còn giữ số cũ, không đè số đã chỉnh tay.
        for old, old_g, new in (("Kim cat", 112.0, "Kim cat"), ("Bo tua vit", 236.0, "Bo tua vit"),
                                ("Mo let", 190.0, "Mo let"), ("Nhip", 18.5, "Nhip"), ("Pin 18650", 46.0, "Pin AA")):
            mass = next(t[3] for t in SEED_TOOLS if t[0] == new)
            self.conn.execute("UPDATE tools SET name=?, unit_mass_g=? WHERE name=? AND unit_mass_g=?",
                              (new, mass, old, old_g))
        self.conn.commit()

    def save_event(self, eid, topic, payload):
        """Lưu sự kiện. Trả True nếu là sự kiện mới, False nếu eid đã có (bản tin trùng)."""
        with self.lock:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO processed_events (eid, topic, payload, received_at)"
                " VALUES (?, ?, ?, ?)",
                (eid, topic, payload, now()),
            )
            self.conn.commit()
            return cur.rowcount == 1

    def execute(self, sql, args=()):
        """Chạy INSERT/UPDATE, trả về id dòng vừa thêm."""
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur.lastrowid

    def query(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def close(self):
        self.conn.close()
