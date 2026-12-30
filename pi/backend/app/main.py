# FastAPI: REST + WebSocket + phục vụ web-ui/, cổng 8000.
# Chạy thử: uvicorn app.main:app --port 8000   (đứng trong pi/backend)
import asyncio
import json
import logging
import os
import shlex
import socket
import subprocess
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles

from . import ai as ai_module
from . import auth as auth_module
from . import backup as backup_module
from . import notify as notify_module
from . import ota as ota_module
from .auth import Auth, SESSION_SECONDS
from datetime import datetime

from .db import Database
from .mqtt_client import MqttService
from .rules import Rules

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

WEB_DIR = Path(__file__).resolve().parents[3] / "web-ui"

# mã lỗi của Rules.borrow -> (mã HTTP, thông báo)
BORROW_ERRORS = {
    "no_session": (409, "Chua quet the hoac phien da het han"),
    "busy": (409, "Hop dang mo cho nguoi khac"),
    "esp32_offline": (503, "Thiet bi dang offline"),
    "box_not_ready": (409, "Hop chua san sang (dang mo hoac can chua on dinh)"),
    "no_tool": (404, "Khong co dung cu nay"),
    "tool_faulty": (409, "Dung cu dang cho kiem tra"),
    "bad_qty": (400, "So luong khong hop le"),
    "bad_duration": (400, "Thoi gian muon khong hop le"),
    "over_limit": (409, "Vuot han muc 4 cell moi nguoi"),
    "out_of_stock": (409, "Khong du ton kho"),
    "not_your_session": (403, "Phien quet the nay khong phai cua ban"),
    "blocked": (403, "Dang qua han hoac no pin, hay tra do truoc"),
    "no_job": (409, "Hop dang khong mo"),
    "not_outstanding": (409, "Giao dich nay khong con gi phai tra"),
    "not_anomaly": (409, "Giao dich nay khong can xu ly"),
}

COOKIE = "tram_session"
LOGIN_ERRORS = {"bad_credentials": (401, "Sai tai khoan hoac mat khau"),
                "locked": (429, "Sai nhieu lan, thu lai sau 1 phut"),
                "manager_disabled": (503, "Chua cai mat khau quan ly (MANAGER_PASSWORD_HASH)")}
USER_ERRORS = {"bad_mssv": "MSSV gom 6-12 chu so", "bad_name": "Ho ten 1-60 ky tu",
               "bad_pin": "PIN gom dung 6 chu so", "mssv_exists": "MSSV da ton tai"}
ENROLL_ERRORS = {"no_user": (404, "Khong co sinh vien nay"), "busy": (409, "Hop dang mo"),
                 "esp32_offline": (503, "Thiet bi dang offline")}


def pi_temp(path="/sys/class/thermal/thermal_zone0/temp"):
    """Nhiệt độ CPU của Pi (°C); None nếu máy không có tệp này (Windows)."""
    try:
        return round(int(Path(path).read_text()) / 1000, 1)
    except (OSError, ValueError):
        return None


