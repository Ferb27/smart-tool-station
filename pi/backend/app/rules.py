# Luật nghiệp vụ mượn dụng cụ và pin (T27). Luồng trả làm ở T31.
#
# Luồng mượn:
#   quẹt thẻ -> kiểm tra quyền -> mở phiên 60 s -> web chọn món (borrow) -> gửi lệnh mở hộp
#   -> chờ khối lượng hộp giảm đúng món -> khóa lại, ghi giao dịch.
#   Quá 30 s mà chưa đúng thì khóa lại và xét kết quả cuối (hủy hoặc bất thường).
import logging
import os
import threading
import time
import unicodedata

from .db import iso
from .notify import short_time

log = logging.getLogger("tram")

SESSION_SECONDS = 60      # phiên sau khi quẹt thẻ
ENROLL_SECONDS = 60       # chế độ đăng ký thẻ mới: chờ quẹt tối đa 60 s
UNLOCK_SECONDS = 30       # hộp mở tối đa 30 s
BORROW_HOURS = float(os.getenv("BORROW_HOURS", "2"))   # hạn trả khi quản lý chưa đặt trên web
MAX_CELLS = 4             # tối đa 4 cell pin mỗi người
LOW_STOCK = 2             # còn từ 2 cell trở xuống thì cảnh báo
NOISE_G = 6.0             # hộp đổi dưới mức này coi như không lấy gì (cân hộp trôi theo vị trí nắp; dưới nửa viên pin)
BOX_SLACK_G = 5.0         # dung sai thêm cho dụng cụ khi cân ở HỘP (không quá 1/10 khối lượng món); cân khay giữ nguyên
SETTLE_SECONDS = 10       # số cân hộp lệch thì chờ ngần này cho người dùng đóng nắp rồi mới kết luận
TRAY_MIN_G = 5.0          # khay nặng hơn mức này mới coi là có vật cần trả
BOX_NEG_G = 3.0           # cân hộp không thể âm thật; âm quá mức này là lệch điểm 0
BOX_NEG_SECONDS = 30      # âm liên tục ngần này lúc trạm rảnh thì tự đặt 0
CELL_TOL_G = 0.5          # dung sai thêm cho mỗi viên pin; phải nhỏ so với 13,7 g một viên AA

# nhãn của model AI (app/ai.py CLASSES) -> tên trong bảng tools. Đổi tên dụng cụ trong CSDL thì sửa ở đây.
LABEL_TO_TOOL = {"kim_cat": "Kim cat", "bo_tua_vit": "Bo tua vit", "mo_let": "Mo let",
                 "nhip": "Nhip", "pin_aa": "Pin AA"}


def ascii16(text):
    """LCD 1602 chỉ hiện ASCII, tối đa 16 ký tự."""
    t = unicodedata.normalize("NFD", str(text)).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in t if ord(c) < 128)[:16]


