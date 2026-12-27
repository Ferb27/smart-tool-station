# Dịch vụ AI nhận diện vật trên khay (T30). Luồng trả (T31) sẽ gọi identify().
#
# identify(eid): bật đèn khay -> chờ đèn sáng -> lấy 1 ảnh JPEG từ điện thoại (HTTP)
#   -> tắt đèn -> suy luận TFLite INT8 -> lưu ảnh <eid>.jpg + 1 dòng bảng ai_results -> trả {lớp, độ tin cậy}.
# Mô hình chưa có (T23), nên Classifier và Camera là hai đối tượng thay được: test dùng bản giả.
import io
import logging
import os
import re
import threading
import time
import urllib.request
from pathlib import Path

from .db import iso

log = logging.getLogger("tram")

# Thứ tự phải TRÙNG thứ tự đầu ra của model (T23: xếp lớp theo tên thư mục, sắp xếp A-Z).
CLASSES = ["bo_tua_vit", "khay_trong_vat_la", "kim_cat", "mo_let", "nhip", "pin_aa"]
MIN_CONFIDENCE = 0.8                 # dưới mức này thì không nhận (README mục 3.7)
IMAGE_SIZE = 224
SAFE_EID = re.compile(r"^[A-Za-z0-9_-]{1,40}$")   # eid dùng làm tên file nên phải sạch


class AiError(Exception):
    """code: camera_error | model_missing | busy | bad_eid"""
    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


def parse_crop(text):
    """'trái,trên,phải,dưới' theo tỉ lệ 0..1 của khung hình -> bộ 4 số; chuỗi rỗng -> None. Sai thì ValueError."""
    if not str(text or "").strip():
        return None
    l, t, r, b = (float(x) for x in str(text).split(","))
    if not (0 <= l < r <= 1 and 0 <= t < b <= 1):
        raise ValueError("vung cat can 0 <= trai < phai <= 1 va 0 <= tren < duoi <= 1")
    return l, t, r, b


def crop_jpeg(data, box):
    """Cắt ảnh JPEG theo tỉ lệ box (parse_crop). Dùng chung cho camera, tools/chia_tap.py và web chụp ảnh."""
    from PIL import Image
    img = Image.open(io.BytesIO(data)).convert("RGB")
    w, h = img.size
    out = io.BytesIO()
    img.crop((round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h))).save(out, "JPEG", quality=95)
    return out.getvalue()


class HttpCamera:
    """Lấy một khung hình JPEG từ ứng dụng IP camera trên điện thoại (IP Webcam: /shot.jpg).
    crop: vùng khay cần giữ (parse_crop), loại bỏ mép bàn và nền xung quanh; phải trùng vùng đã dùng khi chia tập huấn luyện."""
    def __init__(self, url, timeout=3.0, crop=None):
        self.url, self.timeout, self.crop = url, timeout, crop

    def grab(self):
        try:
            with urllib.request.urlopen(self.url, timeout=self.timeout) as r:
                data = r.read()
        except Exception as e:
            raise AiError("camera_error", f"{self.url}: {e}")
        if data[:2] != b"\xff\xd8":                    # JPEG luôn bắt đầu bằng FF D8
            raise AiError("camera_error", "camera tra ve du lieu khong phai JPEG")
        if self.crop:
            try:
                return crop_jpeg(data, self.crop)
            except Exception as e:
                raise AiError("camera_error", f"khong cat duoc anh: {e}")
        return data


class TfliteClassifier:
    """Nạp file .tflite và phân loại ảnh JPEG. Chỉ nạp khi dùng lần đầu để backend vẫn chạy khi chưa có model.

    Yêu cầu với model (T23): đầu vào 224x224x3 nhận pixel 0-255 (phép chia 255 / chuẩn hóa nằm TRONG model),
    đầu ra 6 xác suất theo thứ tự CLASSES.
    """
    def __init__(self, model_path, interpreter=None):
        self.model_path = Path(model_path)
        self.interp = interpreter            # chỉ để test truyền bản giả vào
        self.lock = threading.Lock()         # interpreter không dùng chung giữa các luồng được

    def _load(self):
        if self.interp is not None:
            return
        if not self.model_path.is_file():
            raise AiError("model_missing", f"chua co file {self.model_path}")
        try:
            from ai_edge_litert.interpreter import Interpreter     # trên Pi (Python 3.13 trở lên)
        except ImportError:
            try:
                from tflite_runtime.interpreter import Interpreter     # Pi dùng Python cũ hơn
            except ImportError:
                from tensorflow.lite import Interpreter                # trên máy phát triển
        self.interp = Interpreter(model_path=str(self.model_path), num_threads=4)
        self.interp.allocate_tensors()

    @property
    def ready(self):
        return self.interp is not None or self.model_path.is_file()

    def classify(self, jpeg):
        import io
        import numpy as np
        from PIL import Image
        with self.lock:
            self._load()
            inp = self.interp.get_input_details()[0]
            out = self.interp.get_output_details()[0]
            size = int(inp["shape"][1])
            # ép về hình vuông, giống lúc huấn luyện (xem pi/ai/README.md)
            img = Image.open(io.BytesIO(jpeg)).convert("RGB").resize((size, size))
            x = np.asarray(img)                                    # uint8 0-255
            if inp["dtype"] == np.int8:
                x = (x.astype(np.int16) - 128).astype(np.int8)
            elif inp["dtype"] == np.float32:
                x = x.astype(np.float32)
            self.interp.set_tensor(inp["index"], x[None, ...])
            self.interp.invoke()
            y = self.interp.get_tensor(out["index"])[0].astype(np.float32)
            scale, zero = out["quantization"]
            if scale:                                              # đầu ra INT8: đổi về số thực
                y = (y - zero) * scale
        if len(y) != len(CLASSES):      # model train theo danh sách lớp khác sẽ đọc lệch tên lớp
            raise AiError("model_missing", f"model co {len(y)} lop, can {len(CLASSES)}: train lai")
        i = int(np.argmax(y))
        return CLASSES[i], float(y[i])


