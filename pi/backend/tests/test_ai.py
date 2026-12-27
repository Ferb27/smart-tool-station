import io
import json
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import ai
from app.db import Database
from app.main import create_app
from conftest import MANAGER_HASH, login_manager


def make_jpeg(color=(200, 50, 50), size=(640, 480)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "JPEG")
    return buf.getvalue()


class FakeCamera:
    url = "fake://cam"

    def __init__(self, jpeg=None, error=None):
        self.jpeg, self.error = jpeg or make_jpeg(), error

    def grab(self):
        if self.error:
            raise ai.AiError("camera_error", self.error)
        return self.jpeg


class FakeClassifier:
    ready = True

    def __init__(self, label="kim_cat", conf=0.93):
        self.label, self.conf = label, conf

    def classify(self, jpeg):
        return self.label, self.conf


def make_service(tmp_path, camera=None, classifier=None, lamp_log=None):
    db = Database(str(tmp_path / "t.db"))
    lamp = (lambda on: lamp_log.append(on)) if lamp_log is not None else (lambda on: None)
    svc = ai.AiService(db, camera or FakeCamera(), classifier or FakeClassifier(),
                       lamp=lamp, image_dir=tmp_path / "img", lamp_settle=0)
    return svc, db


def test_identify_saves_image_and_result(tmp_path):
    lamps = []
    svc, db = make_service(tmp_path, lamp_log=lamps)
    r = svc.identify("E5-7")
    assert (r["label"], r["confidence"], r["accepted"]) == ("kim_cat", 0.93, True)
    assert (tmp_path / "img" / "E5-7.jpg").read_bytes()[:2] == b"\xff\xd8"
    assert lamps == [True, False]                       # bật rồi tắt
    row = db.query("SELECT * FROM ai_results")[0]
    assert row["eid"] == "E5-7" and row["label"] == "kim_cat"


def test_low_confidence_not_accepted(tmp_path):
    svc, _ = make_service(tmp_path, classifier=FakeClassifier("nhip", 0.79))
    assert svc.identify("E1-1")["accepted"] is False


def test_camera_error_turns_lamp_off(tmp_path):
    lamps = []
    svc, _ = make_service(tmp_path, camera=FakeCamera(error="timeout"), lamp_log=lamps)
    with pytest.raises(ai.AiError) as e:
        svc.identify("E1-2")
    assert e.value.code == "camera_error" and lamps == [True, False]


def test_bad_eid_rejected(tmp_path):
    svc, _ = make_service(tmp_path)
    for bad in ["../x", "a/b", "", "a b", "x" * 41]:
        with pytest.raises(ai.AiError):
            svc.image_path(bad)


def test_busy_when_second_call_overlaps(tmp_path):
    svc, _ = make_service(tmp_path)
    svc.busy.acquire()
    with pytest.raises(ai.AiError) as e:
        svc.identify("E1-3")
    assert e.value.code == "busy"


def test_purge_removes_only_old_images(tmp_path):
    svc, _ = make_service(tmp_path)
    old, new = tmp_path / "img" / "old.jpg", tmp_path / "img" / "new.jpg"
    old.write_bytes(b"x"); new.write_bytes(b"x")
    t = time.time() - 31 * 86400
    import os
    os.utime(old, (t, t))
    assert svc.purge(30) == 1 and not old.exists() and new.exists()


class FakeInterpreter:
    """Giả TFLite INT8: đầu vào int8 224x224x3, đầu ra 7 số int8 có scale 1/255, zero -128."""
    def __init__(self, winner=2, dtype=np.int8):
        self.winner, self.dtype, self.seen = winner, dtype, None

    def get_input_details(self):
        return [{"index": 0, "shape": [1, 224, 224, 3], "dtype": self.dtype}]

    def get_output_details(self):
        return [{"index": 1, "quantization": (1 / 255, -128)}]

    def set_tensor(self, i, x):
        self.seen = x

    def invoke(self):
        pass

    def get_tensor(self, i):
        y = np.full((1, len(ai.CLASSES)), -128, dtype=np.int8)       # xác suất 0
        y[0, self.winner] = 127                        # xác suất 255/255 = 1.0
        return y


def test_tflite_classifier_preprocess_and_decode(tmp_path):
    fake = FakeInterpreter(winner=ai.CLASSES.index("kim_cat"))
    clf = ai.TfliteClassifier(tmp_path / "none.tflite", interpreter=fake)
    label, conf = clf.classify(make_jpeg((255, 255, 255)))
    assert label == "kim_cat" and conf == pytest.approx(1.0)
    assert fake.seen.shape == (1, 224, 224, 3) and fake.seen.dtype == np.int8
    assert fake.seen.min() == 127                      # pixel 255 -> 127 (trừ 128)


