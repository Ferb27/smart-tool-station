# Đánh giá model AI (T40, và T39 cho tập kiểm thử riêng): độ chính xác, ma trận nhầm lẫn, thời gian suy luận, RAM.
# Dùng chính TfliteClassifier của backend nên cách tiền xử lý ảnh giống hệt lúc chạy thật trên Pi.
#
#   python evaluate.py --data dataset/test --model int8=model_int8.tflite --model fp32=model_fp32.tflite
#   python evaluate.py --data dataset/test --model model.tflite --runs 100 --out ketqua.md
#
# --data: thư mục có các thư mục con theo lớp (tên lớp như pi/backend/app/ai.py CLASSES), ảnh .jpg/.png.
# Chạy trên Pi 4 để có thời gian thật. Cần ai-edge-litert hoặc tflite-runtime (Pi) hoặc tensorflow (máy phát triển).
import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.ai import CLASSES, MIN_CONFIDENCE, TfliteClassifier     # noqa: E402

TARGET_ACC = 0.90        # README mục 3.7
TARGET_MS = 500          # một lần suy luận trên Pi 4
EXTS = {".jpg", ".jpeg", ".png"}


def load_items(folder):
    """[(đường dẫn ảnh, tên lớp thật)]. Thư mục con lạ (không thuộc CLASSES) bị báo lỗi để khỏi âm thầm bỏ sót."""
    folder = Path(folder)
    unknown = [d.name for d in folder.iterdir() if d.is_dir() and d.name not in CLASSES]
    if unknown:
        raise SystemExit(f"Thu muc lop la: {unknown}. Lop hop le: {CLASSES}")
    items = [(f, c) for c in CLASSES if (folder / c).is_dir()
             for f in sorted((folder / c).iterdir()) if f.suffix.lower() in EXTS]
    if not items:
        raise SystemExit(f"Khong co anh trong {folder}")
    return items


def evaluate(classifier, items):
    """Chạy model trên từng ảnh. Trả số liệu độ chính xác và ma trận (hàng = lớp thật, cột = lớp đoán)."""
    n = len(CLASSES)
    matrix = [[0] * n for _ in range(n)]
    accepted = wrong_accepted = 0
    for path, truth in items:
        label, conf = classifier.classify(path.read_bytes())
        matrix[CLASSES.index(truth)][CLASSES.index(label)] += 1
        if conf >= MIN_CONFIDENCE:           # backend chỉ tin kết quả từ mức này
            accepted += 1
            if label != truth:
                wrong_accepted += 1          # lỗi nguy hiểm nhất: tin nhầm
    total = len(items)
    correct = sum(matrix[i][i] for i in range(n))
    return {"total": total, "correct": correct, "accuracy": correct / total, "matrix": matrix,
            "accepted": accepted, "wrong_accepted": wrong_accepted}


def per_class(matrix):
    """Độ chính xác (precision) và độ phủ (recall) từng lớp; None nếu không có mẫu."""
    out = []
    for i in range(len(matrix)):
        tp = matrix[i][i]
        real, guessed = sum(matrix[i]), sum(row[i] for row in matrix)
        out.append((tp / guessed if guessed else None, tp / real if real else None))
    return out


def time_runs(classifier, jpeg, runs=100, warmup=3):
    """Thời gian một lần classify (gồm giải mã, resize ảnh), mili giây."""
    for _ in range(warmup):
        classifier.classify(jpeg)
    ms = []
    for _ in range(runs):
        t = time.perf_counter()
        classifier.classify(jpeg)
        ms.append((time.perf_counter() - t) * 1000)
    ms.sort()
    return {"runs": runs, "mean": statistics.mean(ms), "std": statistics.pstdev(ms),
            "p95": ms[min(runs - 1, int(runs * 0.95))], "max": ms[-1]}


def rss_mb():
    """RAM tiến trình đang dùng (MB), chỉ đọc được trên Linux (Pi); nơi khác trả None."""
    try:
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except OSError:
        pass
    return None


def pct(x):
    return "-" if x is None else f"{x * 100:.0f}%"


def render(rows, matrix_of=None):
    """Bảng markdown so sánh các model (mỗi row là dict từ measure()). Kèm ma trận nhầm lẫn của từng model."""
    out = ["| Model | Kích thước (MB) | Chính xác | Tin nhầm | Suy luận TB / p95 / max (ms) | RAM thêm (MB) | Đạt mục tiêu |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        ev, t = r["eval"], r["time"]
        ok = ev["accuracy"] >= TARGET_ACC and t["p95"] <= TARGET_MS
        ram = "-" if r["ram_mb"] is None else f"{r['ram_mb']:.0f}"
        out.append(f"| {r['name']} | {r['size_mb']:.2f} | {ev['accuracy'] * 100:.1f}% ({ev['correct']}/{ev['total']}) "
                   f"| {ev['wrong_accepted']}/{ev['accepted']} | {t['mean']:.0f} / {t['p95']:.0f} / {t['max']:.0f} "
                   f"| {ram} | {'có' if ok else 'chưa'} |")
    out.append("")
    out.append(f"Mục tiêu: chính xác ≥ {TARGET_ACC * 100:.0f}% và p95 ≤ {TARGET_MS} ms. "
               f"\"Tin nhầm\" = số ảnh đoán sai nhưng độ tin cậy ≥ {MIN_CONFIDENCE} (backend sẽ tin), trên số ảnh được nhận. "
               f"Thời gian đo trên máy chạy script, gồm giải mã và resize ảnh.")
    for r in rows:
        out += ["", f"### Ma trận nhầm lẫn: {r['name']} (hàng = thật, cột = đoán)", "",
                "| thật \\ đoán | " + " | ".join(CLASSES) + " | precision | recall |",
                "|---|" + "---|" * (len(CLASSES) + 2)]
        pc = per_class(r["eval"]["matrix"])
        for i, row in enumerate(r["eval"]["matrix"]):
            out.append(f"| {CLASSES[i]} | " + " | ".join(map(str, row)) + f" | {pct(pc[i][0])} | {pct(pc[i][1])} |")
    return "\n".join(out)


def measure(name, path, items, runs, make=TfliteClassifier):
    before = rss_mb()
    clf = make(path)
    clf.classify(items[0][0].read_bytes())          # nạp model và chạy lần đầu
    after = rss_mb()
    return {"name": name, "size_mb": Path(path).stat().st_size / 1e6,
            "ram_mb": None if before is None else after - before,
            "eval": evaluate(clf, items), "time": time_runs(clf, items[0][0].read_bytes(), runs)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="thu muc anh, chia thu muc con theo lop")
    ap.add_argument("--model", action="append", required=True, help="duong dan .tflite, hoac TEN=duong_dan; dung nhieu lan de so sanh")
    ap.add_argument("--runs", type=int, default=100, help="so lan do thoi gian (mac dinh 100)")
    ap.add_argument("--out", help="ghi bang ket qua ra file .md")
    a = ap.parse_args()
    items = load_items(a.data)
    rows = []
    for m in a.model:
        name, _, path = m.partition("=") if "=" in m else (Path(m).stem, "", m)
        rows.append(measure(name, path, items, a.runs))
    text = render(rows)
    print(text)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
