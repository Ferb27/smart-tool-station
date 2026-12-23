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

log = logging.getLogger("tram")

SESSION_SECONDS = 60      # phiên sau khi quẹt thẻ
ENROLL_SECONDS = 60       # chế độ đăng ký thẻ mới: chờ quẹt tối đa 60 s
UNLOCK_SECONDS = 30       # hộp mở tối đa 30 s
BORROW_HOURS = float(os.getenv("BORROW_HOURS", "2"))   # hạn trả mặc định
MAX_CELLS = 4             # tối đa 4 cell pin mỗi người
LOW_STOCK = 2             # còn từ 2 cell trở xuống thì cảnh báo
NOISE_G = 2.0             # khối lượng đổi dưới mức này coi như không lấy gì
TRAY_MIN_G = 5.0          # khay nặng hơn mức này mới coi là có vật cần trả

# nhãn của model AI (app/ai.py CLASSES) -> tên trong bảng tools. Đổi tên dụng cụ trong CSDL thì sửa ở đây.
LABEL_TO_TOOL = {"kim_cat": "Kim cat", "kim_bam_cos": "Kim bam cos", "bo_tua_vit": "Bo tua vit",
                 "mo_let": "Mo let", "nhip": "Nhip", "pin_18650": "Pin 18650"}


def ascii16(text):
    """LCD 1602 chỉ hiện ASCII, tối đa 16 ký tự."""
    t = unicodedata.normalize("NFD", str(text)).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in t if ord(c) < 128)[:16]


