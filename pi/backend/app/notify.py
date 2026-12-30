# Đẩy cảnh báo ra Telegram / Email (T33) và nhắc quá hạn.
# Cảnh báo nằm trong bảng alerts (sent = 0 là chưa gửi). Kênh nào chưa cài biến môi trường thì bỏ qua;
# chưa có kênh nào thì không động đến bảng, cài sau vẫn gửi được (chỉ gửi cảnh báo trong 24 giờ gần nhất).
# Mất Internet (usb0 rớt) thì cảnh báo ở lại sent = 0 và được thử lại ở vòng sau.
import json
import logging
import os
import smtplib
import time
import urllib.request
from datetime import datetime
from email.message import EmailMessage

from .db import iso

log = logging.getLogger("notify")

SKIP_KINDS = ("no_ai",)         # chỉ ghi để xem trên web, không đáng nhắn tin
MAX_AGE = 24 * 3600             # cảnh báo cũ hơn thì bỏ, tránh nhắn lại một loạt sau khi cài kênh
REMIND_EVERY = 24 * 3600        # nhắc quá hạn tối đa 1 lần/ngày cho mỗi giao dịch
TITLES = {"overdue": "Quá hạn trả", "debt": "Trả thiếu", "fault": "Báo hỏng", "low_stock": "Pin sắp hết",
          "qty_differs": "Sai số lượng", "anomaly": "Bất thường", "ai_unavailable": "Không nhận diện được",
          "backup_failed": "Sao lưu thất bại", "ota_ok": "Cập nhật firmware xong", "ota_failed": "Cập nhật firmware lỗi",
          "web_address": "Địa chỉ web của trạm", "borrow_ok": "Mượn đồ", "return_ok": "Trả đồ"}


def short_time(text):
    """'2026-12-27T14:05:09' -> '14:05 ngày 27/12'."""
    return datetime.fromisoformat(text).strftime("%H:%M ngày %d/%m")


def telegram_sender(token, chat_id):
    def send(subject, text):
        body = json.dumps({"chat_id": chat_id, "text": f"{subject}\n{text}"}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=body,
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10).read()
    return send


def email_sender(host, port, user, password, to):
    def send(subject, text):
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, user, to
        msg.set_content(text)
        with smtplib.SMTP(host, port, timeout=10) as s:
            s.starttls()
            s.login(user, password)
            s.send_message(msg)
    return send


def senders_from_env():
    """Danh sách {tên kênh: hàm gửi(subject, text)} theo biến môi trường (config/env.example)."""
    env = os.environ.get
    out = {}
    if env("TELEGRAM_TOKEN") and env("TELEGRAM_CHAT_ID"):
        out["telegram"] = telegram_sender(env("TELEGRAM_TOKEN"), env("TELEGRAM_CHAT_ID"))
    if env("EMAIL_HOST") and env("EMAIL_USER") and env("EMAIL_PASSWORD") and env("EMAIL_TO"):
        out["email"] = email_sender(env("EMAIL_HOST"), int(env("EMAIL_PORT", "587")),
                                    env("EMAIL_USER"), env("EMAIL_PASSWORD"), env("EMAIL_TO"))
    return out


class Notifier:
    def __init__(self, db, senders, clock=time.time):
        self.db, self.senders, self.clock = db, senders, clock

    def scan_overdue(self):
        """Giao dịch quá hạn chưa nhắc trong 24 giờ qua thì ghi một cảnh báo 'overdue'. Trả số cảnh báo mới."""
        now = self.clock()
        rows = self.db.query(
            "SELECT t.id, t.qty, u.name, u.mssv, g.name AS tool, t.due_at FROM transactions t"
            " JOIN users u ON u.id = t.user_id JOIN tools g ON g.id = t.tool_id"
            " WHERE t.status='borrowed' AND t.due_at < ? AND (t.reminded_at IS NULL OR t.reminded_at < ?)",
            (iso(now), iso(now - REMIND_EVERY)))
        for r in rows:
            self.db.execute("INSERT INTO alerts (kind, message, created_at) VALUES ('overdue', ?, ?)",
                            (f"{r['name']} ({r['mssv']}) quá hạn trả {r['qty']} {r['tool']}, hạn {short_time(r['due_at'])}", iso(now)))
            self.db.execute("UPDATE transactions SET reminded_at=? WHERE id=?", (iso(now), r["id"]))
        return len(rows)

    def send_pending(self):
        """Gửi các cảnh báo chưa gửi, cũ nhất trước. Gửi được qua ít nhất một kênh thì đánh dấu đã gửi.
        Mọi kênh đều lỗi (mất mạng) thì dừng, vòng sau thử lại. Trả số cảnh báo đã gửi."""
        if not self.senders:
            return 0
        marks = ",".join("?" * len(SKIP_KINDS))
        rows = self.db.query(
            f"SELECT id, kind, message, created_at FROM alerts WHERE sent=0 AND created_at >= ? AND kind NOT IN ({marks})"
            " ORDER BY id", (iso(self.clock() - MAX_AGE), *SKIP_KINDS))
        done = 0
        for r in rows:
            ok = False
            for name, send in self.senders.items():
                try:
                    send(f"[Trạm dụng cụ] {TITLES.get(r['kind'], r['kind'])}",
                         f"{r['message']}\n({short_time(r['created_at'])})")
                    ok = True
                except Exception as e:
                    log.warning("Gui %s that bai: %s", name, e)
            if not ok:
                break
            self.db.execute("UPDATE alerts SET sent=1 WHERE id=?", (r["id"],))
            done += 1
        return done