class Rules:
    def __init__(self, db, state, publish=lambda topic, payload: None,
                 on_update=lambda: None, clock=time.time, ai=None, spawn=None):
        self.db, self.state = db, state
        self.publish = publish          # publish(topic, dict hoặc chuỗi lệnh)
        self.on_update = on_update
        self.clock = clock
        self.lock = threading.RLock()
        self.session = None             # người vừa quẹt thẻ, đang chọn món
        self.job = None                 # lệnh mượn đang chờ lấy đồ (hộp đang mở)
        self.enroll = None              # đang chờ quẹt thẻ mới để gán cho một người dùng
        self.ota = None                 # app/ota.py, gắn ở main.py
        self.ai = ai                    # ai(eid) -> kết quả nhận diện (AiService.identify); None = chưa có AI
        self.spawn = spawn or (lambda fn: threading.Thread(target=fn, daemon=True).start())
        self.ai_optional = os.getenv("AI_OPTIONAL") == "1"   # CHỈ để thử phần cứng khi chưa có model
        self.ret = None                 # yêu cầu trả đang chờ AI kiểm tra
        self.box_negative_since = None
        self.button_alert_at = 0.0
        self.recheck = None             # lần mượn/trả vừa bị hủy hoặc bất thường: xét lại bằng số cân sau khi khóa
        self.tray_handled = False       # vật trên khay đã được xét, chờ lấy ra rồi mới xét lại
        self.boot = int(clock())
        self.count = 0
        self.state["borrow_minutes"] = self.borrow_seconds() // 60

    # ---------- thời hạn mượn ----------
    def borrow_seconds(self):
        rows = self.db.query("SELECT value FROM settings WHERE key='borrow_minutes'")
        return int(rows[0]["value"]) * 60 if rows else int(BORROW_HOURS * 3600)

    def set_borrow_minutes(self, minutes):
        """Áp cho các lượt mượn từ lúc này; hạn của lượt đang mượn giữ nguyên."""
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('borrow_minutes', ?)", (str(minutes),))
            self.state["borrow_minutes"] = minutes
            self.on_update()

    # ---------- khung Debug trên web ----------
    def reset_data(self):
        """Xóa lịch sử mượn - trả và cảnh báo, đặt kho về đầy. Giữ sinh viên, thẻ, cài đặt. Gọi khi trạm không bận."""
        for sql in ("DELETE FROM transactions", "DELETE FROM alerts",
                    "UPDATE tools SET qty_available=qty_total, faulty=0"):
            self.db.execute(sql)
        self.recheck = None
        self.tray_handled = False
        for key in ("borrow", "return", "last_result", "session"):
            self.state.pop(key, None)
        self.on_update()

    def test_output(self, action):
        """Bật/tắt từng đầu ra để thử phần cứng."""
        if action in ("unlock", "lock"):
            self.recheck = None          # mở hộp để thử: số cân đổi sau đó không phải mượn/trả
            self._box(action)
        else:
            self._kiosk(**{"lamp_on": {"lamp": True}, "lamp_off": {"lamp": False}, "beep": {"beep": 1}}[action])

    # ---------- gửi lệnh ----------
    def _cid(self):
        self.count += 1
        return f"C-{self.boot}-{self.count}"   # không trùng sau khi backend khởi động lại

    def _kiosk(self, lcd=None, beep=0, lamp=None, mode=None):
        cmd = {"cid": self._cid()}
        if mode:
            cmd["mode"] = mode
        if lamp is not None:
            cmd["lamp"] = 1 if lamp else 0
        if lcd:
            cmd["lcd"] = [ascii16(x) for x in lcd]
        if beep:
            cmd["beep"] = beep
        self.publish("lab/kioskA/cmd", cmd)

    def lamp(self, on):
        """Bật/tắt đèn khay (dịch vụ AI gọi từ luồng khác)."""
        with self.lock:
            self._kiosk(lamp=on)

    def _box(self, action):
        cid = self._cid()
        self.publish("lab/cabB/cmd", {"cid": cid, "action": action})
        return cid

    def alert(self, kind, message):
        log.warning("CANH BAO [%s] %s", kind, message)
        self.db.execute("INSERT INTO alerts (kind, message, created_at) VALUES (?, ?, ?)",
                        (kind, message, iso(self.clock())))

    def _tell(self, kind, user_id, text):
        """Tin mượn/trả xong cho quản lý: đi chung hàng chờ Telegram, web không liệt kê vào Cảnh báo."""
        u = self.db.query("SELECT name, mssv FROM users WHERE id=?", (user_id,))[0]
        self.alert(kind, f"{u['name']} ({u['mssv']}) {text}")

    def recover_pending(self):
        """Gọi một lần khi backend khởi động: giao dịch còn 'pending' nghĩa là backend tắt giữa lúc hộp đang mở,
        không biết người đó đã lấy gì. Đánh dấu anomaly và báo quản lý kiểm kho (không tự đoán)."""
        rows = self.db.query("SELECT t.id, g.name FROM transactions t JOIN tools g ON g.id = t.tool_id"
                             " WHERE t.status='pending'")
        for r in rows:
            self.db.execute("UPDATE transactions SET status='anomaly', note=? WHERE id=?",
                            ("he thong khoi dong lai khi dang lay do", r["id"]))
            self.alert("anomaly", f"Giao dich {r['id']} ({r['name']}) do dang khi he thong khoi dong lai, hay kiem tra kho")
        return len(rows)

    def busy(self):
        """Có người đang quẹt thẻ/mượn/trả (phiên, hộp mở, chờ AI): chưa nên tắt máy hay cập nhật firmware."""
        with self.lock:
            return bool(self.session or self.job or self.ret)

    # ---------- bản tin từ ESP32 ----------
    def on_event(self, key, data):
        with self.lock:
            if key == "card":
                return self._card(data)
            if key == "button":
                return self._button(data)
            if key == "box":
                return self._box_state(data)
            if key == "ack_box":
                return self._ack(data)
            if key == "tray":
                return self._tray(data)

    def _blocked_reason(self, user):
        overdue = self.db.query(
            "SELECT 1 FROM transactions WHERE user_id=? AND status='borrowed' AND due_at < ? LIMIT 1",
            (user["id"], iso(self.clock())))
        if overdue:
            return "Dang qua han"
        debt = self.db.query("SELECT COALESCE(SUM(debt_qty), 0) AS d FROM transactions WHERE user_id=?",
                             (user["id"],))[0]["d"]
        if debt > 0:
            return "Dang no pin"
        return None

    def _card(self, data):
        uid = str(data.get("uid", "")).upper()
        if self.enroll:
            return self._enroll_card(uid)
        rows = self.db.query("SELECT * FROM users WHERE card_uid=?", (uid,))
        if not rows:
            self._kiosk(["The chua dang ky", "Gap quan ly"], beep=2)
            return "unknown_card"
        user = rows[0]
        if not user["active"]:
            self._kiosk(["The bi khoa", "Gap quan ly"], beep=2)
            return "inactive"
        if self.job or self.ret:
            self._kiosk(["Hop dang mo", "Vui long cho"], beep=2)
            return "busy"
        if self.session and self.session["user_id"] != user["id"]:     # đồ đặt lên khay là của người quẹt trước
            self._kiosk(["Dang co nguoi", "Vui long cho"], beep=2)
            return "busy"
        # Người quá hạn hoặc đang nợ pin vẫn quẹt được để TRẢ đồ, chỉ bị chặn mượn thêm (xem borrow)
        reason = self._blocked_reason(user)
        self.session = {"user_id": user["id"], "name": user["name"], "fault": False, "blocked": reason,
                        "expires": self.clock() + SESSION_SECONDS}
        self.state["session"] = {"user_id": user["id"], "name": user["name"], "fault": False, "blocked": reason,
                                 "expires": iso(self.session["expires"])}
        self.tray_handled = False
        if reason:
            self._kiosk([reason, "Chi duoc tra do"], beep=2)
        else:
            self._kiosk([user["name"], "Chon mon qua web"], beep=1)
        self.on_update()
        self._maybe_return()     # vật đã nằm sẵn trên khay trước khi quẹt thẻ
        return "session"

    # ---------- đăng ký thẻ mới (quản lý bấm trên web, người dùng quẹt thẻ ở quầy) ----------
    def start_enroll(self, user_id):
        """Trả (ok, mã lỗi hoặc tên người dùng)."""
        with self.lock:
            rows = self.db.query("SELECT * FROM users WHERE id=? AND role='student'", (user_id,))
            if not rows:
                return False, "no_user"
            if self.job:
                return False, "busy"
            if self.state.get("status", {}).get("value") != "online":
                return False, "esp32_offline"
            user = rows[0]
            self.enroll = {"user_id": user_id, "expires": self.clock() + ENROLL_SECONDS}
            self.session = self.ret = None
            self.state.pop("session", None)
            self.state["enroll"] = {"user_id": user_id, "name": user["name"], "status": "waiting",
                                    "expires": iso(self.enroll["expires"])}
            self._kiosk(["Quet the moi", "tai quay"], mode="enroll")
            self.on_update()
            return True, user["name"]

    def cancel_enroll(self):
        with self.lock:
            if not self.enroll:
                return False
            self._end_enroll("cancelled")
            return True

    def _end_enroll(self, status):
        self.enroll = None
        self.state["enroll"]["status"] = status
        self._kiosk(["Huy dang ky the", ""])
        self.on_update()

    def _enroll_card(self, uid):
        owner = self.db.query("SELECT id FROM users WHERE card_uid=?", (uid,))
        user_id = self.enroll["user_id"]
        if owner and owner[0]["id"] != user_id:         # thẻ đã thuộc người khác, cho quẹt thẻ khác
            self.state["enroll"]["status"] = "duplicate"
            self._kiosk(["The da duoc dung", "Quet the khac"], beep=2)
            self.on_update()
            return "duplicate"
        self.db.execute("UPDATE users SET card_uid=? WHERE id=?", (uid, user_id))
        self._kiosk(["Dang ky xong", self.state["enroll"]["name"]], beep=1)
        self.enroll = None
        self.state["enroll"]["status"] = "done"
        self.on_update()
        return "enrolled"

    def _button(self, data):
        if data.get("btn") != "fault":
            return "ignored"
        if not self.session and self.job:
            self.job["fault"] = True         # bấm trong lúc hộp mở (đang mượn hoặc đang trả)
            self._kiosk(["Da ghi bao hong", ""], beep=1)
            return "fault_flag"
        if not self.session:
            # chưa quẹt thẻ nên không biết món nào: chỉ báo quản lý, không khóa món
            if self.clock() - self.button_alert_at >= 60:     # bấm liên tục không nhắn dồn
                self.button_alert_at = self.clock()
                self.alert("fault", "Nut bao hong duoc bam khi chua quet the, hay kiem tra dung cu")
            self._kiosk(["Da bao quan ly", "Chua ro mon nao"], beep=1)
            self.on_update()
            return "fault_unknown"
        # T31 (luồng trả) đọc cờ này để khóa món vừa trả
        self.session["fault"] = True
        self.state["session"]["fault"] = True
        self._kiosk(["Da ghi bao hong", "Dat mon len khay"], beep=1)
        self.on_update()
        return "fault_flag"

    def _box_state(self, data):
        job = self.job
        if data.get("stable") is not True or not isinstance(data.get("g"), (int, float)):
            return None
        if not job:
            return self._recheck(data)
        # mượn: hộp nhẹ đi; trả: hộp nặng lên
        job["last_delta"] = (data["g"] - job["baseline"]) if job.get("mode") == "return" else (job["baseline"] - data["g"])
        kind, n = self._judge(job, job["last_delta"])
        if job.get("mode") == "return" and job["tool"]["kind"] == "battery":
            # có thể đang bỏ từng viên: chỉ xong ngay khi đủ mọi viên đang giữ, thiếu thì chờ đóng tủ hoặc hết giờ
            if kind in ("exact", "other_qty") and n == job["held"]:
                return self._finish_return(job, "returned", qty=n)
            return self._remind(job, n)
        if kind == "exact":      # đúng món, đúng số lượng: xong ngay
            if job.get("mode") == "return":
                return self._finish_return(job, "returned", qty=n)
            return self._finish(job, "borrowed", qty=n)
        return self._remind(job, n)      # chưa khớp: chờ sinh viên chỉnh lại đến hết 30 s

    def _remind(self, job, n):
        """Pin, hộp còn mở: nhắc trên màn hình khi lấy/bỏ dư, hoặc lúc trả còn thiếu viên."""
        returning = job.get("mode") == "return"
        if job["tool"]["kind"] != "battery" or (returning and not n):      # chưa bỏ viên nào: giữ lời nhắc lúc mở
            return None
        target = job["held"] if returning else job["qty"]
        over = n if n > target else None
        missing = target - n if returning and n < target else None
        if (over, missing) == job.get("remind", (None, None)):
            return None
        job["remind"] = (over, missing)
        self.state["return" if returning else "borrow"].update(taken=over, missing=missing)
        if over:
            self._kiosk([f"{'Bo' if returning else 'Lay'} du: {n} pin",
                         f"Chi {'tra' if returning else 'muon'} {target} pin"], beep=3)
        elif missing:
            self._kiosk([f"Thieu {missing} pin", "Bo not vao hop"], beep=1)
        self.on_update()
        return None

    def _recheck(self, data):
        """Đóng tủ sớm, mất mạng, hoặc nắp còn mở (cân đọc dư) làm lần mượn/trả bị ghi sai. ESP32 gửi số cân sau khi
        khóa (hoặc khi nối lại): đã ghi hủy thì ghi theo số đó, đã ghi bất thường thì chỉ sửa khi số khớp đúng."""
        job = self.recheck
        if not job or data.get("lock") != "locked":
            return None
        returning = job.get("mode") == "return"
        delta = (data["g"] - job["baseline"]) if returning else (job["baseline"] - data["g"])
        kind, n = self._judge(job, delta)
        if job["was"] in ("borrowed", "returned"):
            return self._extra(job, kind, n)
        if job["was"] == "anomaly" and kind != "exact":
            return None                      # chờ tiếp: nắp chưa đóng hẳn, số còn trôi
        self.recheck = None
        if kind == "none":
            return None
        finish = self._finish_return if returning else self._finish
        if kind == "mismatch":
            return finish(job, "anomaly", note=f"hop doi {delta:.1f} g sau khi khoa")
        return finish(job, "returned" if returning else "borrowed", qty=n, note="xet lai sau khi khoa")

    def _extra(self, job, kind, n):
        """Pin: đủ số là chấm xong ngay, nhưng nắp còn mở nên vẫn lấy/bỏ thêm được. Theo dõi thêm một lúc."""
        if self.clock() >= job["until"]:
            self.recheck = None
            return None
        tool, done, returning = job["tool"], job["done"], job.get("mode") == "return"
        # chặn trên bằng số pin có thể có, kẻo cân bị đặt lại 0 lại thành "lấy thêm"
        limit = tool["qty_total"] if returning else tool["qty_available"]
        if kind not in ("exact", "other_qty") or not done < n <= limit:
            return None
        job["done"] = n
        expected = job["held"] if returning else job["qty"]
        if returning:
            back = min(n, expected) - done          # bỏ nốt viên còn thiếu sau khi đã chấm: trừ nợ
            if back > 0:
                self._give_back(job["user_id"], tool["id"], back, "bo them sau khi khoa")
                self._tell("return_ok", job["user_id"], f"trả thêm {back} {tool['name']}")
            if n > expected:
                self._tell("qty_differs", job["user_id"], f"trả {expected} {tool['name']} nhưng bỏ vào hộp {n}")
                self._kiosk([f"Bo du: {n} pin", "Da bao quan ly"], beep=3)
            else:
                self._kiosk([f"Thieu {expected - n} pin", "Da bao quan ly"] if n < expected else
                            ["Da tra xong", "Cam on"], beep=1)
            self.state["last_result"]["shortage"] = max(expected - n, 0)
        else:
            self.db.execute("UPDATE transactions SET qty=?, note='lay them sau khi khoa' WHERE id=?",
                            (n, job["tx_id"]))
            self.db.execute("UPDATE tools SET qty_available = MAX(0, qty_available - ?) WHERE id=?",
                            (n - done, tool["id"]))
            self._tell("qty_differs", job["user_id"], f"chọn {job['qty']} {tool['name']} nhưng lấy {n}, đã ghi {n}")
            self._kiosk([f"Lay {n}, chon {job['qty']}", "Da bao quan ly"], beep=3)
        self.state["last_result"].update(qty=n, expected=expected)
        self.on_update()
        return "extra"

    def _watch(self, job, status, qty):
        """Giữ lại lần vừa xong để số cân sau khi khóa còn sửa được (hủy, bất thường) hoặc phát hiện pin lấy thêm."""
        if status in ("cancelled", "anomaly"):
            return dict(job, was=status)
        if job["tool"]["kind"] == "battery":
            return dict(job, was=status, done=qty, until=self.clock() + UNLOCK_SECONDS)
        return None

    def _ack(self, data):
        job = self.job
        if job and not job.get("verdict_at") and data.get("cid") == job["cid"] and data.get("ok") is False:
            return self._timeout()   # ESP32 không mở được hoặc đã tự khóa
        return None

    # ---------- so khối lượng ----------
    def _judge(self, job, delta):
        """delta = khối lượng hộp giảm (g). Trả về (loại, số lượng):
        exact (đúng như đã chọn), other_qty (pin, khác số đã chọn), none (không lấy gì), mismatch."""
        tool = job["tool"]
        if abs(delta) <= NOISE_G:
            return "none", 0
        if tool["kind"] == "battery":
            n = round(delta / tool["unit_mass_g"])
            if n >= 1 and abs(delta - n * tool["unit_mass_g"]) <= tool["tolerance_g"] + CELL_TOL_G * n:
                return ("exact" if n == job["qty"] else "other_qty"), n
            return "mismatch", 0
        if abs(delta - tool["unit_mass_g"]) <= tool["tolerance_g"] + min(BOX_SLACK_G, tool["unit_mass_g"] / 10):
            return "exact", 1
        return "mismatch", 0

    # ---------- trả đồ: khay ổn định -> AI + cân -> mở hộp -> chờ khối lượng hộp tăng ----------
    def _tray(self, data):
        m = data.get("m")
        if not isinstance(m, (int, float)):
            return None
        if m <= TRAY_MIN_G:
            self.tray_handled = False        # khay trống: lần đặt sau được xét lại
            return None
        return self._maybe_return()

    def _outstanding(self, user_id, tool_id=None):
        """Các dòng giao dịch mà người này còn phải trả (đang giữ, hoặc đã ghi nợ pin), cũ trước."""
        sql = ("SELECT t.*, g.name AS tool_name, g.kind, g.unit_mass_g, g.tolerance_g,"
               " CASE WHEN t.status='borrowed' THEN t.qty - t.qty_returned ELSE t.debt_qty END AS remaining"
               " FROM transactions t JOIN tools g ON g.id = t.tool_id WHERE t.user_id=?"
               " AND ((t.status='borrowed' AND t.qty > t.qty_returned) OR (t.status='returned' AND t.debt_qty > 0))")
        args = [user_id]
        if tool_id is not None:
            sql += " AND t.tool_id=?"
            args.append(tool_id)
        return self.db.query(sql + " ORDER BY t.id", args)

    @staticmethod
    def _count_for_mass(tool, m):
        """Khối lượng m (g) trên khay ứng với bao nhiêu cái của tool? None nếu không khớp dung sai."""
        if tool["kind"] == "battery":
            n = round(m / tool["unit_mass_g"])
            if n >= 1 and abs(m - n * tool["unit_mass_g"]) <= tool["tolerance_g"] + CELL_TOL_G * n:
                return n
            return None
        return 1 if abs(m - tool["unit_mass_g"]) <= tool["tolerance_g"] else None

    def _reject(self, lcd, why=None):
        self.ret = None
        self._kiosk(lcd, beep=2)
        if why:
            log.info("Tu choi tra: %s", why)
        self.on_update()
        return "rejected"

    def _maybe_return(self):
        tray = self.state.get("tray")
        if not self.session or self.job or self.ret or self.tray_handled or not tray:
            return None
        if tray.get("stable") is not True or not isinstance(tray.get("m"), (int, float)) or tray["m"] <= TRAY_MIN_G:
            return None
        self.tray_handled = True
        if not self._outstanding(self.session["user_id"]):
            self._kiosk(["Khong co do", "can tra"], beep=2)
            return "nothing_to_return"
        self.ret = {"user_id": self.session["user_id"], "m": tray["m"],
                    "eid": tray.get("eid") or f"R-{int(self.clock() * 1000)}"}
        self._kiosk(["Dang kiem tra", "Cho vai giay"])
        ret = self.ret
        self.spawn(lambda: self._check(ret))     # chụp ảnh và suy luận mất vài giây, không giữ khóa
        return "checking"

    def _check(self, ret):
        """Chạy ở luồng riêng: gọi AI rồi quyết định."""
        res, err = None, None
        if self.ai is None:
            err = "no_ai"
        else:
            try:
                res = self.ai(ret["eid"])
            except Exception as e:
                err = getattr(e, "code", "ai_error")
                log.warning("AI loi khi tra: %s", e)
        with self.lock:
            self._decide(ret, res, err)

    def _decide(self, ret, res, err):
        if self.ret is not ret or not self.session or self.session["user_id"] != ret["user_id"]:
            return None                           # phiên đã hết hoặc đã đổi người
        user_id, m = ret["user_id"], ret["m"]
        label_tool = None
        if err:
            if not self.ai_optional:
                self.alert("ai_unavailable", f"Khong nhan dien duoc luc tra ({err})")
                return self._reject(["Chua nhan dien", "Bao quan ly"], err)
            self.alert("no_ai", f"Tra do chi dua vao khoi luong ({err})")
        else:
            if not res["accepted"]:
                return self._reject(["Khong chac chan", "Dat lai do"], "do tin cay thap")
            label_tool = LABEL_TO_TOOL.get(res["label"])
            if label_tool is None:
                return self._reject(["Vat la tren khay", "Lay ra, thu lai"], res["label"])
        rows = self._outstanding(user_id)
        if label_tool:
            rows = [r for r in rows if r["tool_name"] == label_tool]
            if not rows:
                return self._reject(["Ban khong muon", label_tool], "khong giu mon nay")
        # chọn món có khối lượng khớp khay (khi có AI thì chỉ còn một món)
        for r in rows:
            n = self._count_for_mass(r, m)
            if n is None:
                continue
            held = sum(x["remaining"] for x in rows if x["tool_id"] == r["tool_id"])
            if n > held:
                self._tell("qty_differs", user_id,
                           f"đặt {n} {r['tool_name']} lên khay nhưng chỉ đang giữ {held}")
                return self._reject(["Nhieu hon da giu", "Bot pin ra"], f"{n} > {held}")
            return self._open_for_return(r["tool_id"], n)
        return self._reject(["Khoi luong lech", "Kiem tra do"], f"{m:.1f} g khong khop")

    def _open_for_return(self, tool_id, n):
        box = self.state.get("box", {})
        if self.state.get("status", {}).get("value") != "online" or box.get("lock") != "locked" \
                or box.get("stable") is not True or "g" not in box:
            return self._reject(["Hop chua xong", "Thu lai sau"], "hop chua san sang")
        tool = self.db.query("SELECT * FROM tools WHERE id=?", (tool_id,))[0]
        started = self.clock()
        held = sum(r["remaining"] for r in self._outstanding(self.session["user_id"], tool_id))
        self.job = {"mode": "return", "user_id": self.session["user_id"], "tool": tool, "qty": n, "held": held,
                    "baseline": box["g"], "started": started, "last_delta": None, "remind": (None, held - n or None),
                    "fault": self.session["fault"], "cid": self._box("unlock")}
        self.ret = self.recheck = None
        self.session = None
        self.state.pop("session", None)
        self.state["return"] = {"user_id": self.job["user_id"], "tool": tool["name"], "qty": n, "held": held,
                                "missing": held - n or None, "deadline": iso(started + UNLOCK_SECONDS)}
        if held > n:
            self._kiosk([f"Thieu {held - n} pin", "Bo not trong 30s"], beep=2)
        else:
            self._kiosk(["Mo hop, cat do", "trong 30s"])
        self.on_update()
        return "opened"

    def _timeout_return(self, job):
        delta = job["last_delta"]
        if delta is None:
            return self._finish_return(job, "cancelled")
        kind, n = self._judge(job, delta)
        if kind == "none":
            return self._finish_return(job, "cancelled")
        if kind == "exact":
            return self._finish_return(job, "returned", qty=n)
        held = sum(r["remaining"] for r in self._outstanding(job["user_id"], job["tool"]["id"]))
        if kind == "other_qty" and n <= held:
            return self._finish_return(job, "returned", qty=n, note="so luong khac khay")
        if kind == "other_qty":
            job["over_held"] = (n, held)
            return self._finish_return(job, "anomaly", note=f"bo vao {n} pin, chi dang giu {held}")
        return self._finish_return(job, "anomaly", note=f"tang {delta:.1f} g")

    def _finish_return(self, job, status, qty=0, note=None):
        tool, now = job["tool"], self.clock()
        self._box("lock")
        shortage = 0
        if status == "returned":
            self._give_back(job["user_id"], tool["id"], qty, note)
            # trả thiếu: phần còn giữ của giao dịch đang mượn chuyển thành nợ
            for r in self._outstanding(job["user_id"], tool["id"]):
                if r["status"] == "borrowed":
                    shortage += r["remaining"]
                    self.db.execute("UPDATE transactions SET status='returned', debt_qty=?, returned_at=? WHERE id=?",
                                    (r["remaining"], iso(now), r["id"]))
            if shortage:
                self._tell("debt", job["user_id"], f"trả thiếu {shortage} {tool['name']}, đã ghi nợ")
            if job["fault"] and tool["kind"] == "tool":
                self.db.execute("UPDATE tools SET faulty=1 WHERE id=?", (tool["id"],))
                self.alert("fault", f"{tool['name']} duoc bao hong luc tra, cho kiem tra")
            self._tell("return_ok", job["user_id"], f"trả {qty} {tool['name']}")
            self._kiosk([f"Thieu {shortage} pin", "Da bao quan ly"] if shortage else ["Da tra xong", "Cam on"],
                        beep=3 if shortage else 1)
        elif status == "anomaly":
            self.alert("anomaly", f"Khoi luong hop lech khi tra {tool['name']}: {note}")
            over = job.pop("over_held", None)
            self._kiosk([f"Bo {over[0]}, giu {over[1]}", "Da bao quan ly"] if over
                        else ["Chua khop can", "Dong nap hop"], beep=3)     # nắp mở làm cân lệch: đóng nắp thì xét lại
        else:
            self._kiosk(["Da huy tra", "Khong nhan do"])
        self.job = None
        self.recheck = self._watch(job, status, qty)
        self.state.pop("return", None)
        self.state["last_result"] = {"kind": "return", "status": status, "qty": qty, "tool": tool["name"],
                                     "expected": job["held"], "shortage": shortage, "time": iso(now)}
        self.on_update()
        return status

    def _give_back(self, user_id, tool_id, qty, note):
        """qty cái đã về hộp: trừ vào dòng đang mượn hoặc dòng còn nợ (cũ trước) và cộng lại kho."""
        now, left = self.clock(), qty
        for r in self._outstanding(user_id, tool_id):
            a = min(left, r["remaining"])
            left -= a
            if a <= 0:
                continue
            if r["status"] == "borrowed":
                done = r["qty_returned"] + a >= r["qty"]
                self.db.execute("UPDATE transactions SET qty_returned=qty_returned+?, status=?, returned_at=?,"
                                " note=COALESCE(?, note) WHERE id=?",
                                (a, "returned" if done else "borrowed", iso(now) if done else None, note, r["id"]))
            else:                              # trả bù phần đã ghi nợ
                self.db.execute("UPDATE transactions SET qty_returned=qty_returned+?, debt_qty=debt_qty-? WHERE id=?",
                                (a, a, r["id"]))
        self.db.execute("UPDATE tools SET qty_available = MIN(qty_total, qty_available + ?) WHERE id=?",
                        (qty, tool_id))

    # ---------- chọn món ----------
    def borrow(self, tool_id, qty=1, user_id=None, minutes=None):
        """Web gọi sau khi quẹt thẻ. user_id là người đang đăng nhập web, phải đúng người đã quẹt thẻ.
        minutes là thời gian người mượn chọn, tối đa bằng mức quản lý đặt; không chọn thì lấy mức đó.
        Trả (ok, mã_lỗi hoặc thông tin)."""
        with self.lock:
            if self.job or self.ret:
                return False, "busy"
            if not self.session:
                return False, "no_session"
            if user_id is not None and user_id != self.session["user_id"]:
                return False, "not_your_session"
            if self.session.get("blocked"):
                return False, "blocked"
            if self.state.get("status", {}).get("value") != "online":
                return False, "esp32_offline"
            box = self.state.get("box", {})
            if box.get("lock") != "locked" or box.get("stable") is not True or "g" not in box:
                return False, "box_not_ready"
            rows = self.db.query("SELECT * FROM tools WHERE id=? AND qty_total > 0", (tool_id,))
            if not rows:
                return False, "no_tool"
            tool = rows[0]
            if tool["faulty"]:
                return False, "tool_faulty"
            if tool["kind"] == "tool":
                if qty != 1:
                    return False, "bad_qty"
            else:
                held = self.db.query(
                    "SELECT COALESCE(SUM(qty - qty_returned), 0) AS n FROM transactions"
                    " WHERE user_id=? AND tool_id=? AND status='borrowed'",
                    (self.session["user_id"], tool_id))[0]["n"]
                if qty < 1 or qty + held > MAX_CELLS:
                    return False, "over_limit"
            if qty > tool["qty_available"]:
                return False, "out_of_stock"
            seconds = self.borrow_seconds()
            if minutes is not None:
                if not 60 <= minutes * 60 <= seconds:
                    return False, "bad_duration"
                seconds = minutes * 60

            tx_id = self.db.execute(
                "INSERT INTO transactions (user_id, tool_id, qty, status) VALUES (?, ?, ?, 'pending')",
                (self.session["user_id"], tool_id, qty))
            started = self.clock()
            self.job = {"tx_id": tx_id, "user_id": self.session["user_id"], "tool": tool, "qty": qty, "seconds": seconds,
                        "baseline": box["g"], "started": started, "last_delta": None,
                        "fault": self.session["fault"], "cid": self._box("unlock")}
            self.recheck = None
            self.session = None
            self.state.pop("session", None)
            self.state["borrow"] = {"user_id": self.job["user_id"], "tool": tool["name"], "qty": qty,
                                    "deadline": iso(started + UNLOCK_SECONDS)}
            self._kiosk(["Lay do trong 30s", tool["name"]])
            self.on_update()
            return True, tx_id

    def close_box(self, user_id):
        """Nút "Đóng tủ" trên web: kết thúc ngay, xét theo số cân ổn định cuối cùng như khi hết 30 s."""
        with self.lock:
            if not self.job:
                return False, "no_job"
            if user_id != self.job["user_id"]:
                return False, "not_your_session"
            if self.job.get("verdict_at"):
                return True, "checking"
            return True, self._timeout()

    # ---------- quản lý ghi đã trả bằng tay ----------
    def manual_return(self, tx_id):
        """Pi khởi động lại giữa lúc trả: đồ đã vào hộp mà giao dịch còn mở. Trả (ok, mã lỗi hoặc số lượng)."""
        with self.lock:
            if self.job or self.ret:
                return False, "busy"
            row = self.db.query("SELECT user_id, tool_id FROM transactions WHERE id=?", (tx_id,))
            left = self._outstanding(row[0]["user_id"], row[0]["tool_id"]) if row else []
            n = next((r["remaining"] for r in left if r["id"] == tx_id), 0)
            if not n:
                return False, "not_outstanding"
            # shortcut: ghi trả đủ phần còn lại; muốn ghi trả một phần pin thì thêm tham số số lượng
            self.db.execute("UPDATE transactions SET qty_returned=qty_returned+?, debt_qty=0, status='returned',"
                            " returned_at=COALESCE(returned_at, ?), note='quan ly ghi da tra' WHERE id=?",
                            (n, iso(self.clock()), tx_id))
            self.db.execute("UPDATE tools SET qty_available = MIN(qty_total, qty_available + ?) WHERE id=?",
                            (n, row[0]["tool_id"]))
            self.recheck = None          # quản lý đã quyết, không tự sửa nữa
            self.on_update()
            return True, n

    # ---------- quản lý xử lý giao dịch mượn bị ghi anomaly ----------
    def resolve_anomaly(self, tx_id, status):
        """Quản lý kiểm hộp rồi chọn status 'borrowed' (đã mượn) hoặc 'cancelled' (hủy). Trả (ok, mã lỗi hoặc status)."""
        with self.lock:
            if self.job or self.ret:
                return False, "busy"
            row = self.db.query("SELECT tool_id, qty FROM transactions WHERE id=? AND status='anomaly'", (tx_id,))
            if not row:
                return False, "not_anomaly"
            if status == "borrowed":
                # shortcut: ghi đúng số đã chọn, hạn theo mức tối đa (không nhớ thời gian người mượn chọn);
                # cần đúng hơn thì thêm cột vào transactions
                now = self.clock()
                self.db.execute("UPDATE transactions SET status='borrowed', borrowed_at=?, due_at=?,"
                                " note='quan ly ghi da muon' WHERE id=?",
                                (iso(now), iso(now + self.borrow_seconds()), tx_id))
                self.db.execute("UPDATE tools SET qty_available = MAX(0, qty_available - ?) WHERE id=?",
                                (row[0]["qty"], row[0]["tool_id"]))
            else:
                self.db.execute("UPDATE transactions SET status='cancelled', note='quan ly huy' WHERE id=?", (tx_id,))
            self.recheck = None              # quản lý đã quyết, không tự sửa nữa
            self.on_update()
            return True, status

    # ---------- kết thúc ----------
    def _finish(self, job, status, qty=0, note=None):
        tool, now = job["tool"], self.clock()
        self._box("lock")
        if status == "borrowed":
            due = iso(now + job["seconds"])
            self.db.execute(
                "UPDATE transactions SET status='borrowed', qty=?, note=?, borrowed_at=?, due_at=? WHERE id=?",
                (qty, note, iso(now), due, job["tx_id"]))
            self.db.execute("UPDATE tools SET qty_available = qty_available - ? WHERE id=?", (qty, tool["id"]))
            left = tool["qty_available"] - qty
            self._tell("borrow_ok", job["user_id"], f"mượn {qty} {tool['name']}, hạn {short_time(due)}")
            if qty != job["qty"]:
                self._tell("qty_differs", job["user_id"],
                           f"chọn {job['qty']} {tool['name']} nhưng lấy {qty}, đã ghi {qty}")
                self._kiosk([f"Lay {qty}, chon {job['qty']}", "Da bao quan ly"], beep=3)
            else:
                self._kiosk(["Da muon xong", "Han " + due[11:16]], beep=1)
            if tool["kind"] == "battery" and left <= LOW_STOCK:
                self.alert("low_stock", f"Pin AA sap het, con {left} cell")
        elif status == "anomaly":
            self.db.execute("UPDATE transactions SET status='anomaly', note=? WHERE id=?",
                            (note, job["tx_id"]))
            self.alert("anomaly", f"Khoi luong hop lech khi muon {tool['name']}: {note}")
            self._kiosk(["Chua khop can", "Dong nap hop"], beep=3)     # nắp mở làm cân lệch: đóng nắp thì xét lại
        else:
            self.db.execute("UPDATE transactions SET status='cancelled' WHERE id=?", (job["tx_id"],))
            self._kiosk(["Da huy", "Khong lay do"])
        if job["fault"]:        # kể cả khi không lấy: thấy hỏng nên để lại (pin thì set_fault bỏ qua)
            self.set_fault(tool["id"], True)
        self.job = None
        self.recheck = self._watch(job, status, qty)
        self.state.pop("borrow", None)
        self.state["last_result"] = {"tx_id": job["tx_id"], "status": status, "qty": qty,
                                     "expected": job["qty"], "time": iso(now)}
        self.on_update()
        return status

    def _timeout(self):
        """Hết 30 s (hoặc ESP32 báo không mở được): xét khối lượng ổn định cuối cùng."""
        job = self.job
        delta = job["last_delta"]
        if not job.get("verdict_at") and delta is not None and self._judge(job, delta)[0] == "mismatch":
            # nắp còn mở làm cân lệch: khóa, nhắc đóng nắp, chờ số mới rồi mới kết luận
            job["verdict_at"] = self.clock() + SETTLE_SECONDS
            self._box("lock")
            self._kiosk(["Dong nap hop", "Dang kiem tra"], beep=1)
            self.state[job.get("mode") or "borrow"]["checking"] = True
            self.on_update()
            return "checking"
        if job.get("mode") == "return":
            return self._timeout_return(job)
        delta = job["last_delta"]
        if delta is None:
            return self._finish(job, "cancelled")
        kind, n = self._judge(job, delta)
        if kind == "none":
            return self._finish(job, "cancelled")
        if kind in ("exact", "other_qty"):
            note = None if kind == "exact" else "so luong khac du kien"
            return self._finish(job, "borrowed", qty=n, note=note)
        return self._finish(job, "anomaly", note=f"giam {delta:.1f} g")

    def tick(self):
        """Gọi mỗi giây: hết phiên chọn món, hết 30 s mở hộp."""
        with self.lock:
            now = self.clock()
            if self.session and now >= self.session["expires"]:
                self.session = None
                self.ret = None            # phiên hết thì bỏ kết quả AI nếu còn đang chờ
                self.state.pop("session", None)
                self.on_update()
            if self.job and now >= self.job.get("verdict_at", self.job["started"] + UNLOCK_SECONDS):
                self._timeout()
            if self.enroll and now >= self.enroll["expires"]:
                self._end_enroll("timeout")
            self._auto_zero_box(now)

    def _auto_zero_box(self, now):
        """Hộp đã khóa, không ai dùng trạm mà cân vẫn âm: gửi "cal zero box" như nút của quản lý."""
        # shortcut: chỉ sửa được lệch âm; lệch dương không phân biệt được với đồ còn trong hộp
        box = self.state.get("box", {})
        if (self.busy() or self.enroll or self.state.get("status", {}).get("value") != "online"
                or box.get("lock") != "locked" or box.get("stable") is not True or box.get("g", 0) > -BOX_NEG_G):
            self.box_negative_since = None
        elif self.box_negative_since is None:
            self.box_negative_since = now
        elif now - self.box_negative_since >= BOX_NEG_SECONDS:
            self.box_negative_since = None
            self.recheck = None          # số cân sắp nhảy vì đổi điểm 0, không được hiểu là lấy/trả đồ
            log.info("Can hop am %.1f g, tu dat 0", box["g"])
            self.publish("lab/kioskA/cmd", "cal zero box")

    # ---------- báo hỏng theo món (từ web) ----------
    def set_fault(self, tool_id, faulty):
        with self.lock:
            rows = self.db.query("SELECT * FROM tools WHERE id=?", (tool_id,))
            if not rows or rows[0]["kind"] != "tool":
                return False
            self.db.execute("UPDATE tools SET faulty=? WHERE id=?", (1 if faulty else 0, tool_id))
            if faulty and not rows[0]["faulty"]:
                self.alert("fault", f"{rows[0]['name']} duoc bao hong, cho kiem tra")
            self.on_update()
            return True