class AiService:
    def __init__(self, db, camera, classifier, lamp=lambda on: None, image_dir="images",
                 lamp_settle=0.3, clock=time.time):
        self.db, self.camera, self.classifier = db, camera, classifier
        self.lamp = lamp                    # lamp(True/False) gửi lệnh bật/tắt đèn khay qua MQTT
        self.image_dir = Path(image_dir)
        self.image_dir.mkdir(parents=True, exist_ok=True)
        self.lamp_settle = lamp_settle      # chờ đèn sáng đều trước khi chụp, TẠM, đo ở T13
        self.clock = clock
        self.busy = threading.Lock()        # một khay, một lần chụp tại một thời điểm

    def image_path(self, eid):
        if not SAFE_EID.match(eid):
            raise AiError("bad_eid", "eid chi gom chu, so, - va _")
        return self.image_dir / f"{eid}.jpg"

    def identify(self, eid=None):
        eid = eid or f"T-{int(self.clock() * 1000)}"       # gọi tay (thử) thì tự đặt mã
        path = self.image_path(eid)
        if not self.busy.acquire(blocking=False):
            raise AiError("busy", "dang xu ly mot anh khac")
        try:
            t0 = time.perf_counter()
            self.lamp(True)
            try:
                time.sleep(self.lamp_settle)
                jpeg = self.camera.grab()
            finally:
                self.lamp(False)                           # lỗi camera cũng phải tắt đèn
            t1 = time.perf_counter()
            path.write_bytes(jpeg)                         # lưu trước, lỗi model vẫn còn ảnh để xem
            label, conf = self.classifier.classify(jpeg)
            t2 = time.perf_counter()
        finally:
            self.busy.release()
        result = {
            "eid": eid, "label": label, "confidence": round(conf, 3),
            "accepted": conf >= MIN_CONFIDENCE,
            "capture_ms": round((t1 - t0) * 1000), "infer_ms": round((t2 - t1) * 1000),
            "image": path.name,
        }
        self.db.execute(
            "INSERT OR REPLACE INTO ai_results (eid, label, confidence, capture_ms, infer_ms, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (eid, label, result["confidence"], result["capture_ms"], result["infer_ms"], iso(self.clock())))
        log.info("AI %s: %s %.2f (chup %d ms, suy luan %d ms)", eid, label, conf,
                 result["capture_ms"], result["infer_ms"])
        return result

    def purge(self, days=30):
        """Xóa ảnh cũ hơn `days` ngày (README mục 3.5: giữ 30 ngày). Gọi một lần khi khởi động."""
        limit = self.clock() - days * 86400
        n = 0
        for f in self.image_dir.glob("*.jpg"):
            if f.stat().st_mtime < limit:
                f.unlink()
                n += 1
        return n


def from_env(db, lamp, default_image_dir="images"):
    """Tạo AiService từ biến môi trường (cùng tên trong config/env.example)."""
    return AiService(
        db,
        HttpCamera(os.getenv("CAMERA_URL", "http://192.168.4.12:8080/shot.jpg"), crop=parse_crop(os.getenv("CAMERA_CROP"))),
        TfliteClassifier(os.getenv("AI_MODEL", str(Path(__file__).resolve().parents[2] / "ai" / "model.tflite"))),
        lamp=lamp,
        image_dir=os.getenv("IMG_DIR", str(default_image_dir)),
        lamp_settle=float(os.getenv("LAMP_SETTLE", "0.3")),
    )
