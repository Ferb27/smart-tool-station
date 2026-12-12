# T40: script đánh giá model (pi/ai/evaluate.py), thử bằng classifier giả
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai"))
import evaluate as ev
from app.ai import CLASSES


def make_dataset(root, per_class=3):
    for c in CLASSES:
        (root / c).mkdir(parents=True)
        for i in range(per_class):
            buf = io.BytesIO()
            Image.new("RGB", (40, 30), (CLASSES.index(c) * 30, i, 0)).save(buf, "JPEG")
            (root / c / f"{c}_s01_{i:03d}.jpg").write_bytes(buf.getvalue())


class ByRed:
    """Đoán lớp theo màu đỏ của ảnh (ảnh thử tạo ra có đỏ = số thứ tự lớp x 30). `wrong` = {tên file: (lớp đoán, tin cậy)}."""
    def __init__(self, wrong=None):
        self.wrong, self.calls = wrong or {}, 0

    def classify(self, jpeg):
        self.calls += 1
        img = Image.open(io.BytesIO(jpeg)).convert("RGB")
        label = CLASSES[round(img.getpixel((5, 5))[0] / 30)]
        return label, 0.95


class Wrong(ByRed):
    def classify(self, jpeg):
        self.calls += 1
        return "kim_cat", 0.9                     # luôn đoán kim_cat, tin cậy cao


def test_load_items_and_unknown_folder(tmp_path):
    make_dataset(tmp_path)
    assert len(ev.load_items(tmp_path)) == 3 * len(CLASSES)
    (tmp_path / "con_meo").mkdir()
    with pytest.raises(SystemExit):
        ev.load_items(tmp_path)


def test_perfect_model(tmp_path):
    make_dataset(tmp_path)
    r = ev.evaluate(ByRed(), ev.load_items(tmp_path))
    assert r["accuracy"] == 1.0 and r["wrong_accepted"] == 0
    assert all(ev.per_class(r["matrix"])[i] == (1.0, 1.0) for i in range(len(CLASSES)))


def test_wrong_model_counts_confusions_and_overconfidence(tmp_path):
    make_dataset(tmp_path)
    r = ev.evaluate(Wrong(), ev.load_items(tmp_path))
    i = CLASSES.index("kim_cat")
    assert r["correct"] == 3 and abs(r["accuracy"] - 3 / (3 * len(CLASSES))) < 1e-9
    assert r["matrix"][CLASSES.index("nhip")][i] == 3          # 3 ảnh nhịp bị đoán thành kìm cắt
    assert r["wrong_accepted"] == 3 * (len(CLASSES) - 1)      # mọi ảnh sai (không tính 3 ảnh kìm cắt) đều có tin cậy 0,9 ≥ 0,8
    prec, rec = ev.per_class(r["matrix"])[i]
    assert abs(prec - 3 / (3 * len(CLASSES))) < 1e-9 and rec == 1.0
    assert ev.per_class(r["matrix"])[0][0] is None             # lớp không bao giờ được đoán: precision không xác định


def test_time_runs_and_render(tmp_path):
    make_dataset(tmp_path, per_class=1)
    items = ev.load_items(tmp_path)
    clf = ByRed()
    t = ev.time_runs(clf, items[0][0].read_bytes(), runs=20, warmup=2)
    assert clf.calls == 22 and t["mean"] >= 0 and t["max"] >= t["p95"] >= 0
    model = tmp_path / "m.tflite"
    model.write_bytes(b"x" * 1000)
    row = ev.measure("int8", model, items, runs=5, make=lambda p: ByRed())
    text = ev.render([row])
    assert "| int8 |" in text and f"100.0% ({len(CLASSES)}/{len(CLASSES)})" in text and "có |" in text
    assert "Ma trận nhầm lẫn: int8" in text