def test_tflite_model_with_other_class_list_raises(tmp_path):
    class Cu(FakeInterpreter):
        def get_tensor(self, i):
            return np.zeros((1, len(ai.CLASSES) + 1), dtype=np.int8)     # model 7 lớp cũ
    with pytest.raises(ai.AiError) as e:
        ai.TfliteClassifier(tmp_path / "none.tflite", interpreter=Cu()).classify(make_jpeg((0, 0, 0)))
    assert e.value.code == "model_missing"


def test_tflite_missing_model_raises(tmp_path):
    clf = ai.TfliteClassifier(tmp_path / "none.tflite")
    assert not clf.ready
    with pytest.raises(ai.AiError) as e:
        clf.classify(make_jpeg())
    assert e.value.code == "model_missing"


def test_classes_match_dataset_folders():
    assert ai.CLASSES == sorted(ai.CLASSES) and len(ai.CLASSES) == 6            # Keras xếp lớp theo tên thư mục A-Z


def test_http_camera_rejects_non_jpeg(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def read(self): return b"<html>"
    monkeypatch.setattr(ai.urllib.request, "urlopen", lambda url, timeout: R())
    with pytest.raises(ai.AiError):
        ai.HttpCamera("http://x/shot.jpg").grab()


def test_http_camera_real_http_server():
    import http.server
    import threading
    jpeg = make_jpeg()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.path == "/shot.jpg" else 404)
            self.end_headers()
            self.wfile.write(jpeg if self.path == "/shot.jpg" else b"no")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_port}"
        assert ai.HttpCamera(base + "/shot.jpg").grab() == jpeg
        with pytest.raises(ai.AiError):                 # 404
            ai.HttpCamera(base + "/none.jpg").grab()
    finally:
        srv.shutdown()
    with pytest.raises(ai.AiError):                     # không có ai nghe cổng đó
        ai.HttpCamera(base + "/shot.jpg", timeout=1).grab()


def test_parse_crop_and_crop_jpeg():
    assert ai.parse_crop("") is None and ai.parse_crop(None) is None
    assert ai.parse_crop("0.25, 0, 0.75, 1") == (0.25, 0.0, 0.75, 1.0)
    for bad in ("0.5,0,0.5,1", "0,0,1.2,1", "0.1,0.2,0.3", "a,b,c,d", "0.6,0,0.4,1"):
        with pytest.raises(ValueError):
            ai.parse_crop(bad)
    img = Image.new("RGB", (200, 100), (10, 20, 30))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    out = Image.open(io.BytesIO(ai.crop_jpeg(buf.getvalue(), (0.25, 0.0, 0.75, 0.5))))
    assert out.size == (100, 50)


def test_http_camera_crop(monkeypatch):
    buf = io.BytesIO()
    Image.new("RGB", (200, 100)).save(buf, "JPEG")

    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return buf.getvalue()

    monkeypatch.setattr(ai.urllib.request, "urlopen", lambda url, timeout: R())
    assert Image.open(io.BytesIO(ai.HttpCamera("http://x", crop=(0, 0, 0.5, 1)).grab())).size == (100, 100)
    assert ai.HttpCamera("http://x").grab() == buf.getvalue()       # không cắt thì giữ nguyên byte


# ---------- qua API ----------
def test_api_classify_end_to_end(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        login_manager(client)
        a = app.state.ai
        a.camera, a.classifier, a.lamp_settle = FakeCamera(), FakeClassifier("pin_aa", 0.95), 0
        sent = []
        app.state.rules.publish = lambda topic, payload: sent.append((topic, payload))
        a.lamp = app.state.rules.lamp                   # đường thật: Rules.lamp -> _kiosk(lamp=...)
        r = client.post("/api/ai/classify", json={"eid": "E9-1"})
        assert r.status_code == 200 and r.json()["label"] == "pin_aa"
        assert [p["lamp"] for t, p in sent] == [1, 0] and all(t == "lab/kioskA/cmd" for t, p in sent)
        assert sent[0][1]["cid"] != sent[1][1]["cid"]
        img = client.get("/api/ai/image/E9-1")
        assert img.status_code == 200 and img.content[:2] == b"\xff\xd8"
        assert client.post("/api/ai/classify").json()["eid"].startswith("T-")   # không gửi eid


def test_api_errors(tmp_path):
    app = create_app(db_path=str(tmp_path / "t.db"), mqtt_enabled=False, manager_hash=MANAGER_HASH)
    with TestClient(app) as client:
        login_manager(client)
        st = client.get("/api/ai/status").json()
        assert st["model_ready"] is False and len(st["classes"]) == len(ai.CLASSES)
        a = app.state.ai
        a.lamp_settle = 0
        a.camera = FakeCamera()
        r = client.post("/api/ai/classify", json={"eid": "E9-2"})
        assert r.status_code == 503 and r.json()["detail"]["error"] == "model_missing"
        assert client.post("/api/ai/classify", json={"eid": "../x"}).status_code == 400
        assert client.get("/api/ai/image/E-none").status_code == 404