class Rules:
    def __init__(self, db, state, publish=lambda topic, payload: None,
                 on_update=lambda: None, clock=time.time, ai=None, spawn=None):
        self.db, self.state = db, state
        self.publish = publish          # publish(topic, dict)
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
        self.tray_handled = False       # vật trên khay đã được xét, chờ lấy ra rồi mới xét lại
        self.boot = int(clock())
        self.count = 0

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
            self.session = None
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
        if not self.session and self.job and self.job.get("mode") == "return":
            self.job["fault"] = True         # bấm nút sau khi khay được chấp nhận, trong lúc hộp mở
            self._kiosk(["Da ghi bao hong", ""], beep=1)
            return "fault_flag"
        if not self.session:
            return "ignored"
        # T31 (luồng trả) đọc cờ này để khóa món vừa trả
        self.session["fault"] = True
        self.state["session"]["fault"] = True
        self._kiosk(["Da ghi bao hong", "Dat mon len khay"], beep=1)
        self.on_update()
        return "fault_flag"

    def _box_state(self, data):
        job = self.job
        if not job or data.get("stable") is not True or not isinstance(data.get("g"), (int, float)):
            return None
        # mượn: hộp nhẹ đi; trả: hộp nặng lên
        job["last_delta"] = (data["g"] - job["baseline"]) if job.get("mode") == "return" else (job["baseline"] - data["g"])
        kind, n = self._judge(job, job["last_delta"])
        if kind == "exact":      # đúng món, đúng số lượng: xong ngay
            if job.get("mode") == "return":
                return self._finish_return(job, "returned", qty=n)
            return self._finish(job, "borrowed", qty=n)
        return None              # chưa khớp: chờ sinh viên chỉnh lại đến hết 30 s

    def _ack(self, data):
        job = self.job
        if job and data.get("cid") == job["cid"] and data.get("ok") is False:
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
            if n >= 1 and abs(delta - n * tool["unit_mass_g"]) <= tool["tolerance_g"] + 1.5 * n:
                return ("exact" if n == job["qty"] else "other_qty"), n
            return "mismatch", 0
        if abs(delta - tool["unit_mass_g"]) <= tool["tolerance_g"]:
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
            if n >= 1 and abs(m - n * tool["unit_mass_g"]) <= tool["tolerance_g"] + 1.5 * n:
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
        self.job = {"mode": "return", "user_id": self.session["user_id"], "tool": tool, "qty": n,
                    "baseline": box["g"], "started": started, "last_delta": None,
                    "fault": self.session["fault"], "cid": self._box("unlock")}
        self.ret = None
        self.session = None
        self.state.pop("session", None)
        self.state["return"] = {"user_id": self.job["user_id"], "tool": tool["name"], "qty": n,
                                "deadline": iso(started + UNLOCK_SECONDS)}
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
        return self._finish_return(job, "anomaly", note=f"tang {delta:.1f} g")

    def _finish_return(self, job, status, qty=0, note=None):
        tool, now = job["tool"], self.clock()
        self._box("lock")
        shortage = 0
        if status == "returned":
            left = qty
            for r in self._outstanding(job["user_id"], tool["id"]):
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
            # trả thiếu: phần còn giữ của giao dịch đang mượn chuyển thành nợ
            for r in self._outstanding(job["user_id"], tool["id"]):
                if r["status"] == "borrowed":
                    shortage += r["remaining"]
                    self.db.execute("UPDATE transactions SET status='returned', debt_qty=?, returned_at=? WHERE id=?",
                                    (r["remaining"], iso(now), r["id"]))
            self.db.execute("UPDATE tools SET qty_available = MIN(qty_total, qty_available + ?) WHERE id=?",
                            (qty, tool["id"]))
            if shortage:
                self.alert("debt", f"Tra thieu {shortage} {tool['name']}, da ghi no")
            if job["fault"] and tool["kind"] == "tool":
                self.db.execute("UPDATE tools SET faulty=1 WHERE id=?", (tool["id"],))
                self.alert("fault", f"{tool['name']} duoc bao hong luc tra, cho kiem tra")
            self._kiosk(["Con thieu pin", "Da bao quan ly"] if shortage else ["Da tra xong", "Cam on"],
                        beep=3 if shortage else 1)
        elif status == "anomaly":
            self.alert("anomaly", f"Khoi luong hop lech khi tra {tool['name']}: {note}")
            self._kiosk(["Khoi luong lech", "Da bao quan ly"], beep=3)
        else:
            self._kiosk(["Da huy tra", "Khong nhan do"])
        self.job = None
        self.state.pop("return", None)
        self.state["last_result"] = {"kind": "return", "status": status, "qty": qty, "tool": tool["name"],
                                     "shortage": shortage, "time": iso(now)}
        self.on_update()
        return status

    # ---------- chọn món ----------
    def borrow(self, tool_id, qty=1, user_id=None):
        """Web gọi sau khi quẹt thẻ. user_id là người đang đăng nhập web, phải đúng người đã quẹt thẻ.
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
            rows = self.db.query("SELECT * FROM tools WHERE id=?", (tool_id,))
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

            tx_id = self.db.execute(
                "INSERT INTO transactions (user_id, tool_id, qty, status) VALUES (?, ?, ?, 'pending')",
                (self.session["user_id"], tool_id, qty))
            started = self.clock()
            self.job = {"tx_id": tx_id, "user_id": self.session["user_id"], "tool": tool, "qty": qty,
                        "baseline": box["g"], "started": started, "last_delta": None,
                        "cid": self._box("unlock")}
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
            return True, self._timeout()

    # ---------- kết thúc ----------
    def _finish(self, job, status, qty=0, note=None):
        tool, now = job["tool"], self.clock()
        self._box("lock")
        if status == "borrowed":
            self.db.execute(
                "UPDATE transactions SET status='borrowed', qty=?, note=?, borrowed_at=?, due_at=? WHERE id=?",
                (qty, note, iso(now), iso(now + BORROW_HOURS * 3600), job["tx_id"]))
            self.db.execute("UPDATE tools SET qty_available = qty_available - ? WHERE id=?", (qty, tool["id"]))
            left = tool["qty_available"] - qty
            self._kiosk(["Da muon xong", "Han " + iso(now + BORROW_HOURS * 3600)[11:16]], beep=1)
            if note:
                self.alert("qty_differs", f"{tool['name']}: chon {job['qty']}, lay {qty} ({note})")
            if tool["kind"] == "battery" and left <= LOW_STOCK:
                self.alert("low_stock", f"Pin 18650 sap het, con {left} cell")
        elif status == "anomaly":
            self.db.execute("UPDATE transactions SET status='anomaly', note=? WHERE id=?",
                            (note, job["tx_id"]))
            self.alert("anomaly", f"Khoi luong hop lech khi muon {tool['name']}: {note}")
            self._kiosk(["Khoi luong lech", "Da bao quan ly"], beep=3)
        else:
            self.db.execute("UPDATE transactions SET status='cancelled' WHERE id=?", (job["tx_id"],))
            self._kiosk(["Da huy", "Khong lay do"])
        self.job = None
        self.state.pop("borrow", None)
        self.state["last_result"] = {"tx_id": job["tx_id"], "status": status, "qty": qty,
                                     "time": iso(now)}
        self.on_update()
        return status

    def _timeout(self):
        """Hết 30 s (hoặc ESP32 báo không mở được): xét khối lượng ổn định cuối cùng."""
        job = self.job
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
            if self.job and now - self.job["started"] >= UNLOCK_SECONDS:
                self._timeout()
            if self.enroll and now >= self.enroll["expires"]:
                self._end_enroll("timeout")

    # ---------- báo hỏng theo món (từ web) ----------
    def set_fault(self, tool_id, faulty):
        with self.lock:
            rows = self.db.query("SELECT * FROM tools WHERE id=?", (tool_id,))
            if not rows or rows[0]["kind"] != "tool":
                return False
            self.db.execute("UPDATE tools SET faulty=? WHERE id=?", (1 if faulty else 0, tool_id))
            if faulty:
                self.alert("fault", f"{rows[0]['name']} duoc bao hong, cho kiem tra")
            self.on_update()
            return True