def lan_ip():
    """Địa chỉ của Pi trên mạng đang dùng; None nếu chưa có mạng. UDP connect không gửi gói nào."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        except OSError:
            return None


def view_for(state, role):
    """Sinh viên không thấy UID thẻ và tiến trình đăng ký thẻ của người khác."""
    if role == "manager":
        return state
    return {k: v for k, v in state.items() if k not in ("card", "enroll", "ota", "pi")}


class StudentLogin(BaseModel):
    mssv: str = Field(max_length=20)
    pin: str = Field(max_length=20)


class ManagerLogin(BaseModel):
    password: str = Field(max_length=128)


class NewUser(BaseModel):
    mssv: str
    name: str
    pin: str


class ChangePin(BaseModel):
    old_pin: str
    new_pin: str


class Active(BaseModel):
    active: bool


class Settings(BaseModel):
    borrow_minutes: int = Field(ge=1, le=10080)      # 1 phút đến 7 ngày


class CameraSetting(BaseModel):
    url: str = Field(min_length=1, max_length=200)


def camera_url(text):
    """'192.168.43.5' hoặc 'http://192.168.43.5:8080' (như IP Webcam hiện) -> địa chỉ ảnh chụp. Sai thì ValueError."""
    text = text.strip()
    u = urlsplit(text if "://" in text else "http://" + text)
    if u.scheme != "http" or not u.hostname or " " in u.netloc:
        raise ValueError(text)
    path = "/shot.jpg" if u.path in ("", "/") else u.path
    return f"http://{u.hostname}:{u.port or 8080}{path}"


class OtaStart(BaseModel):
    version: str


OTA_ERRORS = {"bad_version": (400, "Phien ban dang 0.3.1"), "no_file": (404, "Chua co file esp32.bin tren Pi (hoac qua lon)"),
              "esp32_offline": (503, "ESP32 offline hoac chua bao phien ban"), "same_version": (409, "ESP32 dang chay phien ban nay"),
              "in_progress": (409, "Dang cap nhat"), "busy": (409, "Dang co nguoi dung tram, doi xong roi cap nhat")}


class Shutdown(BaseModel):
    confirm: bool = False


# mã lỗi của AiService -> mã HTTP
AI_ERRORS = {"camera_error": 502, "model_missing": 503, "busy": 409, "bad_eid": 400}


class ClassifyRequest(BaseModel):
    eid: str | None = None


class BorrowRequest(BaseModel):
    tool_id: int
    qty: int = 1
    minutes: int | None = None     # không gửi thì lấy mức quản lý đặt


def create_app(db_path=None, mqtt_enabled=True, manager_hash=None):
    db_path = db_path or os.getenv("DB_PATH", "tram.db")
    state = {}              # trạng thái mới nhất của quầy, hộp, cảm biến
    sockets = {}            # các WebSocket đang mở -> vai trò của người dùng

    async def broadcast():
        for ws, role in list(sockets.items()):
            try:
                await ws.send_json(view_for(state, role))
            except Exception:
                sockets.pop(ws, None)

    @asynccontextmanager
    async def lifespan(app):
        loop = asyncio.get_running_loop()
        db = Database(db_path)
        app.state.db, app.state.state = db, state
        app.state.auth = Auth(db, manager_hash)
        app.state.auth.purge()
        rules = Rules(db, state, on_update=lambda: asyncio.run_coroutine_threadsafe(broadcast(), loop))
        app.state.rules = rules
        rules.recover_pending()
        app.state.ai = ai_module.from_env(db, rules.lamp, Path(db_path).resolve().parent / "images")
        app.state.ai.purge()
        saved = db.query("SELECT value FROM settings WHERE key='camera_url'")   # đặt trên web thì thắng CAMERA_URL
        if saved:
            app.state.ai.camera.url = saved[0]["value"]
        app.state.ota = rules.ota = ota_module.Ota(
            rules, state, os.getenv("OTA_DIR", str(Path(db_path).resolve().parent / "ota")),
            os.getenv("OTA_BASE_URL", "http://192.168.4.1:8000"))
        rules.ai = app.state.ai.identify         # luồng trả gọi AI ở luồng riêng
        service = None
        if mqtt_enabled:
            # on_update chạy ở luồng MQTT nên phải gửi sang vòng lặp asyncio
            service = MqttService(
                db, state,
                on_update=lambda: asyncio.run_coroutine_threadsafe(broadcast(), loop),
                host=os.getenv("MQTT_BROKER", "127.0.0.1"),
                port=int(os.getenv("MQTT_PORT", "1883")),
                user=os.getenv("MQTT_USER", ""),
                password=os.getenv("MQTT_PASSWORD", ""),
                rules=rules,
            )
            rules.publish = lambda topic, payload: service.publish(
                topic, payload if isinstance(payload, str) else json.dumps(payload))   # chuỗi = lệnh chữ cho ESP32
            service.start()
        app.state.mqtt = service
        notifier = notify_module.Notifier(db, notify_module.senders_from_env())
        app.state.notifier = notifier

        def daily_job():
            """Dọn ảnh quá 30 ngày, rồi sao lưu CSDL ra BACKUP_DIR nếu hôm nay chưa có bản nào."""
            app.state.ai.purge()
            folder = os.getenv("BACKUP_DIR")
            if not folder or backup_module.latest_backup_today(folder):
                return
            try:
                backup_module.backup_db(db_path, folder)
            except Exception as e:
                logging.exception("Sao luu that bai")
                rules.alert("backup_failed", f"Sao luu 02:00 that bai: {e}")
        app.state.daily_job = daily_job

        def run_shutdown():
            return subprocess.run(shlex.split(os.getenv("SHUTDOWN_CMD", "sudo -n /usr/sbin/shutdown -h now")),
                                  timeout=10).returncode
        app.state.run_shutdown = run_shutdown

        def maintenance():      # chạy ở luồng riêng vì gửi tin và sao lưu có thể chậm
            nonlocal last_scan, last_daily, last_ip
            ip = lan_ip()
            if ip and ip != last_ip:      # vừa bật hoặc đổi mạng: báo quản lý địa chỉ web (Telegram)
                last_ip = ip
                rules.alert("web_address", f"Mo web tram tai http://{ip}:8000")
            if time.time() - last_scan >= 300:         # quét quá hạn mỗi 5 phút
                last_scan = time.time()
                notifier.scan_overdue()
            notifier.send_pending()
            today = datetime.now().date()
            if datetime.now().hour >= 2 and last_daily != today:      # 02:00; bật máy muộn vẫn chạy bù
                last_daily = today
                daily_job()
        last_scan, last_daily, last_ip = 0, None, None

        async def maintenance_loop():
            while True:
                await asyncio.sleep(30)
                try:
                    await asyncio.to_thread(maintenance)
                except Exception:
                    logging.exception("Loi trong maintenance")

        async def tick_loop():      # hết phiên, hết 30 s mở hộp, đọc nhiệt độ Pi mỗi 5 s
            n = 0
            while True:
                await asyncio.sleep(1)
                try:
                    n += 1
                    t = pi_temp() if n % 5 == 1 else None
                    if t is not None:
                        state["pi"] = {"temp": t}
                        await broadcast()
                    rules.tick()
                    app.state.ota.tick()
                except Exception:
                    logging.exception("Loi trong rules.tick")

        ticker = asyncio.create_task(tick_loop())
        maintainer = asyncio.create_task(maintenance_loop())
        yield
        ticker.cancel()
        maintainer.cancel()
        if service:
            service.stop()
        db.close()

    # web mở ra Internet lúc demo: không bày danh sách API cho người lạ
    app = FastAPI(title="Tram dung cu", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def no_stale_web(request: Request, call_next):
        # Trang web (HTML/JS/CSS) luôn hỏi lại server, nếu không sau khi cập nhật trình duyệt vẫn chạy bản cũ
        response = await call_next(request)
        if not request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    def need(*roles):
        """Dependency: bắt buộc đăng nhập với một trong các vai trò; trả thông tin phiên."""
        def check(request: Request):
            who = app.state.auth.get(request.cookies.get(COOKIE))
            if not who:
                raise HTTPException(401, detail={"error": "not_logged_in", "message": "Chua dang nhap"})
            if who["role"] not in roles:
                raise HTTPException(403, detail={"error": "forbidden", "message": "Khong du quyen"})
            return who
        return check

    anyone = need("student", "manager")
    manager = need("manager")
    student = need("student")

    def start_session(token, response):
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="lax")

    def login_result(token, error, response):
        if error:
            status, message = LOGIN_ERRORS[error]
            raise HTTPException(status, detail={"error": error, "message": message})
        start_session(token, response)
        return app.state.auth.get(token)

    @app.post("/api/login/student")
    def login_student(req: StudentLogin, response: Response):
        return login_result(*app.state.auth.login_student(req.mssv, req.pin), response)

    @app.post("/api/login/manager")
    def login_manager(req: ManagerLogin, response: Response):
        return login_result(*app.state.auth.login_manager(req.password), response)

    @app.post("/api/logout")
    def logout(request: Request, response: Response):
        token = request.cookies.get(COOKIE)
        if token:
            app.state.auth.logout(token)
        response.delete_cookie(COOKIE)
        return {"ok": True}

    @app.get("/api/me")
    def me(who=Depends(anyone)):
        if who["role"] == "student":       # có thẻ chưa (không trả UID cho sinh viên)
            row = app.state.db.query("SELECT card_uid IS NOT NULL AS has_card FROM users WHERE id=?",
                                     (who["user_id"],))[0]
            return dict(who, has_card=bool(row["has_card"]))
        return who

    @app.post("/api/me/pin")
    def change_pin(req: ChangePin, who=Depends(student)):
        error = app.state.auth.change_pin(who["user_id"], req.old_pin, req.new_pin)
        if error:
            status = 400 if error == "bad_pin" else 401
            raise HTTPException(status, detail={"error": error, "message": USER_ERRORS.get(error, "Sai PIN cu")})
        return {"ok": True}

    @app.get("/api/users")
    def list_users(who=Depends(manager)):
        return app.state.db.query(
            "SELECT id, mssv, name, active, card_uid IS NOT NULL AS has_card FROM users"
            " WHERE role='student' ORDER BY id")

    @app.post("/api/users")
    def add_user(req: NewUser, who=Depends(manager)):
        try:
            return {"id": auth_module.create_user(app.state.db, req.mssv, req.name, req.pin)}
        except ValueError as e:
            code = str(e)
            raise HTTPException(409 if code == "mssv_exists" else 400,
                                detail={"error": code, "message": USER_ERRORS[code]})

    @app.post("/api/users/{user_id}/active")
    def set_active(user_id: int, req: Active, who=Depends(manager)):
        if not app.state.db.query("SELECT 1 FROM users WHERE id=? AND role='student'", (user_id,)):
            raise HTTPException(404, detail={"error": "no_user", "message": "Khong co sinh vien nay"})
        app.state.db.execute("UPDATE users SET active=? WHERE id=?", (1 if req.active else 0, user_id))
        return {"ok": True}

    @app.post("/api/users/{user_id}/enroll")
    def start_enroll(user_id: int, who=Depends(manager)):
        ok, info = app.state.rules.start_enroll(user_id)
        if not ok:
            status, message = ENROLL_ERRORS[info]
            raise HTTPException(status, detail={"error": info, "message": message})
        return {"ok": True, "name": info}

    @app.post("/api/enroll/cancel")
    def cancel_enroll(who=Depends(manager)):
        return {"ok": app.state.rules.cancel_enroll()}

    @app.get("/api/health")
    def health():
        return {"ok": True, "mqtt": bool(app.state.mqtt and app.state.mqtt.connected)}

    @app.get("/api/state")
    def get_state(who=Depends(anyone)):
        return view_for(state, who["role"])

    @app.get("/api/tools")
    def get_tools(who=Depends(anyone)):
        return app.state.db.query("SELECT * FROM tools WHERE qty_total > 0 ORDER BY id")

    @app.get("/api/events")
    def get_events(limit: int = 20, who=Depends(manager)):
        limit = max(1, min(limit, 200))
        return app.state.db.query(
            "SELECT * FROM processed_events ORDER BY received_at DESC, rowid DESC LIMIT ?", (limit,))

    @app.post("/api/borrow")
    def borrow(req: BorrowRequest, who=Depends(student)):
        ok, info = app.state.rules.borrow(req.tool_id, req.qty, user_id=who["user_id"], minutes=req.minutes)
        if not ok:
            status, message = BORROW_ERRORS[info]
            raise HTTPException(status, detail={"error": info, "message": message})
        return {"ok": True, "tx_id": info}

    @app.post("/api/box/close")
    def close_box(who=Depends(student)):
        ok, info = app.state.rules.close_box(who["user_id"])
        if not ok:
            status, message = BORROW_ERRORS[info]
            raise HTTPException(status, detail={"error": info, "message": message})
        return {"ok": True, "status": info}

    @app.post("/api/tools/{tool_id}/fault")
    def report_fault(tool_id: int, who=Depends(anyone)):
        if who["role"] == "student" and not app.state.db.query(
                "SELECT 1 FROM transactions WHERE user_id=? AND tool_id=? AND borrowed_at IS NOT NULL",
                (who["user_id"], tool_id)):
            raise HTTPException(403, detail={"error": "not_borrower", "message": "Chi bao hong duoc dung cu ban da muon"})
        if not app.state.rules.set_fault(tool_id, True):
            raise HTTPException(404, detail={"error": "no_tool", "message": "Khong co dung cu nay"})
        return {"ok": True}

    @app.post("/api/tools/{tool_id}/clear_fault")
    def clear_fault(tool_id: int, who=Depends(manager)):
        if not app.state.rules.set_fault(tool_id, False):
            raise HTTPException(404, detail={"error": "no_tool", "message": "Khong co dung cu nay"})
        return {"ok": True}

    @app.get("/api/ai/status")
    def ai_status(who=Depends(manager)):
        a = app.state.ai
        return {"model_ready": a.classifier.ready, "camera_url": a.camera.url, "classes": ai_module.CLASSES}

    @app.post("/api/ai/classify")
    def ai_classify(req: ClassifyRequest = ClassifyRequest(), who=Depends(manager)):
        # def thường nên FastAPI chạy trong luồng riêng, không chặn vòng lặp asyncio khi chụp và suy luận
        try:
            return app.state.ai.identify(req.eid)
        except ai_module.AiError as e:
            raise HTTPException(AI_ERRORS[e.code], detail={"error": e.code, "message": str(e)})

    @app.get("/api/ai/image/{eid}")
    def ai_image(eid: str, who=Depends(manager)):
        try:
            path = app.state.ai.image_path(eid)
        except ai_module.AiError:
            raise HTTPException(400, detail={"error": "bad_eid", "message": "eid khong hop le"})
        if not path.is_file():
            raise HTTPException(404, detail={"error": "no_image", "message": "Khong co anh"})
        return FileResponse(path, media_type="image/jpeg")

    @app.get("/api/transactions")
    def get_transactions(limit: int = 20, who=Depends(anyone)):
        limit = max(1, min(limit, 200))
        sql = ("SELECT t.*, u.name AS user_name, u.mssv, g.name AS tool_name FROM transactions t"
               " JOIN users u ON u.id = t.user_id JOIN tools g ON g.id = t.tool_id")
        if who["role"] == "manager":
            return app.state.db.query(sql + " ORDER BY t.id DESC LIMIT ?", (limit,))
        return app.state.db.query(      # sinh viên chỉ thấy giao dịch của mình
            sql + " WHERE t.user_id=? ORDER BY t.id DESC LIMIT ?", (who["user_id"], limit))

    @app.post("/api/transactions/{tx_id}/clear_debt")
    def clear_debt(tx_id: int, who=Depends(manager)):
        # Quản lý xóa nợ pin (ví dụ sinh viên đã mất pin và bồi thường), để người đó mượn lại được
        row = app.state.db.query("SELECT debt_qty FROM transactions WHERE id=?", (tx_id,))
        if not row:
            raise HTTPException(404, detail={"error": "no_transaction", "message": "Khong co giao dich nay"})
        app.state.db.execute("UPDATE transactions SET debt_qty=0 WHERE id=?", (tx_id,))
        return {"ok": True, "cleared": row[0]["debt_qty"]}

    @app.post("/api/transactions/{tx_id}/return")
    def manual_return(tx_id: int, who=Depends(manager)):
        ok, info = app.state.rules.manual_return(tx_id)
        if not ok:
            status, message = BORROW_ERRORS[info]
            raise HTTPException(status, detail={"error": info, "message": message})
        return {"ok": True, "qty": info}

    @app.post("/api/transactions/{tx_id}/resolve/{status}")
    def resolve_anomaly(tx_id: int, status: Literal["borrowed", "cancelled"], who=Depends(manager)):
        ok, info = app.state.rules.resolve_anomaly(tx_id, status)
        if not ok:
            code, message = BORROW_ERRORS[info]
            raise HTTPException(code, detail={"error": info, "message": message})
        return {"ok": True, "status": info}

    @app.post("/api/box/zero")
    def zero_box(who=Depends(manager)):
        # Đặt lại điểm 0 cân hộp (quản lý đã dọn trống hộp); firmware hiểu lệnh chữ "cal zero box"
        rules = app.state.rules
        with rules.lock:       # không cho ai bắt đầu mượn/trả giữa lúc kiểm tra và gửi
            if rules.busy():
                raise HTTPException(409, detail={"error": "busy", "message": "Dang co nguoi dung tram, doi xong roi thu lai"})
            if not app.state.mqtt or state.get("status", {}).get("value") != "online":
                raise HTTPException(503, detail={"error": "esp32_offline", "message": "Thiet bi dang offline"})
            rules.recheck = None    # số cân sắp nhảy vì đổi điểm 0, không được hiểu là lấy/trả đồ
            app.state.mqtt.publish("lab/kioskA/cmd", "cal zero box")
        return {"ok": True}

    @app.post("/api/debug/{action}")
    def debug(action: Literal["reset", "lamp_on", "lamp_off", "beep", "unlock", "lock"], who=Depends(manager)):
        rules = app.state.rules
        with rules.lock:
            if rules.busy():
                raise HTTPException(409, detail={"error": "busy", "message": "Dang co nguoi dung tram, doi xong roi thu lai"})
            if action == "reset":
                folder = Path(db_path).resolve().parent / "sao-luu-debug"
                folder.mkdir(exist_ok=True)
                saved = backup_module.backup_db(db_path, folder, keep=50)     # sao lưu trước khi xóa
                rules.reset_data()
                return {"ok": True, "backup": saved.name}
            if not app.state.mqtt or state.get("status", {}).get("value") != "online":
                raise HTTPException(503, detail={"error": "esp32_offline", "message": "Thiet bi dang offline"})
            rules.test_output(action)
        return {"ok": True}

    @app.post("/api/settings")
    def save_settings(req: Settings, who=Depends(manager)):
        app.state.rules.set_borrow_minutes(req.borrow_minutes)
        return {"ok": True, "borrow_minutes": req.borrow_minutes}

    @app.post("/api/camera")
    def save_camera(req: CameraSetting, who=Depends(manager)):
        # Đổi mạng (hotspot) thì điện thoại camera đổi địa chỉ. Chỉ lưu khi lấy được ảnh thật.
        camera = app.state.ai.camera
        try:
            url = camera_url(req.url)
            ai_module.HttpCamera(url, crop=camera.crop).grab()
        except ValueError:
            raise HTTPException(400, detail={"error": "bad_url", "message": "Dia chi dang 192.168.43.5 hoac http://192.168.43.5:8080"})
        except ai_module.AiError as e:
            raise HTTPException(502, detail={"error": e.code, "message": f"Khong lay duoc anh, giu dia chi cu. {e}"})
        app.state.db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('camera_url', ?)", (url,))
        camera.url = url
        return {"ok": True, "camera_url": url}

    @app.get("/api/camera/image")
    def camera_image(who=Depends(manager)):
        # ảnh đúng như AI thấy (đã cắt), để kiểm camera còn nối và khay nằm trong khung
        try:
            jpeg = app.state.ai.camera.grab()
        except ai_module.AiError as e:
            raise HTTPException(502, detail={"error": e.code, "message": str(e)})
        return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/alerts")
    def get_alerts(limit: int = 20, who=Depends(manager)):
        limit = max(1, min(limit, 200))
        return app.state.db.query("SELECT * FROM alerts WHERE kind NOT IN ('borrow_ok', 'return_ok')"
                                  " ORDER BY id DESC LIMIT ?", (limit,))

    @app.post("/api/ota/start")
    def ota_start(req: OtaStart, who=Depends(manager)):
        ok, info = app.state.ota.start(req.version)
        if not ok:
            status, message = OTA_ERRORS[info]
            raise HTTPException(status, detail={"error": info, "message": message})
        return dict(info, ok=True)

    @app.get("/ota/esp32.bin")
    def ota_download(t: str = ""):
        # ESP32 tải không có cookie, nên dùng mã dùng một phiên do /api/ota/start tạo
        if not app.state.ota.token_ok(t):
            raise HTTPException(403, detail={"error": "forbidden", "message": "Ma tai khong dung hoac het han"})
        return FileResponse(app.state.ota.file, media_type="application/octet-stream")

    @app.post("/api/system/shutdown")
    def system_shutdown(req: Shutdown, who=Depends(manager)):
        # Tắt Pi an toàn: không tắt khi hộp đang mở hoặc đang chờ AI, để khỏi cắt ngang giao dịch
        if not req.confirm:
            raise HTTPException(400, detail={"error": "not_confirmed", "message": "Can xac nhan"})
        if app.state.rules.busy():
            raise HTTPException(409, detail={"error": "busy", "message": "Dang co nguoi dung tram, doi xong roi tat"})
        try:
            code = app.state.run_shutdown()
        except Exception as e:
            code = str(e)
        if code != 0:
            raise HTTPException(500, detail={"error": "shutdown_failed",
                                             "message": f"Khong tat duoc ({code}). Kiem tra sudoers (config/sudoers.example)"})
        logging.warning("Quan ly yeu cau tat he thong")
        return {"ok": True}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        who = app.state.auth.get(ws.cookies.get(COOKIE))
        if not who:
            await ws.close(code=4401)      # chưa đăng nhập
            return
        await ws.accept()
        sockets[ws] = who["role"]
        try:
            await ws.send_json(view_for(state, who["role"]))      # gửi ngay trạng thái hiện tại
            while True:
                await ws.receive_text()    # chờ đến khi trình duyệt đóng
        except WebSocketDisconnect:
            pass
        finally:
            sockets.pop(ws, None)

    # Phải đặt sau cùng để không che các đường /api và /ws
    if WEB_DIR.is_dir():
        app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app


app = create_app()
